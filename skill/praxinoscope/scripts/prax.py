#!/usr/bin/env python3
"""Praxinoscope: draw a game's art with Codex's built-in image tool, keeping fixed what must stay fixed.

    python3 prax.py run   PROJECT [--par 3] [--only ID,ID] [--wait 1800] [--stale 1]
    python3 prax.py status PROJECT
    python3 prax.py lint  PROJECT
    uv run --with pillow prax.py check PROJECT [ID ...]
    uv run --with pillow prax.py sheet PROJECT OUT.png ITEM [ITEM ...] [--h 300] [--bg #808080]
    uv run --with pillow prax.py scene PROJECT OUT.png --size 1280x720 [--fill ITEM] [--put ITEM:x:y:h ...]
                                       [--say "NAME|LINE"] [--pixel N]
    uv run --with pillow prax.py bake  PROJECT [--only ID,ID] [--force 1]
    python3 prax.py describe PROJECT PIC [PIC ...] --ask "Write a style guide …"   # Codex looks, writes, draws nothing
    uv run --with pillow prax.py ref   PROJECT URL NAME [--note "what it is"]     # a reference from the web
    uv run --with pillow prax.py cut   PROJECT IMAGE --grid 6x4 [--box x0,y0,x1,y1] [--inset 0.03] [--name N]
    python3 prax.py serve PROJECT [--port 8765]     # the asset library in a browser; keep / reject / accept

PROJECT is a folder with style.md (the style pack), assets.json (the manifest) and anchors/; run writes out/<id>.png,
out/<id>.json (the exact prompt, refs and style version behind the picture) and log.tsv; bake writes baked/<id>.png
(the picture at the size and palette the game uses, per the kind's bake: line). An ITEM is an asset id, a
path inside PROJECT, or "/" to start a new row of a sheet. The skill's SKILL.md says how to write the two files.
"""
import glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

GEN = ("Use your built-in image generation tool (not code, not SVG, not by editing pixels) to draw ONE image and save "
       "it as out.png in the current directory. ")
TAIL = " Reply with the saved file path and nothing else."
STYLE_REF = "a style reference: draw it the same way (line, colour, rendering), but draw nothing that is in it"
GENERATED = os.path.expanduser("~/.codex/generated_images")


# ---------- the project ----------

def load(proj):
    text = open(os.path.join(proj, "style.md")).read()
    blocks, specs = {}, {}
    for name, body in re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", text, re.S | re.M):
        lines = body.strip().splitlines()
        blocks[name.strip()] = "\n".join(l for l in lines if not l.startswith(("spec:", "bake:"))).strip()
        for l in lines:
            if l.startswith("spec:"):
                specs.setdefault(name.strip(), {}).update(json.loads(l[5:]))
            elif l.startswith("bake:"):
                specs.setdefault(name.strip(), {})["bake"] = json.loads(l[5:])
    assets = json.load(open(os.path.join(proj, "assets.json")))
    ids = [a["id"] for a in assets]
    assert len(ids) == len(set(ids)), "duplicate ids in assets.json"
    return blocks, specs, {a["id"]: a for a in assets}, hashlib.sha1(text.encode()).hexdigest()[:8]


def out_png(proj, aid):
    return os.path.join(proj, "out", aid + ".png")


def resolve(proj, assets, item):
    """An asset id -> its picture; anything else is a path inside the project."""
    return out_png(proj, item) if item in assets else os.path.join(proj, item)


def prompt(blocks, a):
    kind = blocks.get("kind: " + a["kind"], "")
    kind = re.sub(r"\{(\w[\w ]*)\}", lambda m: blocks.get(m.group(1), m.group(0)), kind)
    lines = []
    for i, r in enumerate(a.get("refs", [])):
        what = f"Attached picture ref{i + 1}.png" + (f" ({r['role']})" if r.get("role") else "")
        if r.get("keep"):
            what += f": keep exactly the same: {r['keep']}." + (f" Change: {r['change']}." if r.get("change") else "")
        else:
            what += ": " + STYLE_REF + "."
        lines.append(what)
    return " ".join(x for x in [GEN + kind, "Subject: " + a["subject"], "Style: " + blocks.get("style", ""),
                                " ".join(lines)] if x.strip()) + TAIL


def lint(proj, blocks, assets, specs=None):
    """Mistakes in the manifest that would waste a drawing. Returns (errors, warnings)."""
    err, warn = [], []
    for aid, a in assets.items():
        if not a.get("subject"):
            err.append(f"{aid}: no subject")
        if "kind: " + a.get("kind", "") not in blocks:
            err.append(f"{aid}: style.md has no '## kind: {a.get('kind')}'")
        refs = a.get("refs", [])
        froms = [r.get("from") for r in refs]
        for f in froms:
            if f not in assets and not os.path.exists(os.path.join(proj, f or "")):
                err.append(f"{aid}: ref '{f}' is neither an id nor a file in the project")
        if len(froms) != len(set(froms)):
            err.append(f"{aid}: the same ref twice")
        if len(refs) > 1 and not all(r.get("role") for r in refs):
            warn.append(f"{aid}: {len(refs)} refs, not every one says its role")
        for r in refs:
            if r.get("same") and not r.get("keep"):
                warn.append(f"{aid}: ref '{r['from']}' checks 'same' but keeps nothing")
    fmt = r"\b(portrait|landscape|square) (format|canvas|picture|orientation)\b|\b\d+:\d+\b|taller than|wider than"
    for kind in sorted({a.get("kind", "") for a in assets.values()}):
        if "ar" in (specs or {}).get("kind: " + kind, {}) and not re.search(fmt, blocks.get("kind: " + kind, ""), re.I):
            warn.append(f"kind {kind}: spec has an aspect ratio but the text never states the format (the model only reads the text)")
    seen, path = set(), []

    def visit(aid):
        if aid in path:
            err.append("refs go round in a circle: " + " -> ".join(path[path.index(aid):] + [aid]))
        elif aid not in seen:
            seen.add(aid); path.append(aid)
            for r in assets[aid].get("refs", []):
                if r.get("from") in assets:
                    visit(r["from"])
            path.pop()
    for aid in assets:
        visit(aid)
    return err, warn


def drawn_at(proj, aid):
    """When a picture was drawn, from its json (file times do not survive a copy or a git checkout)."""
    side = os.path.join(proj, "out", aid + ".json")
    return json.load(open(side)).get("drawn", "") if os.path.exists(side) else ""


def stale(proj, blocks, assets):
    """Drawn pictures that no longer match the manifest: the prompt it would get now differs from the one it got, or
    a picture it copies from (a ref with keep) has been redrawn since. Whatever copies a stale picture is stale too.
    A style ref (no keep) being redrawn does not count: the drawing only borrowed its hand. A person can accept a stale
    picture as it is (serve's "accept"): its json then holds the prompt and time it was accepted at."""
    why = {}
    for aid, a in assets.items():
        side = os.path.join(proj, "out", aid + ".json")
        if not os.path.exists(out_png(proj, aid)) or not os.path.exists(side):
            continue
        rec = json.load(open(side))
        ok = rec.get("accepted", {})
        since = max(str(rec.get("drawn", "")), str(ok.get("at", "")))
        if prompt(blocks, a) not in (rec.get("prompt"), ok.get("prompt")):
            why[aid] = "prompt changed"
        else:
            newer = [r["from"] for r in a.get("refs", []) if r.get("keep") and r["from"] in assets
                     and os.path.exists(out_png(proj, r["from"])) and drawn_at(proj, r["from"]) > since]
            if newer:
                why[aid] = "redrawn since: " + ", ".join(newer)
    grew = True
    while grew:
        grew = False
        for aid, a in assets.items():
            up = [r["from"] for r in a.get("refs", []) if r.get("keep") and r["from"] in why]
            if aid not in why and up and os.path.exists(out_png(proj, aid)):
                why[aid], grew = "drawn from stale " + ", ".join(up), True
    return why


# ---------- run ----------

def draw(proj, blocks, assets, version, a, args):
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["codex", "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", "--json",
               "-c", f'model_reasoning_effort="{args.get("effort", "low")}"']
        refs = [resolve(proj, assets, r["from"]) for r in a.get("refs", [])]
        for i, path in enumerate(refs):
            shutil.copy(path, os.path.join(tmp, f"ref{i + 1}.png"))
            cmd.append(f"--image=ref{i + 1}.png")  # not -i: it swallows the prompt as another image
        text, t = prompt(blocks, a), time.time()
        try:
            p = subprocess.run(cmd + [text], cwd=tmp, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                               timeout=1200)
            stdout, stderr = p.stdout, p.stderr
        except subprocess.TimeoutExpired as e:
            stdout, stderr = (e.stdout or b"").decode(errors="replace"), "timeout"
        events = [json.loads(l) for l in stdout.splitlines() if l.startswith("{")]
        usage = next((e.get("usage") for e in events if e.get("type") == "turn.completed"), {})
        thread = next((e.get("thread_id") for e in events if e.get("type") == "thread.started"), None)
        got = os.path.join(tmp, "out.png")
        if not os.path.exists(got) and thread:  # cut off before it copied: the picture is still in Codex's store
            drawn = sorted(glob.glob(os.path.join(GENERATED, thread, "*.png")), key=os.path.getmtime)
            got = drawn[-1] if drawn else got
        ok = os.path.exists(got)
        if ok:
            os.makedirs(os.path.join(proj, "out"), exist_ok=True)
            shutil.copy(got, out_png(proj, a["id"]))
            json.dump({"id": a["id"], "kind": a["kind"], "style": version, "refs": [r["from"] for r in a.get("refs", [])],
                       "prompt": text, "drawn": time.strftime("%Y-%m-%d %H:%M:%S"), "seconds": round(time.time() - t),
                       "usage": usage}, open(os.path.join(proj, "out", a["id"] + ".json"), "w"), ensure_ascii=False, indent=1)
    blob = (stderr + stdout)[-2000:]
    state = "ok" if ok else "BLOCKED" if re.search(r"moderation|safety_violations", blob) else "FAIL"
    return state, round(time.time() - t), usage, "" if ok else blob[-300:].replace("\n", " ").replace("\t", " ")


def run(proj, args):
    par, wait_s = int(args.get("par", 3)), int(args.get("wait", 0))
    only = set(args["only"].split(",")) if args.get("only") else None
    lock = threading.Lock()
    blocks, specs, assets, _ = load(proj)
    err, warn = lint(proj, blocks, assets, specs)
    for w in warn:
        print("lint:", w)
    if err:
        sys.exit("\n".join("lint: " + e for e in err) + "\nfix assets.json / style.md first")
    if args.get("stale"):  # move the stale ones aside (kept for comparison), then they are simply not drawn yet
        old = {k: v for k, v in stale(proj, blocks, assets).items() if only is None or k in only}
        os.makedirs(os.path.join(proj, "_rejected"), exist_ok=True)
        for aid, why in old.items():
            for ext in (".png", ".json"):
                os.replace(os.path.join(proj, "out", aid + ext), os.path.join(proj, "_rejected", f"{aid}.stale{ext}"))
            print(f"{aid}\tstale ({why}), redrawing")
    while True:
        blocks, _, assets, version = load(proj)
        blocked = {l.split("\t")[1] for l in open_log(proj) if "\tBLOCKED\t" in l}
        todo = [a for a in assets.values() if not os.path.exists(out_png(proj, a["id"])) and a["id"] not in blocked
                and (only is None or a["id"] in only)]
        tries, fails, quota = {}, [0], threading.Event()

        def ready(a):
            return all(os.path.exists(resolve(proj, assets, r["from"])) for r in a.get("refs", []))

        def one(a):
            state, secs, usage, err = draw(proj, blocks, assets, version, a, args)
            with lock:
                fails[0] = 0 if state != "FAIL" else fails[0] + 1
                if fails[0] >= 3:
                    quota.set()  # three plain failures in a row: almost always the usage limit
                with open(os.path.join(proj, "log.tsv"), "a") as f:
                    f.write(f"{time.strftime('%m-%d %H:%M:%S')}\t{a['id']}\t{state}\t{secs}s\t{json.dumps(usage)}\t{err}\n")
            print(f"{a['id']}\t{state}\t{secs}s", flush=True)
            return a["id"], state

        running = {}
        with ThreadPoolExecutor(par) as ex:
            while not quota.is_set():
                for a in [a for a in todo if a["id"] not in running.values() and ready(a) and tries.get(a["id"], 0) < 2]:
                    if len(running) >= par:
                        break
                    tries[a["id"]] = tries.get(a["id"], 0) + 1
                    running[ex.submit(one, a)] = a["id"]
                if not running:
                    break
                done, _ = wait(running, return_when=FIRST_COMPLETED)
                for fut in done:
                    aid, state = fut.result()
                    del running[fut]
                    if state != "FAIL":
                        todo = [a for a in todo if a["id"] != aid]
        left = [a["id"] for a in todo]
        if quota.is_set() and wait_s:
            print(f"usage limit? waiting {wait_s}s, {len(left)} left", flush=True)
            time.sleep(wait_s)
            continue
        print(("STOPPED (3 failures in a row: usage limit?) " if quota.is_set() else "finished ") +
              (f"- not drawn: {', '.join(left)}" if left else ""), flush=True)
        return


def open_log(proj):
    path = os.path.join(proj, "log.tsv")
    return open(path).read().splitlines() if os.path.exists(path) else []


def status(proj):
    blocks, specs, assets, _ = load(proj)
    blocked = {l.split("\t")[1] for l in open_log(proj) if "\tBLOCKED\t" in l}
    old = stale(proj, blocks, assets)
    for aid, a in assets.items():
        s = ("BLOCKED" if aid in blocked else "-") if not os.path.exists(out_png(proj, aid)) else \
            f"stale ({old[aid]})" if aid in old else "ok"
        print(f"{aid}\t{a['kind']}\t{s}")
    err, warn = lint(proj, blocks, assets, specs)
    for e in err + warn:
        print("lint:", e)


# ---------- look ----------

def check(proj, ids):
    from PIL import Image, ImageChops
    _, specs, assets, _ = load(proj)
    for aid in ids or assets:
        path, a = out_png(proj, aid), assets[aid]
        if not os.path.exists(path):
            continue
        im, spec, warn = Image.open(path), specs.get("kind: " + a["kind"], {}), []
        if "ar" in spec:
            w, h = map(float, spec["ar"].split(":"))
            if abs(im.width / im.height - w / h) > 0.05 * w / h:  # Codex picks among a few sizes near the asked one
                warn.append(f"aspect {im.width}x{im.height}, want {spec['ar']}")
        alpha = im.getchannel("A") if im.mode in ("RGBA", "LA") else None
        if spec.get("alpha"):
            if alpha is None or alpha.histogram()[0] < 0.05 * im.width * im.height:
                warn.append("no transparent background")
            else:
                box = alpha.point(lambda v: 255 if v > 128 else 0).getbbox() or (0, 0, 0, 0)
                hit = [e for e, v, lim in (("left", box[0], 2), ("top", box[1], 2), ("right", im.width - box[2], 2),
                                           ("bottom", im.height - box[3], 2)) if v < lim]
                bad = [e for e in hit if e not in spec.get("touch", [])]
                if bad:
                    warn.append("touches the " + "/".join(bad) + " edge")
        if spec.get("tile"):
            px, mean = im.convert("L"), lambda d: sum(i * n for i, n in enumerate(d.histogram())) / (d.width * d.height)
            l, r = px.crop((0, 0, 1, im.height)), px.crop((im.width - 1, 0, im.width, im.height))
            t, bo = px.crop((0, 0, im.width, 1)), px.crop((0, im.height - 1, im.width, im.height))
            # the last column against the first: as different as two neighbouring columns inside the tile is fine
            inner = mean(ImageChops.difference(px.crop((im.width // 2, 0, im.width // 2 + 1, im.height)),
                                               px.crop((im.width // 2 + 1, 0, im.width // 2 + 2, im.height))))
            seam = max(mean(ImageChops.difference(l, r)), mean(ImageChops.difference(t, bo)))
            if seam > max(3 * inner, 12):
                warn.append(f"edges do not meet when tiled (seam {seam:.0f}, inside {inner:.0f})")
        for r in a.get("refs", []):
            if r.get("same") == "silhouette" and alpha is not None:
                ref = Image.open(resolve(proj, assets, r["from"])).convert("RGBA").getchannel("A").resize(im.size)
                diff = ImageChops.difference(alpha.point(lambda v: 255 if v > 128 else 0),
                                             ref.point(lambda v: 255 if v > 128 else 0))
                share = diff.histogram()[255] / (im.width * im.height)
                if share > 0.02:
                    warn.append(f"silhouette moved {share:.1%} against {r['from']}")
        print(f"{aid}\t{'OK' if not warn else 'WARN ' + '; '.join(warn)}")


def font(size):
    from PIL import ImageFont
    for f in ("/System/Library/Fonts/Hiragino Sans GB.ttc", "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def sheet(proj, out, items, h=300, bg="#808080", maxw=2400, pad=12):
    from PIL import Image, ImageDraw
    # before there is a style pack (gathering references) items are just paths
    assets = load(proj)[2] if os.path.exists(os.path.join(proj, "style.md")) else {}
    rows, row = [], []
    for it in items:
        if it == "/":
            rows.append(row); row = []
            continue
        path = resolve(proj, assets, it)
        if not os.path.exists(path):
            continue
        im = Image.open(path).convert("RGBA")
        im = im.resize((max(1, round(im.width * h / im.height)), h), Image.NEAREST if im.height <= h else Image.LANCZOS)
        if row and sum(x.width + pad for x, _ in row) + im.width > maxw:
            rows.append(row); row = []
        row.append((im, it))
    rows = [r for r in rows + [row] if r]
    if not rows:
        sys.exit("sheet: none of those items has a picture yet")
    W =max(sum(im.width + pad for im, _ in r) + pad for r in rows)
    canvas = Image.new("RGB", (W, len(rows) * (h + pad + 22) + pad), (36, 36, 40))
    d, y = ImageDraw.Draw(canvas), pad
    for r in rows:
        x = pad
        for im, label in r:
            canvas.paste(Image.new("RGB", im.size, bg), (x, y))  # the grey shows where it is transparent
            canvas.paste(im, (x, y), im)
            if "/" in label:  # a path: show the file name; an id stays whole (it has dots of its own)
                label = os.path.splitext(os.path.basename(label))[0]
            d.text((x, y + h + 3), label[-max(4, im.width // 8):], fill=(225, 225, 225), font=font(14))
            x += im.width + pad
        y += h + pad + 22
    canvas.save(out)


def scene(proj, out, size="1280x720", fill=None, puts=(), say=None, pixel=1):
    from PIL import Image, ImageDraw
    _, _, assets, _ = load(proj)
    W, H = map(int, size.split("x"))
    frame = Image.new("RGB", (W, H), (0, 0, 0))
    rs = Image.NEAREST if pixel > 1 else Image.LANCZOS
    if fill:  # cover the frame, centred
        im = Image.open(resolve(proj, assets, fill)).convert("RGB")
        s = max(W / im.width, H / im.height)
        im = im.resize((round(im.width * s), round(im.height * s)), rs)
        frame.paste(im, ((W - im.width) // 2, (H - im.height) // 2))
    for p in puts:  # ITEM:x:y:h, x the centre, y the foot, h the height, all in frame pixels
        item, x, y, h = p.rsplit(":", 3)
        im = Image.open(resolve(proj, assets, item)).convert("RGBA")
        im = im.resize((max(1, round(im.width * int(h) / im.height)), int(h)), rs)
        frame.paste(im, (int(x) - im.width // 2, int(y) - im.height), im)
    if pixel > 1:
        frame = frame.resize((W * pixel, H * pixel), Image.NEAREST)
    if say:
        F = frame.size
        name, line = say.split("|", 1)
        box = Image.new("RGBA", (F[0] - 80, F[1] // 4), (10, 10, 14, 200))
        frame.paste(box, (40, F[1] - box.height - 20), box)
        d = ImageDraw.Draw(frame)
        d.text((70, F[1] - box.height - 5), name, fill=(240, 200, 120), font=font(F[1] // 26))
        d.text((70, F[1] - box.height + F[1] // 16), line, fill=(235, 235, 235), font=font(F[1] // 28))
    frame.save(out)


# ---------- bake ----------

def bake_one(im, b):
    """The model's picture -> the game's: crop to the thing, scale keeping its shape, palette, hard alpha, wrap, glow.
    b is the kind's bake: line, e.g. {"size": 56, "resample": "box", "palette": ["0b0710", ...], "alpha": 110}."""
    from PIL import Image, ImageChops
    im = im.convert("RGBA")
    if b.get("glow"):  # added in-game: the model's "black" is dark grey and its glow runs to the edge; both show as a box
        w, h = im.size
        rgb = Image.eval(im.convert("RGB"), lambda v: max(0, v - 24) * 255 // 231)
        fade = Image.new("L", (w, h))
        fade.putdata([int(255 * max(0.0, min(1.0, (0.5 - ((x / w - .5) ** 2 + (y / h - .5) ** 2) ** .5) / .2)))
                      for y in range(h) for x in range(w)])
        im = Image.composite(rgb, Image.new("RGB", (w, h)), fade).convert("RGBA")
    elif b.get("crop", True) and im.getchannel("A").getextrema()[0] < 255:  # the margin the model leaves varies
        im = im.crop(im.getchannel("A").point(lambda v: 255 if v > b.get("alpha", 128) else 0).getbbox() or (0, 0, *im.size))
    if "ar" in b:  # a fixed frame (a card): crop the middle to that ratio
        w, h = map(float, b["ar"].split(":"))
        cw, ch = min(im.width, im.height * w / h), min(im.height, im.width * h / w)
        im = im.crop((round((im.width - cw) / 2), round((im.height - ch) / 2), round((im.width + cw) / 2), round((im.height + ch) / 2)))
    rs = {"box": Image.BOX, "nearest": Image.NEAREST}.get(b.get("resample"), Image.LANCZOS)
    if b.get("seamless"):  # the model does not reliably draw tiles that wrap: blend in a copy shifted by half
        n = b.get("size", min(im.size))
        im = im.resize((n * 4, n * 4), rs)
        w, h = im.size
        mask = Image.new("L", (w, h))
        mask.putdata([int(255 * min(1, 2.5 * min(x, w - 1 - x) / w) * min(1, 2.5 * min(y, h - 1 - y) / h))
                      for y in range(h) for x in range(w)])
        im = Image.composite(im, ImageChops.offset(im, w // 2, h // 2), mask)
    s = b["w"] / im.width if "w" in b else b["h"] / im.height if "h" in b else b["size"] / max(im.size) if "size" in b else 1
    im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), rs)
    a = im.getchannel("A")
    if "palette" in b or "colors" in b:
        if "palette" in b:
            hexes = (["000000"] if b.get("glow") else []) + b["palette"]
            pal = Image.new("P", (1, 1))
            flat = [int(h[i:i + 2], 16) for h in hexes for i in (0, 2, 4)]
            pal.putpalette(flat + flat[-3:] * (256 - len(hexes)))
            rgb = im.convert("RGB").quantize(palette=pal, dither=Image.Dither.NONE)
        else:
            rgb = im.convert("RGB").quantize(b["colors"], dither=Image.Dither.NONE)
        im = rgb.convert("RGB").convert("RGBA")
        im.putalpha(a)
    if "alpha" in b:  # pixel art: every pixel is there or not
        im.putalpha(a.point(lambda v: 255 if v > b["alpha"] else 0))
    return bleed(im) if im.getchannel("A").getextrema()[0] < 255 else im


def bleed(im):
    """Fully transparent pixels still carry a colour (the model often leaves a coloured halo there). Engines that
    filter or scale the texture mix it into the edge, so give those pixels the colour of the nearby opaque ones."""
    from PIL import Image, ImageFilter, ImageMath
    a = im.getchannel("A")
    trust = a.point(lambda v: v if v >= 32 else 0)  # Codex's halo also sits in alpha 1..31 as (255,0,0,1): not a real colour
    prem = Image.composite(im.convert("RGB"), Image.new("RGB", im.size), trust)  # colour weighted by coverage
    r = max(2, max(im.size) // 64)
    ab = trust.filter(ImageFilter.GaussianBlur(r)).convert("F")
    # blurs are 8-bit: where blurred alpha is tiny, c/a is rounding noise that blows up to 255, so leave those black
    chans = [ImageMath.lambda_eval(lambda v: v["c"] * 255 / (v["a"] + 0.01) * (v["a"] >= 16), c=c.filter(ImageFilter.GaussianBlur(r)).convert("F"),
                                   a=ab).convert("L") for c in prem.split()]
    out = Image.composite(im.convert("RGB"), Image.merge("RGB", chans), trust.point(lambda v: 255 if v else 0))
    out.putalpha(a)
    return out


def bake(proj, args):
    from PIL import Image
    _, specs, assets, _ = load(proj)
    only = set(args["only"].split(",")) if args.get("only") else None
    os.makedirs(os.path.join(proj, "baked"), exist_ok=True)
    n = 0
    for aid, a in assets.items():
        b, src, dst = specs.get("kind: " + a["kind"], {}).get("bake"), out_png(proj, aid), os.path.join(proj, "baked", aid + ".png")
        if b is None or not os.path.exists(src) or (only and aid not in only):
            continue
        if not args.get("force") and os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
            continue
        bake_one(Image.open(src), b).save(dst)
        n += 1
    print(f"baked {n}")


# ---------- serve: the asset library, and where a person says yes / no ----------

def library(proj):
    """Everything the page shows, per asset."""
    blocks, specs, assets, version = load(proj)
    blocked = {l.split("\t")[1] for l in open_log(proj) if "\tBLOCKED\t" in l}
    old = stale(proj, blocks, assets)
    rej = sorted(os.listdir(os.path.join(proj, "_rejected"))) if os.path.isdir(os.path.join(proj, "_rejected")) else []
    review = [l.split("\t") for l in (open(os.path.join(proj, "review.tsv")).read().splitlines()
                                       if os.path.exists(os.path.join(proj, "review.tsv")) else [])]
    items = []
    for aid, a in assets.items():
        side = os.path.join(proj, "out", aid + ".json")
        rec = json.load(open(side)) if os.path.exists(side) else {}
        drawn = os.path.exists(out_png(proj, aid))
        items.append({
            "id": aid, "kind": a["kind"], "subject": a.get("subject", ""), "name": a.get("name"),
            "refs": a.get("refs", []), "png": f"out/{aid}.png" if drawn else None,
            "baked": f"baked/{aid}.png" if os.path.exists(os.path.join(proj, "baked", aid + ".png")) else None,
            "state": "blocked" if aid in blocked and not drawn else "stale" if aid in old else "ok" if drawn else "todo",
            "why": old.get(aid, ""), "prompt": rec.get("prompt", prompt(blocks, a)), "drawn": rec.get("drawn"),
            "seconds": rec.get("seconds"), "rejected": [f"_rejected/{f}" for f in rej if f.startswith(aid + ".")
                                                        and f.endswith(".png") and f[len(aid) + 1:].count(".") == 1],
            "review": [r for r in review if len(r) > 2 and r[1] == aid]})
    err, warn = lint(proj, blocks, assets, specs)
    return {"project": os.path.basename(os.path.abspath(proj)), "style": version, "items": items, "lint": err + warn}


def verdict(proj, aid, what, reason=""):
    """keep: noted. reject: the picture goes to _rejected/<id>.<reason>.png and will be drawn again by run.
    accept: a stale picture is fine as it is. Every verdict is a line in review.tsv for the agent to act on."""
    blocks, _, assets, _ = load(proj)
    assert aid in assets and what in ("keep", "reject", "accept"), (aid, what)
    reason = reason.replace("\t", " ").replace("\n", " ").strip()
    if what == "reject":
        slug = re.sub(r"[^\w-]+", "-", reason)[:40].strip("-") or "no"
        os.makedirs(os.path.join(proj, "_rejected"), exist_ok=True)
        dst, n = os.path.join(proj, "_rejected", f"{aid}.{slug}"), 2
        while os.path.exists(dst + ".png"):
            dst, n = os.path.join(proj, "_rejected", f"{aid}.{slug}{n}"), n + 1
        for ext in (".png", ".json"):
            if os.path.exists(os.path.join(proj, "out", aid + ext)):
                os.replace(os.path.join(proj, "out", aid + ext), dst + ext)
    elif what == "accept":
        side = os.path.join(proj, "out", aid + ".json")
        rec = json.load(open(side))
        rec["accepted"] = {"prompt": prompt(blocks, assets[aid]), "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        json.dump(rec, open(side, "w"), ensure_ascii=False, indent=1)
    with open(os.path.join(proj, "review.tsv"), "a") as f:
        f.write(f"{time.strftime('%m-%d %H:%M:%S')}\t{aid}\t{what}\t{reason}\n")


def serve(proj, port=8765):
    import http.server, mimetypes, urllib.parse
    root = os.path.realpath(proj)
    page = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "page.html"), "rb").read()

    class H(http.server.BaseHTTPRequestHandler):
        def send(self, code, body, ctype="application/json; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
            if path == "/":
                return self.send(200, page, "text/html; charset=utf-8")
            if path == "/api/library":
                return self.send(200, json.dumps(library(proj), ensure_ascii=False).encode())
            f = os.path.realpath(os.path.join(root, path.lstrip("/")))
            if not f.startswith(root + os.sep) or not os.path.isfile(f):  # only files inside the project
                return self.send(404, b"{}")
            self.send(200, open(f, "rb").read(), mimetypes.guess_type(f)[0] or "application/octet-stream")

        def do_POST(self):
            if self.path != "/api/verdict":
                return self.send(404, b"{}")
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            try:
                verdict(proj, body.get("id"), body.get("what"), body.get("reason", ""))
            except (AssertionError, OSError, KeyError) as e:
                return self.send(400, json.dumps({"error": str(e)}).encode())
            self.send(200, b"{}")

        def log_message(self, *a):
            pass

    print(f"http://127.0.0.1:{port}/  ({proj}; Ctrl-C to stop)", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


def describe(proj, pictures, ask, effort="medium"):
    """Codex looks at pictures and writes (no drawing): the style guide when reversing a style pack, or any question.
    The answer is printed and saved to describe.txt in the project."""
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["codex", "exec", "--skip-git-repo-check", "--sandbox", "read-only", "-c", f'model_reasoning_effort="{effort}"']
        for i, pic in enumerate(pictures):
            shutil.copy(os.path.join(proj, pic), os.path.join(tmp, f"ref{i + 1}.png"))
            cmd.append(f"--image=ref{i + 1}.png")
        names = ", ".join(f"ref{i + 1} = {p}" for i, p in enumerate(pictures))
        text = f"Do not generate any image and do not write any file. Attached: {names}. {ask}"
        # stdin closed: with it open, codex exec waits for more input forever
        p = subprocess.run(cmd + [text], cwd=tmp, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=1200)
    answer = p.stdout.strip() or p.stderr[-500:]
    with open(os.path.join(proj, "describe.txt"), "a") as f:
        f.write(f"## {time.strftime('%Y-%m-%d %H:%M:%S')} {names}\n{ask}\n\n{answer}\n\n")
    print(answer)


# ---------- references: fetch from the web, cut grids apart ----------

def ref(proj, url, name, note=""):
    """Download one reference picture into refs/<name>.png and record where it came from in refs/sources.tsv.
    The bytes are only ever opened by Pillow as an image; anything that is not one is refused."""
    import io
    from PIL import Image
    assert re.fullmatch(r"[\w.-]+", name), "name: letters, digits, . _ - only"
    # an honest client: if a site refuses (403, hotlink protection), take that answer and look elsewhere
    p = subprocess.run(["curl", "-fsSL", "--max-time", "60", "--max-filesize", "30000000", "-A", "praxinoscope-ref/1", url],
                       capture_output=True)
    if p.returncode:
        sys.exit(f"ref: {url} refused or failed ({p.stderr.decode(errors='replace').strip()[-120:]}); use another source")
    data = p.stdout
    try:
        Image.open(io.BytesIO(data)).verify()
    except Exception:
        sys.exit(f"ref: {url} is not a picture (a page? find the image file's own address)")
    im = Image.open(io.BytesIO(data))
    os.makedirs(os.path.join(proj, "refs"), exist_ok=True)
    im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB").save(os.path.join(proj, "refs", name + ".png"))
    with open(os.path.join(proj, "refs", "sources.tsv"), "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{name}\t{url}\t{note}\n")
    print(f"refs/{name}.png\t{im.width}x{im.height}")


def cut(proj, src, grid, box=None, name=None, inset=0.0):
    """Cut a grid of pictures (a contact sheet, a screenshot of a card grid) into refs/<name>-r<row>c<col>.png.
    box = x0,y0,x1,y1 of the grid inside the picture; inset trims that share of each cell (gutters, frames)."""
    from PIL import Image
    im = Image.open(os.path.join(proj, src)).convert("RGB")
    cols, rows = map(int, grid.lower().split("x"))
    x0, y0, x1, y1 = map(int, box.split(",")) if box else (0, 0, im.width, im.height)
    name = name or os.path.splitext(os.path.basename(src))[0]
    os.makedirs(os.path.join(proj, "refs"), exist_ok=True)
    cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    for r in range(rows):
        for c in range(cols):
            l, t = x0 + c * cw, y0 + r * ch
            cell = im.crop((round(l + inset * cw), round(t + inset * ch), round(l + (1 - inset) * cw), round(t + (1 - inset) * ch)))
            cell.save(os.path.join(proj, "refs", f"{name}-r{r + 1}c{c + 1}.png"))
    print(f"{rows * cols} pictures in refs/{name}-r*c*.png ({round(cw)}x{round(ch)} each)")


if __name__ == "__main__":
    argv, opts, pos, puts = sys.argv[1:], {}, [], []
    i = 0
    while i < len(argv):
        if argv[i].startswith("--"):
            key, val = argv[i][2:], argv[i + 1]
            puts.append(val) if key == "put" else opts.__setitem__(key, val)
            i += 2
        else:
            pos.append(argv[i]); i += 1
    cmd, proj = pos[0], pos[1]
    if cmd == "run":
        run(proj, opts)
    elif cmd == "status":
        status(proj)
    elif cmd == "lint":
        blocks, specs, assets, _ = load(proj)
        e, w = lint(proj, blocks, assets, specs)
        print("\n".join([f"error: {x}" for x in e] + [f"warn: {x}" for x in w]) or "ok")
        sys.exit(1 if e else 0)
    elif cmd == "check":
        check(proj, pos[2:])
    elif cmd == "sheet":
        sheet(proj, pos[2], pos[3:], int(opts.get("h", 300)), opts.get("bg", "#808080"))
    elif cmd == "scene":
        scene(proj, pos[2], opts.get("size", "1280x720"), opts.get("fill"), puts, opts.get("say"), int(opts.get("pixel", 1)))
    elif cmd == "bake":
        bake(proj, opts)
    elif cmd == "describe":
        describe(proj, pos[2:], opts["ask"], opts.get("effort", "medium"))
    elif cmd == "ref":
        ref(proj, pos[2], pos[3], opts.get("note", ""))
    elif cmd == "cut":
        cut(proj, pos[2], opts["grid"], opts.get("box"), opts.get("name"), float(opts.get("inset", 0)))
    elif cmd == "serve":
        serve(proj, int(opts.get("port", 8765)))
    else:
        sys.exit(__doc__)
