#!/usr/bin/env python3
"""Praxinoscope: draw a game's art in bulk with an image model, keeping fixed what must stay fixed.

    python3 prax.py run   PROJECT [--only ID,ID] [--par 3] [--wait SECONDS] [--stale 0|1] [--effort low]
                                       [--backend codex|openrouter|fal|openai] [--model M] [--edit M] [--quality Q]   # for this run only
                                       # --wait: at a limit, sleep that long and go on; without it, stop. --effort: Codex's
                                       # exit status 1 when a picture it was asked for is still missing at the end
    uv run --with pillow prax.py run PROJECT ...   # the same; every backend but codex may need Pillow to make a PNG
    python3 prax.py status PROJECT
    python3 prax.py lint  PROJECT
    uv run --with pillow prax.py check PROJECT [ID ...]
    uv run --with pillow prax.py key   PROJECT [ID ...]   # cut the key colour out again, from the kept originals: free
                                       # (after changing a kind's "key"); run does it itself for a model that draws no transparency
    uv run --with pillow prax.py sheet PROJECT OUT.png ITEM [ITEM ...] [--h 300] [--bg '#808080']
    uv run --with pillow prax.py scene PROJECT OUT.png [--size 1280x720] [--fill ITEM [--tile 0|1]] [--put ITEM:x:y:h ...]
                                       [--say "NAME|LINE"] [--pixel 1]   # an id: its baked picture; out/ID.png: the drawing
    uv run --with pillow prax.py bake  PROJECT [--only ID_OR_SEQ,...] [--force 0|1]   # sequences ("seq" in the manifest) as one
    uv run --with pillow prax.py motion PROJECT ID|SEQ NAME [--bob FRACTION [--frames 4]] [--swap aaaaaa:bbbbbb,...] [--ms 125]
                                       # --bob 0.05: squash by 5% of the height and back; --swap: recolour. Give one or both
    uv run --with pillow prax.py export PROJECT [--out DIR] [--max 2048] [--pad 2] [--extrude 1] [--godot 0|1]
                                       [--colors 256]   # reduce each page to so many: a light file; not for soft glows or paintings
    python3 prax.py turn  PROJECT MODEL.glb NAME --kind KIND [--views 8] [--angle 30] [--ortho 1|0] [--size 512]
                                       [--action Walk] [--fps 12] [--light soft|studio|flat] [--exposure 0]
                                       # Blender renders, not Codex drawings; without --action, a still
    uv run --with pillow prax.py lift PROJECT ID [--model fal-ai/trellis-2] [--resolution 1024] [--faces 50000] [--seed 1]
                                       [--resume REQUEST_ID] [--timeout 600] [--force 0|1]   # out/ID.png -> models/ID.glb (fal.ai, FAL_KEY)
    python3 prax.py take  PROJECT ID [IMAGE.png]    # drawing in a Codex session: the prompt for ID; then file IMAGE.png as ID
    python3 prax.py describe PROJECT PIC [PIC ...] --ask "Write a style guide …" [--effort medium]   # Codex looks, writes, draws nothing
    uv run --with pillow prax.py ref   PROJECT URL NAME [--note "what it is"]     # a reference from the web
    uv run --with pillow prax.py cut   PROJECT IMAGE --grid 6x4 [--box x0,y0,x1,y1] [--inset 0] [--name N]
                                       # --inset 0.03 trims 3% off every side of each cell
    python3 prax.py serve PROJECT [--port 8765] [--minutes N]   # the asset library in a browser; keep / reject / accept; --minutes: stops by itself
    python3 prax.py explore PROJECT [--kind K] [--subject NAME="what it is" ...]   # every "## look: X" x subject
    python3 prax.py explore PROJECT --drop NAME[,NAME]   # take subjects out of every look; their pictures move to _rejected/
    uv run --with pillow prax.py matrix PROJECT OUT.png [--h 240]   # rows: looks, columns: subjects, gaps shown
    python3 prax.py narrow PROJECT LOOK[,LOOK] NEWDIR               # a chosen look -> a new style pack's start

A number or word shown is the default (of 0|1, the first), but for examples: --grid, --action. --key value and --key=value are
the same. Only --put and --subject may be given more than once. A wrong command stops before anything is drawn, moved or written.

PROJECT is a folder with style.md (the style pack), assets.json (the manifest) and anchors/; run writes out/<id>.png,
out/<id>.json (the exact prompt, refs and style version behind the picture) and log.tsv; bake writes baked/<id>.png
(the picture at the size and palette the game uses, per the kind's bake: line and the entry's own "bake"); a sequence also gets
baked/<seq>.sheet.png, .sheet.json, .gif and .onion.png. An ITEM is an asset id, a
path inside PROJECT, or "/" to start a new row of a sheet. The skill's SKILL.md says how to write the two files.

run draws with Codex unless style.md has, under "## style", spec: {"backend": "openrouter", "model": "..."}.
openrouter: key in OPENROUTER_API_KEY. fal: key in FAL_KEY; "model" draws entries without references, "edit" (--edit)
names the endpoint for those with them. openai: any server with the OpenAI images API, its address in PRAX_IMAGE_URL
(http://localhost:8000/v1), a key in PRAX_IMAGE_KEY if it wants one. Keys and the address come only from the environment.
"quality": "low" in the same line, or --quality, for a model that has the setting (not Codex); run names the values.
"""
import array, contextlib, datetime, errno, functools, glob, hashlib, itertools, json, math, os, re, shlex, shutil, subprocess, sys, tempfile, threading, time, unicodedata, urllib.parse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

GEN = ("Use your built-in image generation tool (not code, not SVG, not by editing pixels) to draw ONE image and save "
       "it as out.png in the current directory. ")
TAIL = " Reply with the saved file path and nothing else."
STYLE_REF = "a style reference: draw it the same way (line, colour, rendering), but draw nothing that is in it"
GENERATED = os.path.join(os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"), "generated_images")


# ---------- the project ----------

def load(proj, new=False):
    """style.md and assets.json. new: no assets.json yet is an empty one (explore writes it)."""
    text = open(os.path.join(proj, "style.md")).read()
    blocks, specs = {}, {}
    for name, body in re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", text, re.S | re.M):
        name, kept = name.strip(), []
        for l in body.strip().splitlines():
            key = l[:4] if l.startswith(("spec:", "bake:")) else None
            try:
                got = json.loads(l[5:]) if key else None
                if key:
                    specs.setdefault(name, {}).update(got if key == "spec" else {"bake": got})
                    continue
            except (ValueError, TypeError) as e:
                if name == "style" or name.startswith("kind: "):
                    sys.exit(f"style.md, ## {name}: {key}: is not JSON on one line, like {key}: {{\"size\": 64}} ({e})")
            kept.append(l)  # elsewhere it may be a sentence
        blocks[name] = "\n".join(kept).strip()
    path = os.path.join(proj, "assets.json")
    assets = [] if new and not os.path.exists(path) else json.load(open(path))
    wrong = shape(assets)
    if wrong:
        sys.exit("\n".join("assets.json: " + w for w in wrong))
    return blocks, specs, {a["id"]: a for a in assets}, hashlib.sha1(text.encode()).hexdigest()[:8]


def shape(assets):
    """What in assets.json no command can work with; the rest is for lint."""
    if not isinstance(assets, list):
        return ["it is not a list of entries: [ {...}, {...} ]"]
    wrong, seen = [], set()
    for n, a in enumerate(assets):
        if not isinstance(a, dict) or not isinstance(a.get("id"), (str, int)):  # a number: lint says why not
            wrong.append(f"entry {n + 1} has no \"id\"")
            continue
        if a["id"] in seen:
            wrong.append(f"{a['id']}: two entries have this id")
        seen.add(a["id"])
        for what in ("id", "seq"):  # not only in lint: take, bake and a verdict would write there
            if any(c and c in str(a.get(what)) for c in (os.sep, os.altsep)) or os.path.splitdrive(str(a.get(what)))[0]:  # C:hero
                wrong.append(f"{a['id']}: its files would lie outside its folder, with a slash or a drive in the {what} {a[what]!r}; use dots, bg.gate.night")
        if not isinstance(a.get("kind"), str):
            wrong.append(f"{a['id']}: no \"kind\" (one of the '## kind:' sections of style.md)")
        if not isinstance(a.get("bake", {}), dict):
            wrong.append(f"{a['id']}: \"bake\" is not settings like {{\"size\": 64}}")
        refs = a.get("refs", [])
        if not isinstance(refs, list):
            wrong.append(f"{a['id']}: \"refs\" is not a list: [ {{\"from\": ...}} ]")
            continue
        for i, r in enumerate(refs):
            if not isinstance(r, dict) or not isinstance(r.get("from"), str) or not r["from"]:
                wrong.append(f"{a['id']}: ref {i + 1} has no \"from\" (another entry's id, or a picture in the project)")
    return wrong


def out_png(proj, aid):
    return os.path.join(proj, "out", aid + ".png")


def files_of(proj, folder, name):
    """A picture, its json and, when its key colour was cut out, the picture as it came: they move together. raw/ is a
    folder of its own, since "crow.raw" is an id too."""
    at = os.path.join(proj, folder)
    return [os.path.join(at, name + ".png"), os.path.join(at, name + ".json"), os.path.join(at, "raw", name + ".png")]


def raw_png(proj, aid):
    return files_of(proj, "out", aid)[2]


def resolve(proj, assets, item):
    """An asset id -> its picture; anything else is a path inside the project."""
    return out_png(proj, item) if item in assets else os.path.join(proj, item)


def outside(proj, path):
    """Whether a path really lies outside the project: absolute, through .., or through a symlink."""
    home = os.path.realpath(proj)
    try:
        return os.path.commonpath([home, os.path.realpath(path)]) != home
    except ValueError:  # Windows: on another drive
        return True


@contextlib.contextmanager
def placing(path):
    """Write a file whole or not at all: gives a new name beside it to write to, and puts that in its place at the end.
    A link at path is replaced, never written through: in a project from someone else it may point at a file of yours."""
    part = f"{path}.{os.urandom(4).hex()}.part"
    try:
        yield part
        os.replace(part, path)
    finally:
        discard(part)


def write_json(path, data, **how):
    with placing(path) as part:
        with open(part, "w") as f:  # closed here, or a full disk would go unnoticed
            json.dump(data, f, **{"indent": 1, **how})


def save_manifest(proj, entries):
    own_file(proj, "assets.json")
    path = os.path.realpath(os.path.join(proj, "assets.json"))
    with placing(path) as part:
        with open(part, "w") as f:
            json.dump(entries, f, ensure_ascii=False, indent=1)
        if os.path.exists(path):
            shutil.copymode(path, part)


def called(proj, path):
    """A path as a record says it: inside the project from there, else only its name. Whole ones say who you are."""
    return os.path.basename(path) if outside(proj, path) else os.path.relpath(os.path.realpath(path), os.path.realpath(proj))


def own_file(proj, *names):
    """Stop before a line is added to a file outside the project: a project from someone else says what is in the line,
    and a link could lead to your shell's profile."""
    for name in names:
        path = os.path.join(proj, name)
        if os.path.islink(path) and outside(proj, path):
            sys.exit(f"{name} is a link to a file outside the project ({os.path.realpath(path)}): nothing is written there. Remove the link first")


def asked(text):
    """A prompt without the words only Codex gets (GEN, TAIL). stale compares these, so neither switching the backend
    nor drawing one picture through another makes anything stale."""
    text = text or ""
    text = text[len(GEN):] if text.startswith(GEN) else text
    return (text[:-len(TAIL)] if text.endswith(TAIL) else text).strip()


SLOT = r"\{(\w[\w ]*)\}"  # {setting} in a kind: the section of that name


def prompt(blocks, a, backend="codex"):
    kind = blocks.get("kind: " + a["kind"], "")
    kind = re.sub(SLOT, lambda m: blocks.get(m.group(1), m.group(0)), kind)
    lines = []
    for i, r in enumerate(a.get("refs", [])):
        what = f"Attached picture ref{i + 1}.png" + (f" ({r['role']})" if r.get("role") else "")
        if r.get("keep"):
            what += f": keep exactly the same: {r['keep']}." + (f" Change: {r['change']}." if r.get("change") else "")
        else:
            what += ": " + STYLE_REF + "."
        lines.append(what)
    subject = a["subject"] + (" Art style: " + blocks.get("look: " + a["look"], "") if a.get("look") else "")
    text = " ".join(x for x in [GEN + kind, "Subject: " + subject, "Style: " + blocks.get("style", ""),
                                " ".join(lines)] if x.strip()) + TAIL
    return text if backend == "codex" else asked(text)


def bad_name(aid):
    """Why an id or a sequence's name cannot name its files (out/<id>.png, baked/<seq>.sheet.png ...) on macOS, Linux
    and Windows, or "". "../x" would be written outside its folder; an id with a "/" never worked, as nothing makes
    the subfolder."""
    if not isinstance(aid, str) or not aid.strip("."):
        return "is not a name"
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', aid):
        return "has a character file names cannot have (one of / \\ : * ? \" < > | or a control character); use dots, bg.gate.night"
    if re.fullmatch(r"(?i)con|conin\$|conout\$|prn|aux|nul|(com|lpt)[1-9\u00b9\u00b2\u00b3]", aid.split(".")[0].rstrip()):
        return f"starts with {aid.split('.')[0]}, a name Windows keeps for a device"
    if len(aid.encode(errors="replace")) > 190:  # 255 bytes less the longest ending, _rejected/'s reason and number
        return "is too long for a file name (190 bytes at most)"
    return ""


def file_key(name):
    """A name as disks see it that ignore case and how an accent is written."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFD", str(name)).casefold())


def folding(folder):
    """Whether this folder's disk takes Crow and crow for one name, seen on a file that is there; None: nothing to see it on."""
    try:
        entries = list(os.scandir(folder))
    except PermissionError:  # it cannot be known, so two such names are not risked
        return True
    for e in entries:
        if e.name.isascii() and e.name.swapcase() != e.name:
            other = os.path.join(folder, e.name.swapcase())
            return os.path.lexists(other) and os.path.samestat(os.lstat(e.path), os.lstat(other))


def folds(proj):
    """Whether any folder of the project that takes pictures is on such a disk: out/ may be a link to another one."""
    for name in ("", "out", "out/raw", "baked", "_rejected", "_rejected/raw"):
        path = os.path.join(proj, name)
        if os.path.isdir(path):
            here = folding(path)
            if here or here is None and os.stat(path).st_dev != os.stat(proj).st_dev:  # empty, on another disk: it may be
                return True
    return False


def alike(proj):
    """Whether two names of one file_key are one file in this project."""
    fold = functools.lru_cache(None)(lambda: folds(proj))  # asked only once two names are that close
    return lambda a, b: a == b or sys.platform == "darwin" and (  # which never tells two ways to write an accent apart
        unicodedata.normalize("NFC", str(a)) == unicodedata.normalize("NFC", str(b))) or fold()


def twins(proj, names):
    """Names that are one file name on such a disk (macOS, Windows): [(first, second, whether this project's is one)]."""
    first, out, one = {}, [], alike(proj)
    for n in names:
        o = first.setdefault(file_key(n), n)
        if o != n:
            out.append((o, n, one(o, n)))
    return out


def sheet_twins(proj, assets, names):
    """Entries whose baked/<id>.png is a file of one of these sequences on such a disk: [(id, name, whether on this one)]."""
    by_key, one = {}, alike(proj)
    for aid in assets:
        by_key.setdefault(file_key(aid), []).append(aid)
    return [(aid, name, one(aid, name + end)) for name in map(str, names) for end in (".sheet", ".onion")
            for aid in by_key.get(file_key(name + end), [])]


def under_sheet(proj, assets, *names):
    """The entries whose baked/<id>.png is a file of a sequence of one of these names."""
    return {aid for aid, _, here in sheet_twins(proj, assets, names) if here}


def collisions(proj, specs, assets):
    """Names that would have one file overwrite another: (errors, warnings where nothing is lost on this disk)."""
    err, warn = [], []
    for what, names in (("id", assets), ("seq", seqs(assets))):
        for o, n, here in twins(proj, names):
            (err if here else warn).append(f"{n}: the {what} is the same file name as {o} on macOS and Windows"
                                           + (", and on this disk: one would overwrite the other" if here else "") + "; rename one")
    for aid, name, here in sheet_twins(proj, assets, seqs(assets)):
        baked = bake_line(specs, assets, aid) is not None
        (err if baked and here else warn).append(f"{aid}: baked/{aid}.png is also a file of the sequence {name}" + ("" if here else " on macOS and Windows")
                                                 + "; rename one" + ("" if baked else ", or the entry cannot be baked or exported"))
    return err, warn


def numeric(v, low, high=math.inf):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and low <= v <= high


BAKE = {  # what bake: and an entry's "bake" may say: the value in words, and its test
    **dict.fromkeys(("size", "w", "h"), ("a number of pixels, 1 or more", lambda v: numeric(v, 1))),
    "crop": ("true, false or the id of another entry", lambda v: isinstance(v, (bool, str))),
    **dict.fromkeys(("seamless", "glow", "align"), ("true or false", lambda v: isinstance(v, bool))),
    "ar": ('a ratio like "5:7"', lambda v: isinstance(v, str) and bool(re.fullmatch(r"\d*\.?\d+:\d*\.?\d+", v))),
    "resample": ('"box", "nearest" or "lanczos"', lambda v: v in ("box", "nearest", "lanczos")),
    "palette": ('a list of hex colours, ["ff2d95", "101014"]', lambda v: isinstance(v, list) and bool(v) and all(isinstance(c, str) and good_key(c.lstrip("#")) for c in v)),
    "colors": ("a whole number from 1 to 256", lambda v: isinstance(v, int) and numeric(v, 1, 256)),
    "fill": ('a hex colour, "cfcfcf"', lambda v: isinstance(v, str) and good_key(v.lstrip("#"))),
    "alpha": ("a number from 0 to 255", lambda v: numeric(v, 0, 255)),
    "anchor": ("two shares of the drawing, across and down, [0.5, 0.5]", lambda v: isinstance(v, list) and len(v) == 2 and all(numeric(n, 0, 1) for n in v)),
}


def bake_slips(b):
    """What bake would not understand in its settings, a kind's or an entry's."""
    if not isinstance(b, dict):  # only a kind's: load stops at an entry's
        return [f"its bake: is {json.dumps(b)}, not settings like {{\"size\": 64}}"]
    return [f"bake has no {k!r}; it knows {', '.join(BAKE)}" if k not in BAKE else f"its bake {k!r} is {json.dumps(v)}, not {BAKE[k][0]}"
            for k, v in b.items() if k not in BAKE or not BAKE[k][1](v)]


def lint(proj, blocks, assets, specs=None):
    """Mistakes in the manifest that would waste a drawing. Returns (errors, warnings)."""
    err, warn = collisions(proj, specs or {}, assets)
    for name in ("out", "out/raw", "baked", "anchors", "refs", "models", "models/pending", "export", "_rejected", "_rejected/raw"):
        if os.path.islink(os.path.join(proj, name)) and outside(proj, os.path.join(proj, name)):
            warn.append(f"{name}/ is a link to a folder outside the project: what goes there is written to {os.path.realpath(os.path.join(proj, name))}")
    exact = {os.path.realpath(out_png(proj, o)): o for o in assets if not bad_name(o)}
    drawings = {**{file_key(path): o for path, o in exact.items()}, **exact}
    specs = specs or {}
    for aid, a in assets.items():
        if bad_name(aid):
            err.append(f"{aid}: the id {bad_name(aid)}")
        if "ms" in a and (isinstance(a["ms"], bool) or not isinstance(a["ms"], (int, float)) or a["ms"] <= 0):
            warn.append(f"{aid}: its ms {a['ms']!r} is no time a frame can last; give whole milliseconds, 125")
        warn += [f"{aid}: {w}" for w in bake_slips(a.get("bake", {}))]
        if isinstance((settings(specs, assets, aid) or {}).get("crop"), str) and (not a.get("seq") or seqs(assets)[a["seq"]][0] == aid):
            like, why = crop_owner(specs, assets, aid)
            sizes = [{k: v for k, v in (settings(specs, assets, i) or {}).items() if k in ("size", "w", "h")} for i in (aid, like)] if not why else [0, 0]
            if why or sizes[0] != sizes[1]:
                warn.append(f"{aid}: " + (f"it takes its crop from another entry, but {why}" if why else
                            f"cropped like {like}, but scaled by {json.dumps(sizes[0])}, not {json.dumps(sizes[1])}: the two will not fit on each other"))
        if a.get("seq") and bad_name(a["seq"]):
            err.append(f"{aid}: its seq {a['seq']!r} {bad_name(a['seq'])}")
        if not a.get("subject"):
            err.append(f"{aid}: no subject")
        if "kind: " + a.get("kind", "") not in blocks:
            err.append(f"{aid}: style.md has no '## kind: {a.get('kind')}'")
        if a.get("look") and "look: " + a["look"] not in blocks:
            err.append(f"{aid}: style.md has no '## look: {a['look']}'")
        refs = a.get("refs", [])
        froms = [r.get("from") for r in refs]
        for f in froms:
            if f not in assets and not (f and os.path.isfile(os.path.join(proj, f))):
                err.append(f"{aid}: ref '{f}' is neither an id nor a file in the project")
        for f in dict.fromkeys(r.get("from") for r in refs if r.get("keep")):  # a style reference is not followed by its id either
            path = os.path.join(proj, f or "")
            real = os.path.realpath(path) if f not in assets and os.path.isfile(path) else ""
            o = drawings.get(real) or drawings.get(file_key(real))
            if o and same_file(path, out_png(proj, o)):
                warn.append(f"{aid}: ref '{f}' is the picture of {o}: write \"from\": \"{o}\", or a change of {o} goes unnoticed")
        if len(froms) != len(set(froms)):
            err.append(f"{aid}: the same ref twice")
        if a.get("seq") and a.get("kind") != assets[seqs(assets)[a["seq"]][0]].get("kind"):
            err.append(f"{aid}: not the same kind as frame 0 of sequence {a['seq']} (one bake for all its frames)")
        if a.get("seq") and "bake" in a and a["bake"] != assets[seqs(assets)[a["seq"]][0]].get("bake"):
            warn.append(f"{aid}: its \"bake\" does nothing: that of frame 0, {seqs(assets)[a['seq']][0]}, counts for all of sequence {a['seq']}")
        if len(refs) > 1 and not all(r.get("role") for r in refs):
            warn.append(f"{aid}: {len(refs)} refs, not every one says its role")
        for r in refs:
            if r.get("same") and not r.get("keep"):
                warn.append(f"{aid}: ref '{r['from']}' checks 'same' but keeps nothing")
    fmt = r"\b(portrait|landscape|square) (format|canvas|picture|orientation)\b|\b\d+:\d+\b|taller than|wider than"
    for kind in sorted({a.get("kind", "") for a in assets.values()}):
        spec = (specs or {}).get("kind: " + kind, {})
        if "key" in spec and not good_key(spec["key"]):
            err.append(f"kind {kind}: \"key\" is {spec['key']!r}, not six hex digits like \"00ff00\"")
        elif "key" in spec and not spec.get("alpha"):
            warn.append(f"kind {kind}: \"key\" does nothing without \"alpha\": true")
        warn += [f"kind {kind}: {w}" for w in bake_slips(spec.get("bake") or {})]
        if "ar" in (specs or {}).get("kind: " + kind, {}) and not re.search(fmt, blocks.get("kind: " + kind, ""), re.I):
            warn.append(f"kind {kind}: spec has an aspect ratio but the text never states the format (the model only reads the text)")
        for name in dict.fromkeys(re.findall(SLOT, blocks.get("kind: " + kind, ""))):
            if name not in blocks:
                warn.append(f"kind {kind}: {{{name}}} goes to the model as it stands: style.md has no '## {name}'")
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


def now(at=None):
    """(the time to the second, the microseconds): a json's "drawn" and "drawn_us"."""
    return (at or datetime.datetime.now()).strftime("%Y-%m-%d %H:%M:%S %f").rsplit(" ", 1)


def when(rec):
    """When a picture was drawn, as text that sorts by time; to the second for one drawn by 0.2.2 or earlier."""
    return str(rec.get("drawn", "")) + ("." + rec["drawn_us"] if "drawn_us" in rec else "")


def drawn_at(proj, aid):
    """When a picture was drawn, from its json (file times do not survive a copy or a git checkout)."""
    side = os.path.join(proj, "out", aid + ".json")
    return when(json.load(open(side))) if os.path.exists(side) else ""


def dep_state(proj, blocks, assets, aid, memo, seen=()):
    """What a copy depends on in the picture it copies: when that was drawn, and a hash of what it is asked to be now,
    its refs and, the same way, every picture it copies in turn (a change anywhere up the chain changes it). memo: one
    dict per call of stale or verdict, so a picture copied along many paths is looked at once."""
    if aid not in memo:
        a, seen = assets[aid], seen + (aid,)
        if a.get("render"):  # a render is asked for by its camera and its model file
            model = os.path.join(proj, a["render"].get("model", ""))
            want = json.dumps([a["render"], file_sha1(model) if os.path.isfile(model) else None], sort_keys=True)
        else:
            want = prompt(blocks, a)
        up = [dep_state(proj, blocks, assets, r["from"], memo, seen) for r in a.get("refs", [])
              if r.get("keep") and r["from"] in assets and r["from"] not in seen]  # not round a circle lint reports
        refs = [r.get("from") for r in a.get("refs", [])]
        memo[aid] = [drawn_at(proj, aid), hashlib.sha1(json.dumps([want, refs, up]).encode()).hexdigest()[:8]]
    return memo[aid]


def stale(proj, blocks, assets):
    """Drawn pictures that no longer match the manifest: the prompt it would get now differs from the one it got, its
    refs are other pictures than the ones it was drawn from, or a picture it copies from (a ref with keep) has been
    redrawn since. Whatever copies a stale picture is stale too. A style ref (no keep) being redrawn does not count:
    the drawing only borrowed its hand. A person can accept a stale picture as it is (serve's "accept"): its json then
    holds the prompt, refs and time it was accepted at, and the state of each picture it copies (dep_state), so a copy
    accepted while its base is stale stays accepted until that base changes again."""
    why, accepted, memo = {}, {}, {}
    for aid, a in assets.items():
        side = os.path.join(proj, "out", aid + ".json")
        if not os.path.exists(out_png(proj, aid)) or not os.path.exists(side):
            continue
        rec = json.load(open(side))
        accepted[aid] = rec.get("accepted", {}).get("from", {})
        if a.get("render"):  # rendered by turn, not drawn: no prompt to compare
            if turn_stale(proj, a, rec):
                why[aid] = turn_stale(proj, a, rec)
            continue
        ok = rec.get("accepted", {})
        since = max(when(rec), str(ok.get("at", "")))
        refs = [r["from"] for r in a.get("refs", [])]
        drawn_from = rec.get("refs", refs)  # older jsons may not say, nor older acceptances: those were of the refs it was drawn from
        states = [(asked(rec.get("prompt")), drawn_from), (asked(ok.get("prompt")), ok.get("refs", drawn_from) if "refs" in rec else refs)]
        text = asked(prompt(blocks, a))
        if text not in [p for p, _ in states]:
            why[aid] = "prompt changed"
        elif (text, refs) not in states:  # this prompt with these refs: nobody has seen a mix of two states
            why[aid] = "refs changed"
        else:
            newer = [r["from"] for r in a.get("refs", []) if r.get("keep") and r["from"] in assets
                     and os.path.exists(out_png(proj, r["from"])) and drawn_at(proj, r["from"]) > since]
            if newer:
                why[aid] = "redrawn since: " + ", ".join(newer)
    grew = True
    while grew:
        grew = False
        for aid, a in assets.items():
            up = [r["from"] for r in a.get("refs", []) if r.get("keep") and r["from"] in why
                  and accepted.get(aid, {}).get(r["from"]) != dep_state(proj, blocks, assets, r["from"], memo)]
            if aid not in why and up and os.path.exists(out_png(proj, aid)):
                why[aid], grew = "drawn from stale " + ", ".join(up), True
    return why


# ---------- one HTTP request ----------

def picture_type(data):
    """png, jpeg or webp by the first bytes (a file's name may lie), or None."""
    return "png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "jpeg" if data[:3] == b"\xff\xd8\xff" else \
        "webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else None


def whole_png(data):
    """Whether these bytes are a PNG from its header to its end, every part unharmed and none of the picture's data
    missing (no Pillow needed)."""
    import zlib
    at, kinds, pixels = 8, [], zlib.decompressobj()
    while data[:8] == b"\x89PNG\r\n\x1a\n" and at + 12 <= len(data):
        end = at + 8 + int.from_bytes(data[at:at + 4], "big")
        if zlib.crc32(data[at + 4:end]) != int.from_bytes(data[end:end + 4], "big") or end + 4 > len(data):
            return False
        kinds.append(data[at + 4:at + 8])
        part, out = data[at + 8:end] if kinds[-1] == b"IDAT" else b"", b""
        try:
            while not pixels.eof and (part or len(out) == 1 << 20):  # all IDAT parts are one stream, with a checksum at its end; a MB at a time
                out = pixels.decompress(part, 1 << 20)
                part = pixels.unconsumed_tail
        except zlib.error:
            return False
        at = end + 4
        if kinds[-1] == b"IEND":
            return kinds[0] == b"IHDR" and pixels.eof
    return False


def same_file(p, q):
    return os.path.realpath(p) == os.path.realpath(q) or \
        os.path.exists(p) and os.path.exists(q) and os.path.samefile(p, q)  # macOS: out/Crow.png is out/crow.png


def cut_off(path):
    """Whether a file is no picture, or a PNG that was not written to its end."""
    with open(path, "rb") as f:
        data = f.read()
    return not {"png": whole_png, "jpeg": lambda d: b"\xff\xd9" in d[-64:],
                "webp": lambda d: len(d) >= 8 + int.from_bytes(d[4:8], "little")}.get(picture_type(data), lambda d: False)(data)


def hide(secret, text):
    """A text for the terminal or a file, without the key in it."""
    return str(text).replace(secret, "***") if secret else str(text)


def codex_says(events, stderr):
    """Codex's own words for why there is no picture, for the terminal: its last error, else its last reply, else the end of
    stderr. Whatever looks like a key is masked: a refused login can come with half of one."""
    inner = lambda e, k: e[k] if isinstance(e.get(k), dict) else {}
    error = lambda e: e.get("message") if e.get("type") == "error" else inner(e, "error").get("message", e.get("error")) if e.get("type") == "turn.failed" else None
    reply = lambda e: inner(e, "item").get("text") if inner(e, "item").get("type") == "agent_message" else None
    said = [m for find in (reply, error) for m in map(find, events) if isinstance(m, str) and m.strip()] or stderr.strip().splitlines() or [""]
    text = said[-1]
    with contextlib.suppress(ValueError, KeyError, TypeError):  # the service's answer as it came: {"error": {"message": ...}}
        text = str(json.loads(text)["error"]["message"])
    keys = sorted((v.strip() for k, v in os.environ.items() if k in ("CODEX_API_KEY", "OPENAI_API_KEY") or len(v.strip()) > 5
                   and re.search(r"KEY|TOKEN|SECRET|PASS", k.upper())), key=len, reverse=True)
    for key in keys:
        text = hide(key if len(key) > 5 else "", text)
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())[:2000]
    # after a label, or in an address's query, all the rest goes: what belongs to it cannot be told for sure
    text = re.sub(r"\?\S.*", "?***", text)
    text = re.sub(r"(?i)((authorization|key|token|secret|password|passwd)\W*?[:=]).*", r"\1 ***", text)
    text = re.sub(r"(?i)\bsk-\S+|\b(bearer|basic) \S+", "***", text)
    text = re.sub(r"[\w+/=.~*:-]{20,}", lambda m: "***" if re.search(r"[\d*]", m.group()) else m.group(), text)
    for key in keys:  # a short one, a stand-in like "key", only now: it would break up the words looked for above
        text = hide(key, text)
    return text[:300]


class Scratch(tempfile.TemporaryDirectory):
    """A temporary folder that never fails to go away: around a paid request, an OSError must mean it was not sent."""
    def cleanup(self):
        try:
            super().cleanup()
        except OSError:
            pass


def http(url, auth=None, body=None, out=None, form=None, pictures=(), timeout=300, heads=None, more=()):
    """One request with curl (Python's urllib has failed SSL checks under uv's Python): (http code, body text); code 0
    and curl's words when there was no answer. body: sent as JSON. form: sent as multipart, with pictures (bytes) as
    "image" fields. heads: a dict that gets the answer's headers, names in lower case. more: further options for curl. auth, the Authorization header ("Key ...", "Bearer ..."), goes in through curl's config on stdin,
    never on the command line, so ps never shows it. -q comes first: no ~/.curlrc, where a trace would write the key to
    a file and a retry would send a paid request twice; a proxy goes in HTTPS_PROXY. The body comes back as it is: hide() the key in what is shown."""
    with Scratch() as tmp:
        cmd = ["curl", "-q", "-sS", "-g", "--proto", "=http,https", "--max-time", str(timeout), "-w", "\n%{http_code}", "-K", "-", *more]
        if body is not None:
            with open(os.path.join(tmp, "body.json"), "w") as f:
                json.dump(body, f)
            cmd += ["-H", "Content-Type: application/json", "--data-binary", "@" + os.path.join(tmp, "body.json")]
        for k, v in (form or {}).items():
            cmd += ["--form-string", f"{k}={v}"]
        for i, data in enumerate(pictures):
            kind = picture_type(data) or "png"
            path = os.path.join(tmp, f"ref{i + 1}.{kind}")
            with open(path, "wb") as f:
                f.write(data)
            cmd += ["-F", f'image=@"{path}";type=image/{kind}']
        if out:
            cmd += ["-L", "-o", out]
        if heads is not None:
            cmd += ["-D", os.path.join(tmp, "heads")]
        conf = f'header = "Authorization: {auth}"\n' if auth else ""
        # the address too: a server's link to a picture may have a key in it. Escaped, or it could add options of its own
        for raw, safe in (("\\", "\\\\"), ('"', '\\"'), ("\n", "\\n"), ("\r", "\\r")):
            url = url.replace(raw, safe)
        p = subprocess.run(cmd, input=f'{conf}url = "{url}"\n', capture_output=True, encoding="utf-8", errors="replace")
        try:
            if heads is not None:
                with open(os.path.join(tmp, "heads"), errors="replace") as f:
                    heads.update((k.strip().lower(), v.strip()) for k, _, v in (l.partition(":") for l in f) if v)
        except OSError:
            pass  # no answer, or unreadable: the request is out all the same
    text, _, code = p.stdout.rpartition("\n")
    if p.returncode or not code.isdigit():
        return 0, hide((auth or "").partition(" ")[2].strip(), p.stderr).strip()[:200] or "curl failed"
    return int(code), text


# ---------- a key colour, for models that cannot draw a transparent background ----------

KEY = "ff00ff"


def good_key(key):
    return isinstance(key, str) and bool(re.fullmatch(r"[0-9a-fA-F]{6}", key))


def rgb_of(key):
    return tuple(int(key[i:i + 2], 16) for i in (0, 2, 4))


def colour(key):
    """ff00ff -> magenta (#ff00ff): models follow the name better than the digits. Only the digits where no name fits."""
    names = ("black", "blue", "green", "cyan", "red", "magenta", "yellow", "white")
    if any(64 <= v <= 191 for v in rgb_of(key)):
        return "#" + key.lower()
    return f"{names[sum((v > 127) << (2 - i) for i, v in enumerate(rgb_of(key)))]} (#{key.lower()})"


CLEAR = r"(?<!-)(?<!semi )(?<!half )(?<!partly )(?<!partially )(?:(?:fully|completely|entirely|totally|truly|true|real|genuine|genuinely|pure)\s+)*transparent"


def on_key(text, key):
    """A prompt that asks for the key colour behind the subject. A kind says "on a transparent background" in its own
    words: those must go, or the model reads two wishes and draws either. A transparent bottle stays one."""
    flat = "flat solid " + colour(key)
    say = lambda m: flat[0].upper() + flat[1:] if m.group(0)[0].isupper() else flat
    text = re.sub(r"(?i),?(?:\s+with)?(?:\s+an?)?(?:\s+(?:real|true|genuine|proper))?\s+alpha\s+channel\b", "", text)
    text = re.sub(rf"(?i)\b{CLEAR}(?=\s+(?:empty\s+|sprite\s+|png\s+)?(?:(?:backgrounds?|backdrops?|canvas|surroundings?|margins?|png)\b"
                  r"|(?:space|sky)\s+(?:in|inside|under|over|to|left|for)\b"
                  r"|(?:space|sky|area)(?:\s+(?:all|around|round|above|behind|below|beside|between|outside|on|at)\b|\s*(?:[.,;:)]|$))))", say, text)
    text = re.sub(rf"(?i)(\b(?:background|picture|canvas|everything\s+else|the\s+rest)(?:\s+is|\s+stays|\s+must\s+be|:)?\s+){CLEAR}\b", lambda m: m.group(1) + flat, text)
    text = re.sub(r"(?i)\b(?:no|without(?:\s+an?y?)?)\s+background(?=\s*(?:[.,;:)]|$))", lambda m: say(m) + " background", text)
    text = re.sub(r"(?i)\b(on|over|with)\s+(?:full\s+|real\s+)?transparency\b", lambda m: f"{m.group(1)} {flat}", text)
    name = colour(key).split()[0]
    return (f"{text} The background: one flat, even, solid {colour(key)}, the same everywhere behind and around the subject and in every gap "
            f"one can see through, like a chroma key screen. No shadow, gradient, glow, texture or floor on it, and no {name} in the subject. "
            f"The background is not part of the drawing: it keeps this pure, full colour whatever the style and its palette say.")


def flattened(data, key):
    """A reference's bytes with the key colour where it is transparent, or as they are when nothing is. The model would
    otherwise see whatever colour hides under alpha 0."""
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    if "A" not in im.getbands() and "transparency" not in im.info:
        return data
    im = im.convert("RGBA")
    if im.getchannel("A").getextrema()[0] == 255:
        return data
    out, buf = Image.new("RGB", im.size, rgb_of(key)), io.BytesIO()
    out.paste(im, mask=im.getchannel("A"))
    out.save(buf, "PNG")
    return buf.getvalue()


def border_colour(rgb, key):
    """The background as the model really drew it, by the picture's border: (colour, how far nine tenths of it stray from
    that, ""), or (None, 0, why it is not a flat key colour). The subject may cover part of the border."""
    w, h = rgb.size
    t = max(1, min(w, h) // 100)
    strips = [rgb.crop(box) for box in ((0, 0, w, t), (0, h - t, w, h), (0, t, t, h - t), (w - t, t, w, h - t))]
    px = [p for s in strips for p in zip(*(c.tobytes() for c in s.split()))]
    apart = lambda p, q: max(abs(a - b) for a, b in zip(p, q))
    hue = lambda p: [c - sum(p) / 3 for c in p]
    size = lambda h: math.sqrt(sum(c * c for c in h))
    want = hue(rgb_of(key))

    def shade(p):
        """Klein's "magenta" beside a muted palette was cc3e6f: strong, and of the key's hue within 45 degrees. White,
        grey, a pale pink or a red is not that."""
        h = hue(p)
        return size(want) > 60 < size(h) and sum(a * b for a, b in zip(h, want)) > 0.7 * size(h) * size(want)
    why = f"the background is not {colour(key)}"
    for meant in (lambda p: apart(p, rgb_of(key)) <= 120, shade):  # near it first: a wine red coat at the border is a shade of it too
        known = {p: meant(p) for p in set(px)}
        like = [p for p in px if known[p]]
        if len(like) >= 0.4 * len(px):
            found = tuple(sorted(c)[len(c) // 2] for c in zip(*like))
            most = lambda off: sorted(off)[len(off) * 9 // 10]
            off = [(p, apart(p, found)) for p in px]
            stray = max(most([d for p, d in off if known[p]]), most([d for p, d in off if known[p] or d <= 28]))  # close to it counts, also past the 120
            if stray <= 28:
                return found, stray, ""
            why = f"the {colour(key)} background is not even"
    return None, 0, why


def cut_out(src, keys, dst):
    """Make the key colour behind the subject transparent: (the background found, ""), written to dst, or (None, why
    not). keys: tried in turn. What is as the border is goes, wherever it is, so also a gap between arm and body. From
    there the cut works inwards, pixel by pixel, for as long as they are part background: each is taken as a mix of
    background and of the subject's colour next to it, which gives its alpha and its own colour. So a pink scarf stays:
    it is nowhere near the background's colour, and where it meets the background its own colour is the scarf's."""
    from PIL import Image, ImageChops, ImageFilter, ImageMath
    im = Image.open(src)
    if im.mode in ("RGBA", "LA") and im.getchannel("A").histogram()[0] >= 0.05 * im.width * im.height:
        return None, "it came with transparency of its own"
    rgb = im.convert("RGB")
    for key in keys:
        back, stray, why = border_colour(rgb, key)
        if back:
            break
    else:
        return None, why
    same = max(stray + 8, 18)  # a small gap between arm and hair was 14 off Klein's even background; 24 bit into pink pixel art
    d = ImageChops.difference(rgb, Image.new("RGB", rgb.size, back)).split()
    far = ImageChops.lighter(ImageChops.lighter(d[0], d[1]), d[2])
    gone = far.point(lambda v: 255 if v <= same else 0)
    gone = ImageChops.darker(gone, gone.filter(ImageFilter.BoxBlur(1)).point(lambda v: 255 if v > 70 else 0))  # one or two alone are grain in the subject
    w, h = rgb.size
    t = max(8, min(w, h) // 50)
    rim = Image.new("L", (w, h), 255)
    rim.paste(0, (t, t, w - t, h - t))  # along the picture's edge more counts: Klein's corners were 26 off, and motion lines up by all that is left
    gone = ImageChops.lighter(gone, ImageChops.darker(rim, far.point(lambda v: 255 if v <= 30 else 0)))
    # and a faint speck, 3x3 at most with background all round it, is grain in the background: one pixel in a corner made
    # the figure as big as the picture. A hair is no speck: it crosses the ring
    rest, strong = Image.new("L", (rgb.width + 8, rgb.height + 8)), Image.new("L", (rgb.width + 8, rgb.height + 8))
    rest.paste(ImageChops.invert(gone), (4, 4))
    strong.paste(far.point(lambda v: 255 if v > 70 else 0), (4, 4))
    ring = rest.filter(ImageFilter.Kernel((5, 5), [int(x in (0, 4) or y in (0, 4)) for y in range(5) for x in range(5)], 16))
    alone = ImageChops.lighter(ring, strong.filter(ImageFilter.MaxFilter(3))).point(lambda v: 0 if v else 255).filter(ImageFilter.MaxFilter(3))
    gone = ImageChops.lighter(gone, alone.crop((4, 4, rgb.width + 4, rgb.height + 4)))
    # the subject's own colour around each pixel: a blur in which what is farthest from the background counts most
    blur = ImageFilter.GaussianBlur(3)
    weight = far.point(lambda v: round(255 * (v / 255) ** 4) if v > same else 0)
    total = weight.filter(blur).convert("F")
    own = [ImageMath.lambda_eval(lambda v: v["min"](v["c"] * 255 / (v["w"] + 0.01), 255), w=total,
                                 c=ImageChops.multiply(c, weight).filter(blur).convert("F")) for c in rgb.split()]
    # too faint to weigh in eight bits: the pixel's own colour then, unless it is a blotch in the background
    sure = ImageChops.lighter(total.convert("L").point(lambda v: min(v * 32, 255)), far.point(lambda v: 0 if v > 50 else 255))
    own = [ImageMath.lambda_eval(lambda v: v["c"] * v["s"] / 255 + v["o"] * (1 - v["s"] / 255), c=c, s=sure.convert("F"), o=o.convert("F")) for c, o in zip(own, rgb.split())]
    have = dict(zip("rgbRGB", [c.convert("F") for c in rgb.split()] + own))
    mean = sum(back) / 3
    size = math.sqrt(sum((c - mean) ** 2 for c in back)) or 1
    tint = [(c - mean) / size for c in back]  # the key's hue, as a direction
    dot = lambda a, b: a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    def share(v, apart=False):
        """How much of a pixel is subject: where it lies between background and subject, or all of it when it lies off
        that line (apart: only how much off). Off it towards the key's hue does not count: JPEG smears colour over an edge."""
        here, there = [v[c] - b for c, b in zip("rgb", back)], [v[c] - b for c, b in zip("RGB", back)]
        a = v["max"](v["min"](dot(here, there) / (dot(there, there) + 1), 1.0), 0.0)
        off = [h - a * t for h, t in zip(here, there)]
        more = v["max"](dot(off, tint), 0.0)
        off = [o - more * t for o, t in zip(off, tint)]
        off = v["max"](v["min"]((dot(off, off) ** 0.5 - 20) / 50, 1.0), 0.0)
        return off if apart else v["convert"](v["max"](v["min"]((v["max"](a, off) - 0.04) / 0.9, 1.0), 0.0) * 255 + 0.5, "L")
    alpha = ImageMath.lambda_eval(share, **have)
    mixed, reach = alpha.point(lambda v: 255 if v < 150 else 0), gone
    most = ImageChops.darker(mixed, far.point(lambda v: 255 if v <= 70 else 0))
    # first up a narrow gap, through what is mostly background; then an edge, a few pixels wide: further in, what looks
    # mixed is the subject's own colour; and at last the pixel after the last mixed one
    for through in [most] * 24 + [mixed] * 8 + [None]:
        near = reach
        for at in ((1, 0), (-1, 0), (0, 1), (0, -1)):  # not cornerwise: that slips through a pixel-art outline
            moved = Image.new("L", rgb.size)  # not ImageChops.offset: that comes in again on the other side
            moved.paste(reach, at)
            near = ImageChops.lighter(near, moved)
        reach = ImageChops.lighter(gone, ImageChops.darker(through, near)) if through else near
    alpha = Image.composite(alpha, Image.new("L", rgb.size, 255), reach)
    alpha.paste(0, mask=gone)
    have.update(a=alpha.convert("F"), o=ImageMath.lambda_eval(lambda v: share(v, True), **have))

    def cleaned(i):
        def channel(v):  # without the background's share, and then with no more of its hue than the subject around has
            c = [v["max"](v["min"](b + (v[n] - b) * 255 / v["max"](v["a"], 16.0), 255.0), 0.0) for n, b in zip("rgb", back)]
            more = dot([x - v[n] for x, n in zip(c, "RGB")], tint)
            # far less of it, where some was taken out: that was too much, so take the colour around
            less = v["max"](v["min"]((-more - 10) / 30, 1.0), 0.0) * v["min"]((255 - v["a"]) / 100, 1.0)
            more = v["max"](more, 0.0) * (1 - v["o"] / 2)  # half where it may be the subject's
            return v["convert"](v["max"](v["min"]((c[i] - more * tint[i]) * (1 - less) + v["RGB"[i]] * less, 255.0), 0.0) + 0.5, "L")
        return channel
    clean = Image.merge("RGB", [ImageMath.lambda_eval(cleaned(i), **have) for i in range(3)])
    out = Image.composite(clean, rgb, reach.filter(ImageFilter.MaxFilter(3)))  # no wider: rust hair behind its outline turned olive on cc3e6f
    out.putalpha(alpha)
    out.save(dst, "PNG")
    return "%02x%02x%02x" % back, ""


def rekey(proj, ids):
    """Cut pictures out again from the originals run kept, after a change of "key" or of this script: nothing is drawn or
    paid for. When it was drawn stays, so copies of the picture stay current; its bake is then older than it."""
    with locked(proj, "key", f"key: a run is drawing in {proj}. Nothing was changed; let it finish first"):
        _, specs, assets, _ = load(proj)
        if set(ids) - set(assets):
            sys.exit(f"key: not in assets.json: {', '.join(sorted(set(ids) - set(assets)))}")
        for aid in ids or assets:
            png, side, raw = files_of(proj, "out", aid)
            text = open(side).read() if os.path.exists(png) and os.path.exists(side) else "{}"
            rec = json.loads(text)
            if "keyed" not in rec:
                if ids:
                    print(f"{aid}\tnot drawn on a key colour: nothing to cut")
                continue
            key = specs.get("kind: " + assets[aid]["kind"], {}).get("key", KEY)
            if not good_key(key):
                sys.exit(f"key: kind {assets[aid]['kind']}: \"key\" is {key!r}, not six hex digits")
            src = raw if os.path.exists(raw) else png  # one that was not cut is its own original
            if file_sha1(src) != rec["keyed"]["raw"]:
                print(f"{aid}\tleft as it is: its original is gone")
                continue
            with Scratch() as tmp:
                cut = os.path.join(tmp, "cut.png")
                try:
                    found, why = cut_out(src, [key, rec["keyed"]["key"]], cut)
                except (OSError, ValueError, SyntaxError) as e:
                    found, why = None, f"{type(e).__name__}: {e}"
                if why:
                    print(f"{aid}\tleft as it is: {why}")
                    continue
                with locked(os.path.join(proj, "out"), "key"):  # against a verdict on the page
                    if not os.path.exists(side) or open(side).read() != text:
                        print(f"{aid}\tleft as it is: it changed while it was being cut")
                        continue
                    if file_sha1(cut) == file_sha1(png) and rec["keyed"].get("found") == found:  # else a key that was cut short: note it now
                        print(f"{aid}\tthe same as before")
                        continue
                    rec["keyed"]["found"] = found
                    rec["keyed"].pop("uncut", None)
                    os.makedirs(os.path.dirname(raw), exist_ok=True)
                    if src == png:
                        with placing(raw) as part:
                            shutil.copy(png, part)
                    with placing(png) as part:
                        shutil.copy(cut, part)
                    write_json(side, rec, ensure_ascii=False)
            print(f"{aid}\tcut out again; bake it again")


# ---------- run ----------

def record(proj, a, version, src, text, secs=0, usage=None, raw=None, **extra):
    """File a picture as out/<id>.png with the json that status, stale, bake and serve read. raw: the picture as it
    came, when src was cut out of it."""
    os.makedirs(os.path.join(proj, "out"), exist_ok=True)
    kept = raw_png(proj, a["id"])
    if os.path.exists(kept):  # of a picture that was moved away by hand: it was paid for, and is not this one's
        aside = files_of(proj, "_rejected", free_name(proj, a["id"] + ".left"))[2]
        os.makedirs(os.path.dirname(aside), exist_ok=True)
        os.replace(kept, aside)
    if raw:
        os.makedirs(os.path.dirname(kept), exist_ok=True)
        with placing(kept) as part:
            shutil.copy(raw, part)
    if os.path.realpath(src) != os.path.realpath(out_png(proj, a["id"])):  # take: it may be drawn there already
        with placing(out_png(proj, a["id"])) as part:
            shutil.copy(src, part)
    drawn, us = now()
    write_json(os.path.join(proj, "out", a["id"] + ".json"),
               {"id": a["id"], "kind": a["kind"], "style": version, "refs": [r["from"] for r in a.get("refs", [])],
                "prompt": text, "drawn": drawn, "drawn_us": us, "seconds": secs, "usage": usage or {},
                **extra}, ensure_ascii=False)


def take(proj, aid, image=None):
    """Form B, Codex drawing in its own session. Without IMAGE: the prompt and reference pictures for ID, exactly as
    run would send them. With IMAGE: file that picture as out/ID.png, as run would, so the rest treats it alike. A
    picture ID already has goes to _rejected/<id>.replaced.png first, with its json."""
    blocks, _, assets, version = load(proj)
    if aid not in assets or assets[aid].get("render"):
        sys.exit(f"{aid}: not a drawn entry in assets.json")
    for o, n, here in twins(proj, assets):
        if here and aid in (o, n):
            sys.exit(f"take: {o} and {n} are one file name on this disk, so one picture would replace the other; rename one in assets.json")
    a = assets[aid]
    if image is None:
        print(prompt(blocks, a))
        refs = [resolve(proj, assets, r["from"]) for r in a.get("refs", [])]
        for i, path in enumerate(refs):
            print(f"ref{i + 1}.png = {os.path.abspath(path)}" + ("" if os.path.exists(path) else "  (NOT DRAWN YET)"))
        return
    own_file(proj, "log.tsv")
    with open(image, "rb") as f:
        data = f.read()  # before anything moves: IMAGE may be out/ID.png itself
    if not whole_png(data):
        sys.exit(f"{image}: not a whole PNG; nothing was filed")
    old, out, text = None, out_png(proj, aid)[:-4], prompt(blocks, a)  # a broken entry stops here, before anything moves
    # drawn straight into out/ and never filed: it stays where it is, there is no earlier picture to keep
    there = os.path.exists(out + ".png") and os.path.samefile(out + ".png", image) and not os.path.exists(out + ".json")
    with Scratch() as tmp:
        new = out + ".png" if there else os.path.join(tmp, "new.png")
        if not there:
            with open(new, "wb") as f:
                f.write(data)
            if os.path.exists(out + ".png") or os.path.exists(out + ".json"):
                old = put_aside(proj, aid, "replaced")
        try:
            record(proj, a, version, new, text, by="session", backend="codex")
        except BaseException as e:  # whatever it is, the old picture comes back
            discard(out + ".json", *([] if there else [out + ".png"]))  # half a record must not look drawn
            if old:
                put_back(proj, aid, old)
            if not isinstance(e, OSError):
                raise
            sys.exit(f"take: {image} could not be filed ({e})" + ("; the old picture is still in place" if old else ""))
    if old:
        print(f"the picture it had is now {os.path.relpath(old, proj)}.png")
    try:
        with open(os.path.join(proj, "log.tsv"), "a") as f:
            f.write(f"{time.strftime('%m-%d %H:%M:%S')}\t{aid}\tok\t0s\t{{}}\ttaken from {called(proj, image)}\tcodex\n")
    except OSError as e:
        print(f"the picture is filed; only its line in log.tsv is missing ({e}). Don't take it again")
    print(out_png(proj, aid))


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
        events = []
        for l in stdout.splitlines():
            if l.startswith("{"):
                try:
                    events.append(json.loads(l))
                except ValueError:  # the last line, cut off by the timeout
                    pass
        usage = next((e.get("usage") for e in events if e.get("type") == "turn.completed"), {})
        thread = next((e.get("thread_id") for e in events if e.get("type") == "thread.started"), None)
        places = [os.path.join(tmp, "out.png")]
        if thread:  # cut off before or while it copied: the picture is still in Codex's store
            places += sorted(glob.glob(os.path.join(GENERATED, thread, "*.png")), key=os.path.getmtime, reverse=True)
        got, why = next((p for p in places if os.path.exists(p) and not cut_off(p)), None), ""
        ok = got is not None
        if not ok and os.path.exists(places[0]):
            why = " out.png is not a whole picture"
        if ok:
            record(proj, a, version, got, text, round(time.time() - t), usage, backend="codex")
    blob = (stderr + stdout)[-2000:]
    state = "ok" if ok else "BLOCKED" if re.search(r"moderation|safety_violations", blob) else "FAIL"
    return state, round(time.time() - t), usage, "" if ok else (blob + why)[-300:].replace("\n", " ").replace("\t", " "), "" if ok else codex_says(events, stderr)


# The other backends. Their calls cost money, so: everything that can be checked is checked before the first one
# (connect), one request per try, and a request that may have been charged is never sent again by itself.

BACKENDS = ("codex", "openrouter", "fal", "openai")
OPENROUTER = "https://openrouter.ai/api/v1"
FAL_RUN = "https://fal.run"  # one request, one answer; fal does not retry these (its queue does)
FAL_SCHEMA = "https://fal.ai/api/openapi/queue/openapi.json"
FAL_API = "https://api.fal.ai/v1"
API_TIMEOUT = 1200  # seconds for one picture, as for Codex
USE_PILLOW = "uv run --with pillow prax.py run ..."
# curl's exit codes for a request that never left: bad address, no such host, nobody listening, no TLS
NOT_SENT = r"curl: \((3|5|6|7|35|60)\)"
REFUSED = (r"(?i:moderat(ion|ed)|content[ _-]?(policy|filter)|safety[ _-]?(system|violation|filter|check)|\bflagged|"
           r"SensitiveContent|error_type\W+refusal)|SAFETY|PROHIBITED_CONTENT")
# a word in the name of what signs a link or opens an account: X-Amz-Signature, apiKey, access_token; and Azure's, Discord's, Facebook's
LEAKS = r"(.*(key|keyid|token|secret|signature|passw(or)?d|passcode|passphrase|credentials?)|sig|sign|signed|pwd|hmac|auth|authorization|pass|expires?|expiry|policy|session|sid|amz|goog)"
LEAKS_WHOLE = ("se", "sp", "sr", "st", "sv", "ex", "is", "hm", "oe", "oh")
USAGE = ("prompt_tokens", "completion_tokens", "input_tokens", "output_tokens", "total_tokens", "cost")


def amount(v):
    """A number an answer reports, also in words ("2E-2"), or None when it is no amount ("1e400", "nan", true)."""
    try:
        n = -1 if isinstance(v, bool) else float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return n if 0 <= n < float("inf") else None


def backend_of(specs, args):
    """(backend, model, edit, quality) for this run: --backend, --model, --edit and --quality, else the "spec:" line under
    "## style", else Codex. The project's models go only with the project's backend, its edit and quality only with its model."""
    spec = specs.get("style", {})
    own = spec.get("backend") or "codex"
    backend = args.get("backend") or own
    spec = spec if backend == own else {}
    model = args.get("model") or spec.get("model")
    edit = args.get("edit") or (None if args.get("model") else spec.get("edit"))
    quality = args.get("quality") or (None if args.get("model") else spec.get("quality")) or None
    if backend not in BACKENDS:
        sys.exit(f"run: no backend '{backend}'; there are {', '.join(BACKENDS)}")
    if backend == "codex" and (model or edit):
        sys.exit(f"run: Codex picks its own image model; to draw with {model or edit} name the backend too (openrouter, fal or openai)")
    if backend == "codex" and quality:
        sys.exit(f"run: Codex cannot be told a quality ({quality}); leave it out, or name a backend that takes one (openrouter, fal or openai)")
    if edit and backend != "fal":
        sys.exit(f"run: only fal has a second model for entries with references (edit); {backend} uses one for both")
    return backend, model, edit, quality


def has_pillow():
    import importlib.util
    return importlib.util.find_spec("PIL") is not None


def fal_model(name):
    """What a fal endpoint takes, from its public schema, put the way OpenRouter puts it."""
    nope = f"run: fal has no image model '{name}'; look at https://fal.ai/models"
    if not re.fullmatch(r"[\w.-]+(/[\w.-]+)+", name):
        sys.exit(nope)
    code, text = http(f"{FAL_SCHEMA}?endpoint_id={name}", timeout=60)
    try:
        doc = json.loads(text)
    except ValueError:
        sys.exit(f"run: cannot read what {name} takes from fal (HTTP {code}): {text[:200]}")
    try:
        kind = doc["info"].get("x-fal-metadata", {}).get("category", "text-to-image")
        body = doc["paths"]["/" + name]["post"]["requestBody"]["content"]["application/json"]["schema"]
        body = doc["components"]["schemas"][body["$ref"].split("/")[-1]]
        props = body["properties"]
    except (KeyError, TypeError, AttributeError):
        sys.exit(nope)
    if kind not in ("text-to-image", "image-to-image") or "prompt" not in props:
        sys.exit(f"run: {name} on fal does not draw a picture from a prompt")
    can = {"needs": [f for f in body.get("required", []) if f not in ("prompt", "image_urls")]}
    for field in ("aspect_ratio", "output_format", "background", "quality"):
        ways = [props[field], *props[field].get("anyOf", [])] if field in props else []
        if field in props:
            can[field] = {"values": next((w["enum"] for w in ways if "enum" in w), [])}
    if "ImageSize" in json.dumps(props.get("image_size", "")):  # takes a width and a height, not only names
        can["image_size"] = True
    if "image_urls" in props:
        refs = props["image_urls"]
        most = re.search(r"(?i)(?:maximum of|up to) (\d+)", refs.get("description", ""))  # often only said in words
        can["input_references"] = {"min": int("image_urls" in body.get("required", [])), "least": refs.get("minItems") or 0,  # least: when there are any
                                   "max": refs.get("maxItems") or (int(most.group(1)) if most else 99)}
    return can


def aimed(how, refs):
    """fal has one endpoint for entries without references and another for those with them: how to reach the right one."""
    return {**how, **how["ends"][bool(refs)]} if "ends" in how else how


def connect(proj, assets, specs, backend, model, edit, quality, todo):
    """What drawing `todo` through this backend needs, checked with free requests only; stops with what to do about it
    when something is missing. Returns how to reach it, for draw_api."""
    how, unset = {"backend": backend, "model": model, "quality": quality}, {}
    if not todo:
        return how
    if backend == "codex":
        if not shutil.which("codex"):
            sys.exit("run: no `codex` command. Install the Codex CLI and log in, or choose another backend: references/backends.md")
        return how
    for a in todo:  # a project from someone else must not get a picture from elsewhere on this disk uploaded
        for r in a.get("refs", []):
            path = resolve(proj, assets, r["from"])
            if outside(proj, path):
                sys.exit(f"run: {a['id']}: its reference '{r['from']}' is outside the project ({os.path.realpath(path)}), and {backend} would "
                         "upload it. If it belongs to this game, copy it into the project's refs/")
    env = {"openrouter": "OPENROUTER_API_KEY", "fal": "FAL_KEY", "openai": "PRAX_IMAGE_KEY"}[backend]
    key = os.environ.get(env, "").strip()
    if re.search(r'[^\x21-\x7e]|["\\]', key):
        sys.exit(f"run: {env} does not look like a key (it has a space, a quote or a line break in it)")
    how.update(env=env, key=key, auth=("Key " if backend == "fal" else "Bearer ") + key if key else None, can=None)
    if backend == "openrouter":
        if not key:
            sys.exit(f"run: {env} is not set. Make a key at https://openrouter.ai/settings/keys and export it in your "
                     "shell profile; it is never written to the project.")
        how["url"] = OPENROUTER
        code, text = http(OPENROUTER + "/images/models", timeout=60)
        try:
            models = {m["id"]: m.get("supported_parameters") or {} for m in json.loads(text)["data"]}
        except (ValueError, KeyError, TypeError):
            sys.exit(f"run: cannot read OpenRouter's list of image models (HTTP {code}): {text[:200]}")
        if not model:
            sys.exit('run: name a model, --model M or spec: {"backend": "openrouter", "model": "M"} under "## style". '
                     f"The list: {OPENROUTER}/images/models")
        if model not in models:
            import difflib
            near = difflib.get_close_matches(model, models, 5, 0.4)
            sys.exit(f"run: OpenRouter has no image model '{model}'" + (f"; close: {', '.join(near)}" if near else "")
                     + f". The list: {OPENROUTER}/images/models")
        code, text = http(OPENROUTER + "/key", how["auth"], timeout=60)  # the list is public, this is not
        if code in (401, 403):
            sys.exit(f"run: OpenRouter refused the key (HTTP {code}): check {env}")
        if code != 200:
            sys.exit(f"run: OpenRouter could not check the key just now ({f'HTTP {code}' if code else text}). Nothing was "
                     "drawn or moved; try again later")
        how["can"] = models[model]
    elif backend == "fal":
        if not key:
            sys.exit(f"run: {env} is not set. Make a key at https://fal.ai/dashboard/keys and export it in your shell "
                     "profile; it is never written to the project.")
        how["ends"] = {}
        for refs, name, field in ((False, model, "model"), (True, edit or model, "edit")):
            some = [a["id"] for a in todo if bool(a.get("refs")) == refs]
            if some and not name:
                sys.exit(f'run: name the fal model for entries with{"" if refs else "out"} references ({", ".join(some)}): '
                         f'--{field} M or spec: {{"backend": "fal", "{field}": "M"}} under "## style". They are at https://fal.ai/models')
            if some:
                how["ends"][refs] = {"model": name, "can": fal_model(name)}
        names = list(dict.fromkeys(e["model"] for e in how["ends"].values()))
        code, text = http(f"{FAL_API}/models/pricing?endpoint_id={','.join(names)}", how["auth"], timeout=60)  # free, but not without the key
        if code == 402 or code >= 400 and re.search(FAL_BROKE, text):  # before a picture moves for --stale
            sys.exit(f"run: fal: HTTP {code}: {hide(key, fal_says(text))[:200]}. Nothing was drawn or moved. {FAL_ACCOUNT}")
        if code in (401, 403):
            sys.exit(f"run: fal refused the key (HTTP {code}): check {env}")
        if not code or code == 429 or code >= 500:  # any other answer: maybe no price, but nothing against the key
            sys.exit(f"run: fal could not check the key just now ({f'HTTP {code}' if code else text}). Nothing was drawn or "
                     "moved; try again later")
        try:
            prices = {p["endpoint_id"]: p for p in json.loads(text)["prices"]}
        except (ValueError, KeyError, TypeError):
            prices = {}
        for end in how["ends"].values():
            p = prices.get(end["model"], {})
            end["price"] = amount(p.get("unit_price")) if p.get("currency") == "USD" else None
            print(f"{end['model']}: " + (f"${p['unit_price']} per {p.get('unit')}" if end["price"] is not None else "price not known"))
        how["model"] = " and ".join(names)
    else:
        how["url"] = url = os.environ.get("PRAX_IMAGE_URL", "").strip().rstrip("/")
        if not url:
            sys.exit("run: PRAX_IMAGE_URL is not set: the address of a server with the OpenAI images API, for example "
                     "http://localhost:8000/v1")
        if not re.fullmatch(r"https?://[^\s@?#]+", url):
            sys.exit("run: PRAX_IMAGE_URL must look like http://localhost:8000/v1; a key goes in PRAX_IMAGE_KEY, not in the address")
        code, text = http(url + "/models", how["auth"], timeout=60)
        if code in (401, 403):
            sys.exit(f"run: the server refused the key (HTTP {code}): check PRAX_IMAGE_KEY")
        if not code:
            sys.exit(f"run: nothing answers at {url} (PRAX_IMAGE_URL): {text}")
        if code in (402, 429) or code >= 500 and code != 501:  # 501: no such route, like 404
            sys.exit(f"run: the server is not ready (HTTP {code} from {url}/models). Nothing was drawn or moved; "
                     + ("top up the account behind PRAX_IMAGE_KEY" if code == 402 else "try again later"))
        try:
            models = [m["id"] for m in json.loads(text)["data"]]
        except (ValueError, KeyError, TypeError):
            models = []
            print(f"run: {url}/models gives no list of models (HTTP {code}), so the model is not checked; does the address end in /v1?")
        if models and not model and len(models) > 1:
            sys.exit(f"run: name one of the server's models with --model: {', '.join(models[:20])}")
        if models and model and model not in models:
            sys.exit(f"run: the server has no model '{model}', only {', '.join(models[:20])}")
        how["model"] = model or (models[0] if models else None)
    for refs in (False, True):  # the same for every API that says what its models take
        some = [a for a in todo if bool(a.get("refs")) == refs]
        end = aimed(how, refs) if some else {}
        if end.get("can") is None:
            continue
        name, takes, formats = end["model"], end["can"].get("input_references"), (end["can"].get("output_format") or {}).get("values", [])
        lo, hi = (max(takes.get("min", 0), takes.get("least", 0) if refs else 0), takes.get("max", 16)) if takes else (0, 0)
        bad = [f"{a['id']} ({len(a.get('refs', []))})" for a in some if not lo <= len(a.get("refs", [])) <= hi]
        if bad:
            sys.exit(f"run: {name} takes " + (f"{lo} to {hi} reference pictures" if hi else "no reference pictures") + f"; not so: {', '.join(bad)}"
                     + (". Name the endpoint that takes them, often the same name with /edit: --edit M, or \"edit\" in the spec" if backend == "fal" and refs and not edit else ""))
        levels = (end["can"].get("quality") or {}).get("values", [])
        if quality and quality not in levels:
            sys.exit(f"run: {name} " + (f"has no quality '{quality}', only {', '.join(map(str, levels))}" if levels else
                                        f"has no quality setting; leave out '{quality}' (--quality, or \"quality\" in the spec)"))
        if levels and not quality:
            unset[name] = levels
        if formats and not set(formats) & {"png", "jpeg", "webp"}:
            sys.exit(f"run: {name} answers only with {', '.join(formats)}; choose one that draws pixels")
        if "png" not in formats and not has_pillow():
            sys.exit(f"run: {name} does not promise a PNG, and converting needs Pillow: {USE_PILLOW}")
    for path in sorted({resolve(proj, assets, r["from"]) for a in todo for r in a.get("refs", [])}):
        if os.path.exists(path) and not picture_type(open(path, "rb").read(12)):
            sys.exit(f"run: {os.path.relpath(path, proj)} is not a PNG, JPEG or WebP picture, so it cannot be a reference")
    print(f"drawing {len(todo)} with {backend}, {how['model'] or 'the model the server runs'}")
    for name, levels in unset.items():
        print(f"{name}: no quality chosen, so its own default counts, and the price depends on it; it takes {', '.join(map(str, levels))} (--quality, or \"quality\" in the spec)")
    for kind, refs in sorted({(a["kind"], bool(a.get("refs"))) for a in todo}):
        end = aimed(how, refs)
        send, lacks, chroma = api_fields(end, specs.get("kind: " + kind, {}))
        more = [f for f in (end["can"] or {}).get("needs", []) if f not in send]
        if more:
            sys.exit(f"run: {end['model']} also needs {', '.join(more)}, which run does not send for kind {kind}"
                     + (' (an "ar" in its spec may do)' if set(more) <= {"aspect_ratio", "image_size"} and not specs.get("kind: " + kind, {}).get("ar") else "")
                     + (" (--quality sends one)" if "quality" in more else "") + "; choose another endpoint")
        for lack in lacks:
            print(f"warn: kind {kind}: {lack}")
        if chroma:
            if not has_pillow():
                sys.exit(f"run: kind {kind}: {end['model'] or 'the model'} is asked for a {colour(chroma)} background, and cutting that out needs Pillow: {USE_PILLOW}")
            from PIL import ImageMath
            if not hasattr(ImageMath, "lambda_eval"):  # or every picture would be paid for and stay uncut
                sys.exit(f"run: kind {kind}: cutting out the background needs a newer Pillow than this one: {USE_PILLOW}")
            print(f"kind {kind}: {end['model'] or 'the model'} draws the background in {colour(chroma)}, and run cuts it out")
    return how


def ratio(s):
    w, h = map(float, s.split(":"))
    return w / h


def pixels(want):
    """About one megapixel in this shape, sides in steps of 16."""
    h = math.sqrt(1024 * 1024 / ratio(want))
    return [max(1, round(side / 16)) * 16 for side in (h * ratio(want), h)]


def api_fields(how, spec):
    """A kind's spec in the API's words: (the fields to send, what this model cannot do or does not say it can, the key
    colour to draw behind the subject and cut out, or None)."""
    can, send, lack = how["can"], {"quality": how["quality"]} if how["quality"] else {}, []
    want, clear = spec.get("ar"), spec.get("alpha")
    if can is None:  # the OpenAI images API: a size in pixels
        send["output_format"] = "png"
        if want:
            send["size"] = "x".join(map(str, pixels(want)))
        if clear and "key" not in spec:
            send["background"] = "transparent"
            lack.append("wants a transparent background, and the server does not say whether its model can draw one; "
                        "run `check` on the pilot. If it cannot, give the kind's spec a \"key\" colour, which run then cuts out")
        return send, lack, spec.get("key") if clear else None
    key, values = None, lambda field: (can.get(field) or {}).get("values", [])
    fmt = next((f for f in ("png", "webp") if f in values("output_format")), None)
    if fmt:
        send["output_format"] = fmt
    if clear and "transparent" in values("background") and (fmt or not values("output_format")):
        send["background"] = "transparent"
    elif clear:
        key = spec.get("key", KEY)
    if want and can.get("image_size"):
        send["image_size"] = dict(zip(("width", "height"), pixels(want)))
    elif want:
        near = min((v for v in values("aspect_ratio") if re.fullmatch(r"[\d.]+:[\d.]+", v)),
                   key=lambda v: abs(math.log(ratio(v) / ratio(want))), default=None)
        if near:
            send["aspect_ratio"] = near
        if not near or abs(ratio(near) - ratio(want)) > 0.05 * ratio(want):  # check's tolerance
            lack.append(f"wants {want}; {how['model']} " + (f"has {near} at the nearest" if near else "takes no aspect ratio")
                        + ", so `check` may fail these pictures")
    return send, lack, key


def draw_api(proj, blocks, specs, assets, version, a, how):
    """One picture through an images API: one request, never sent again from here. Returns what draw does. Besides ok,
    BLOCKED and FAIL (nothing was charged, worth another try) the state is LIMIT (too many requests, or busy: wait),
    STOP (the key or the credit: a person must act) or UNSURE (may have been charged, and there is no picture)."""
    import base64
    how, heads = aimed(how, a.get("refs")), {}
    t, text = time.time(), prompt(blocks, a, how["backend"])
    fields, _, chroma = api_fields(how, specs.get("kind: " + a["kind"], {}))
    send = {"prompt": on_key(text, chroma) if chroma else text, **fields}
    if how["model"] and how["backend"] != "fal":  # fal has it in the address
        send["model"] = how["model"]
    refs = []
    for r in a.get("refs", []):
        path = os.path.realpath(resolve(proj, assets, r["from"]))  # looked up again: a link may have changed since connect
        if outside(proj, path):
            return "STOP", 0, {}, f"its reference '{r['from']}' now points outside the project: {path}"
        with open(path, "rb") as f:
            refs.append(f.read())
    if chroma:
        try:
            refs = [flattened(data, chroma) for data in refs]
        except Exception as e:  # Pillow says a broken picture in many ways
            return "STOP", 0, {}, f"a reference cannot be put on the key colour ({type(e).__name__}: {e})"
    staging = Scratch()  # before the request: with no room for it, nothing is paid
    links = [f"data:image/{picture_type(d) or 'png'};base64,{base64.b64encode(d).decode()}" for d in refs]
    if how["backend"] == "openrouter":
        if refs:
            send["input_references"] = [{"type": "image_url", "image_url": {"url": link}} for link in links]
        code, got = http(how["url"] + "/images", how["auth"], send, timeout=API_TIMEOUT)
    elif how["backend"] == "fal":
        if refs:
            send["image_urls"] = links
        code, got = http(f"{FAL_RUN}/{how['model']}", how["auth"], send, timeout=API_TIMEOUT, heads=heads)
    elif refs:
        code, got = http(how["url"] + "/images/edits", how["auth"], form=send, pictures=refs, timeout=API_TIMEOUT)
    else:
        code, got = http(how["url"] + "/images/generations", how["auth"], send, timeout=API_TIMEOUT)
    try:
        ans = json.loads(got)
    except ValueError:
        ans = None
    ans = ans if isinstance(ans, dict) else {"error": ans} if ans else {}
    usage = ans["usage"] if isinstance(ans.get("usage"), dict) else {}
    units = heads.get("x-fal-billable-units")
    unread = any(v is not None and amount(v) is None for v in (units, usage.get("cost")))
    units = amount(units)
    usage = {k: amount(v) if k == "cost" else int(amount(v)) for k, v in usage.items()  # only numbers under known names, no words
             if k in USAGE and amount(v) is not None}
    if units is not None:
        usage["billable_units"] = units
        if how.get("price") is not None:
            usage["cost"] = round(units * how["price"], 6)
    items = ans.get("data") or ans.get("images") or [ans.get("image")]
    items = [d for d in items if isinstance(d, dict)] if isinstance(items, list) else []
    item = next((d for d in items if d.get("b64_json") or d.get("url")), None)
    if not 200 <= code < 300 or not item:
        state, err = api_error(how, code, got, ans)
        usage.update({"unread_cost": 1} if unread else {})  # it may have been charged: run says so
        if state in ("FAIL", "LIMIT") and (usage.get("cost") or usage.get("billable_units") or unread):  # it failed and was charged all the same
            state = "UNSURE" if state == "FAIL" else "STOP"  # waiting for a limit that charges would go on paying
    elif isinstance(ans.get("has_nsfw_concepts"), list) and any(ans["has_nsfw_concepts"]):
        state, err = "BLOCKED", "fal's safety checker flagged the picture and sent a black one"
    else:
        state, err, data, filing = "ok", "", None, False
        with staging as tmp:
            png = os.path.join(tmp, "out.png")
            try:
                data = base64.b64decode(item["b64_json"].split(",")[-1]) if item.get("b64_json") else fetched(item["url"], tmp)
                if picture_type(data) == "png":
                    if b"IEND" not in data[-64:]:
                        raise ValueError("the PNG is cut off")
                    with open(png, "wb") as f:
                        f.write(data)
                else:
                    converted(data, png)
                extra, raw = {k: v for k, v in (("quality", how["quality"]), ("cost", usage.get("cost"))) if v is not None}, None
                if chroma:
                    extra["keyed"] = {"key": chroma, "sent": send["prompt"], "raw": file_sha1(png)}
                    try:
                        found, why = cut_out(png, [chroma], os.path.join(tmp, "cut.png"))
                    except Exception as e:  # whatever it is, the picture is paid for: it is filed as it came
                        found, why = None, f"{type(e).__name__}: {e}"
                    extra["keyed"].update({"uncut": why} if why else {"found": found})
                    if why:
                        err = f"filed as it came, not cut out: {why}"
                    else:
                        png, raw = os.path.join(tmp, "cut.png"), png
                filing = True
                record(proj, a, version, png, text, round(time.time() - t), usage, raw, backend=how["backend"], model=how["model"], **extra)
            except Exception as e:  # it is drawn and paid for: keep what came, and do not draw it again unasked
                usage["unfiled"] = 1  # run warns that it may be charged twice, also when the batch stops
                state, err = "UNSURE", f"the picture came but cannot be filed ({type(e).__name__}: {e})"
                if isinstance(e, ImportError):  # every other picture would end the same way
                    state, err = "STOP", f"the server sent a picture that is not a PNG, and converting needs Pillow: {USE_PILLOW}"
                if filing or getattr(e, "errno", None) in (errno.ENOSPC, errno.EDQUOT):
                    state = "STOP"  # the disk: the next picture could not be filed either
                if filing:  # half a record must not look drawn
                    done, kept = files_of(proj, "out", a["id"])[:2], raw_png(proj, a["id"])
                    mine = False
                    with contextlib.suppress(OSError):  # an earlier picture's, which record could not move away, stays
                        mine = raw and os.path.exists(kept) and file_sha1(kept) == extra["keyed"]["raw"]
                    discard(*done, *([kept] if mine else []))
                if data:
                    name, nos = f"{a['id']}.unfiled-{time.strftime('%m%d-%H%M%S')}.{picture_type(data) or 'bin'}", []
                    for folder in ("_rejected", "", None):  # the only copy: beside the manifest, or outside the project, rather than nowhere
                        try:
                            at = tempfile.mkdtemp(prefix="prax-") if folder is None else os.path.join(proj, folder)
                            os.makedirs(at, exist_ok=True)
                            with placing(os.path.join(at, name)) as part:
                                with open(part, "wb") as f:
                                    f.write(data)
                            err += f"; what came is in {os.path.join(at if folder is None else folder, name)}"
                            break
                        except OSError as no:
                            nos.append(str(no))
                    else:
                        err += f"; nor could it be kept in _rejected/ ({nos[0]}) or anywhere else"
    return state, round(time.time() - t), usage, " ".join(hide(how["key"], err).split())[:500]


def discard(*paths):
    """Remove half-written files, as far as the disk lets us."""
    for path in paths:
        try:
            os.remove(path)
        except OSError:
            pass


def fetched(url, tmp):
    """The picture behind a link in the answer. Fetching is free, so it gets three tries; the key does not go along."""
    for _ in range(3):
        code, why = http(url, out=os.path.join(tmp, "fetched"))
        if code == 200:
            return open(os.path.join(tmp, "fetched"), "rb").read()
    raise ConnectionError(f"its link gave HTTP {code} {why}".strip())  # without the link: what signs it is as good as a key


def converted(data, png):
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB").save(png, "PNG")


def api_error(how, code, got, ans):
    """(state, words for the log) for an answer without a picture."""
    err = ans.get("error") or ans.get("detail") or ans.get("message") or ans or got.strip() or "an empty answer"  # decoded first: hide() misses an escaped key
    if isinstance(err, list):  # fal: a list of what is wrong, each with the whole input in it
        err = "; ".join(f"{d.get('type')}: {d.get('msg')}" if isinstance(d, dict) and "msg" in d else
                        str({k: v for k, v in d.items() if k != "input"} if isinstance(d, dict) else d) for d in err)
    e = err if isinstance(err, dict) else {}
    meta = e["metadata"] if isinstance(e.get("metadata"), dict) else {}
    late = 200 <= code < 300
    if late and re.fullmatch(r"[45]\d\d", str(e.get("code"))):
        code = int(e["code"])  # OpenRouter: an error after the headers went out comes as 200
    show = lambda x, n: hide(how["key"], x)[:n]  # before it is cut, or half a key could stay
    says = show(e.get("message") or err, 300) + (f" ({show(meta['raw'], 150)})" if meta.get("raw") else "")
    limit, words = meta.get("limit_source"), f"HTTP {code}: {says}"
    if not code:
        return ("FAIL", got) if re.search(NOT_SENT, got) else ("UNSURE", "no answer, " + got)
    if code in (408, 504, 524):
        return "UNSURE", words
    if code == 401:
        return "STOP", f"{words}. The key was refused: check {how['env']}"
    if how["backend"] == "fal" and (code == 402 or re.search(FAL_BROKE, says)):
        return "STOP", f"{words}. {FAL_ACCOUNT}"
    if code == 402 and limit == "openrouter_in_flight_budget":
        return "STOP", f"{words}. Too much is running at once for the balance: run again in a minute with a lower --par, or add credit"
    if code == 402 or "insufficient_quota" in str(err):
        return "STOP", f"{words}. No credit left: " + ("add some at https://openrouter.ai/settings/credits" if how["backend"] == "openrouter"
                                                       else "top up the account behind PRAX_IMAGE_KEY") + ", then run again"
    if limit == "openrouter_key_limit" and not late:  # also as a 429, which waiting does not cure
        return "STOP", f"{words}. The key may not do this, or its own spending limit is used up"
    if code in (429, 503, 529):
        return "UNSURE" if late else "LIMIT", words
    if code < 500 and not limit and re.search(REFUSED, json.dumps(err)):  # a 5xx is trouble, not a refusal of this picture
        return "BLOCKED", words
    if code == 403:
        return "STOP", f"{words}. The key may not do this, or its own spending limit is used up"
    # What is never charged, so may be sent again. fal's docs: 500 and up (but maybe wrong input, 422). OpenRouter's: 502,
    # and what is refused before the model starts; not what breaks off inside a 200 (late). Another server's 5xx may come from a gateway, after the picture was drawn.
    free = code >= 500 if how["backend"] == "fal" else 400 <= code < 500 or code == 502 and how["backend"] == "openrouter"
    return "FAIL" if free and not late else "UNSURE", words


def free_name(proj, stem):
    """<stem>, <stem>2, <stem>3...: the first that nothing in _rejected/ has."""
    name, n = stem, 2
    while any(map(os.path.exists, files_of(proj, "_rejected", name))):
        name, n = f"{stem}{n}", n + 1
    return name


def put_aside(proj, aid, slug):
    """out/<id>.png and .json (and out/raw/<id>.png) -> _rejected/<id>.<slug>.png and .json, or <slug>2, <slug>3...:
    never over an earlier one. Returns where, without the ending. All of them move or none does."""
    os.makedirs(os.path.join(proj, "_rejected"), exist_ok=True)
    name = free_name(proj, f"{aid}.{slug}")
    dst = os.path.join(proj, "_rejected", name)
    try:
        for old, new in zip(files_of(proj, "out", aid), files_of(proj, "_rejected", name)):
            if os.path.exists(old):
                os.makedirs(os.path.dirname(new), exist_ok=True)
                os.replace(old, new)
    except OSError:
        put_back(proj, aid, dst)
        raise
    return dst


def put_back(proj, aid, dst):
    """Undo put_aside."""
    for old, new in zip(files_of(proj, "out", aid), files_of(proj, "_rejected", os.path.basename(dst))):
        if os.path.exists(new):
            os.replace(new, old)


def chosen(cmd, args, known):
    """--only as a set, None without it (everything). A name that is not there stops the command, and so does an empty
    list: a slip must not become a run of everything, or of nothing."""
    if args.get("only") is None:
        return None
    only = set(args["only"].split(",")) - {""}  # as they are: an id may begin or end with a space
    if not only:
        sys.exit(f"{cmd}: --only names nothing; leave it out for everything")
    if only - set(known):
        sys.exit(f"{cmd}: --only names what assets.json does not have: {', '.join(map(repr, sorted(only - set(known))))}")
    return only


RUN_GIVE_UP = 6 * 3600  # seconds of --wait in a row with nothing drawn: past the 5-hour limit, so not the limit


@contextlib.contextmanager
def locked(folder, cmd, busy=None):
    """Hold a folder's lock: what looks whether something is paid for, and then pays, must not run twice at once. busy:
    what to stop with when another process has it; without it, wait. The lock is on the folder itself, so it leaves no
    file behind and ends with the process, however that ends. Windows cannot lock a folder, nor can some network disks:
    there nothing stops a second one, and on a disk like that it says so."""
    held = None
    try:
        import fcntl
        held = os.open(folder, os.O_RDONLY)
        fcntl.flock(held, fcntl.LOCK_EX | (fcntl.LOCK_NB if busy else 0))
    except BlockingIOError:
        os.close(held)
        sys.exit(busy)
    except ImportError:
        pass
    except FileNotFoundError:
        pass  # no such project: load says it
    except OSError as e:
        if held is not None:
            os.close(held)
            held = None
        if e.errno not in (errno.ENOTSUP, errno.EOPNOTSUPP, errno.ENOSYS, errno.ENOLCK, errno.EBADF, errno.EINVAL):
            sys.exit(f"{cmd}: cannot lock {folder} against a second {cmd} ({e}). Nothing was drawn or moved")
        print(f"{cmd}: this disk cannot lock {folder} ({e}): nothing stops a second {cmd} there, so don't start one", flush=True)
    try:
        yield
    finally:
        if held is not None:
            os.close(held)


def run(proj, args):
    with locked(proj, "run", f"run: another run is already drawing in {proj} (or waiting for a limit, with --wait). Nothing was "
                "drawn or moved; let it finish, or stop it first"):
        return batch(proj, args)


def never(proj, assets, aid, blocked):
    """Why run will not draw this one even when asked to, or ""."""
    return "rendered: run turn again" if assets[aid].get("render") else \
        "BLOCKED before, so not sent again: reword it as a new entry" if aid in blocked else ""


def plan(proj, assets, outdated, blocked, only, redraw):
    """What a run draws, what each entry lacks for it, and the drawn pictures that are outdated or that this run outdates:
    (ids, id -> refs that will be neither there nor drawn, or copied (keep) and outdated, id -> why). Every entry is looked
    at after what it is drawn from. redraw: also draw outdated ones, and those the run outdates when something it draws
    copies them. outdated None: only what is missing counts."""
    late, can, lack = dict(outdated or {}), {}, {}
    there = lambda i: os.path.exists(out_png(proj, i))
    sure = lambda i: can[i] and (not there(i) or i in (outdated or {}))  # drawn whether or not anything copies it

    def look(i):
        if i in can:
            return
        refs = [r for r in assets[i].get("refs", []) if r["from"] in assets]
        for r in refs:
            look(r["from"])
        if outdated is not None and there(i) and i not in late:  # one without a json is never older than what it copies, as in stale
            filed = os.path.exists(os.path.join(proj, "out", i + ".json"))
            up = [r["from"] for r in refs if r.get("keep") and (r["from"] in late and r["from"] not in outdated or filed and sure(r["from"]))]
            if up:
                late[i] = "copies " + ", ".join(up) + ", which this run redraws or outdates"
        lack[i] = [r["from"] for r in refs if not (can[r["from"]] and (not there(r["from"]) or r["from"] in late))
                   and (not there(r["from"]) or r.get("keep") and r["from"] in late)]
        can[i] = (only is None or i in only) and (redraw or not there(i)) and not never(proj, assets, i, blocked) and not lack[i]
    for i in assets:
        look(i)
    going = [i for i in assets if sure(i)]
    for i in going:
        going += {r["from"] for r in assets[i].get("refs", []) if r.get("keep") and r["from"] in late} - set(going)
    return going, lack, late


def only_complete(proj, assets, first, outdated, blocked, only, redraw):
    """Stop because --only leaves out a picture that a selected one is drawn from: the drawing would never start, or be a
    copy of an outdated picture, stale and paid for again at once. Says which ids would do."""
    queue, lines, add = [a["id"] for a in first], {}, []
    asked_for = set(only if redraw else queue)
    while True:  # what is added may lack something too, or outdate another: all of it in one message
        n = len(queue)
        going, lack, late = plan(proj, assets, outdated, blocked, asked_for | set(add), True)
        for i in queue:
            for f in lack[i]:
                no = never(proj, assets, f, blocked)
                if not no and f not in queue:
                    queue.append(f)
                if f in asked_for and not no:
                    continue
                state = "not drawn yet" if not os.path.exists(out_png(proj, f)) else f"stale ({outdated[f]})" if f in outdated else f"it {late[f]}"
                lines.setdefault((i, f), f"  {i} is drawn from {f}: {state}" + (f"; {no}" if no else ""))
                if not no and f not in add:
                    add.append(f)
        if len(queue) == n:
            break
    more = [i for i in assets if i in queue or i in going]  # what this run would have drawn, and what that needs
    old = any(os.path.exists(out_png(proj, i)) for i in more)
    sys.exit("run: nothing was drawn or moved, because this run does not draw what the selected entries need:\n"
             + "\n".join(lines.values()) + (f"\nadd them: --only {shlex.quote(','.join(more))}" + (" --stale 1" if old else "") if add else "")
             + ("\nor accept the stale ones as they are, in serve" if any(": stale" in l for l in lines.values()) else ""))


def batch(proj, args):
    """Draws what is missing. Returns the entries it was asked for that still have no picture."""
    par, wait_s = int(args.get("par", 3)), int(args.get("wait", 0))
    lock = threading.Lock()
    blocks, specs, assets, version = load(proj)
    own_file(proj, "log.tsv")
    only = chosen("run", args, assets)
    err, warn = lint(proj, blocks, assets, specs)
    for w in warn:
        print("lint:", w)
    if err:
        sys.exit("\n".join("lint: " + e for e in err) + "\nfix assets.json / style.md first")

    def wanted(assets, also=()):
        blocked = {l.split("\t")[1] for l in open_log(proj) if "\tBLOCKED\t" in l}
        return [a for a in assets.values() if (not os.path.exists(out_png(proj, a["id"])) or a["id"] in also)
                and a["id"] not in blocked and (only is None or a["id"] in only) and not a.get("render")]  # renders come from turn
    near = list(only or ())  # and all they are drawn from: a broken record elsewhere stops nothing here
    for i in near:
        near += {r["from"] for r in assets[i].get("refs", []) if r["from"] in assets} - set(near)
    outdated = stale(proj, blocks, assets if only is None else {i: assets[i] for i in assets if i in near}) if args.get("stale") or only is not None else None
    blocked = {l.split("\t")[1] for l in open_log(proj) if "\tBLOCKED\t" in l}
    going, lack, late = plan(proj, assets, outdated, blocked, only, bool(args.get("stale")))
    old = {k: v for k, v in late.items() if k in going or k in outdated and (only is None or k in only)} if args.get("stale") else {}
    first = wanted(assets, old)
    wait_for = {a["id"]: lack[a["id"]] for a in first if lack[a["id"]]}  # one left out leaves out what is drawn from it
    if only is not None and wait_for:
        only_complete(proj, assets, first, outdated, blocked, only, bool(args.get("stale")))
    # not drawn yet, and it copies an outdated picture that stays: it would be stale, and paid for again, at once
    held, more = set(), True
    while more:  # nor what waits for one of these
        more = {k for k, lack in wait_for.items() if k not in old and k not in held
                and any(f in held or os.path.exists(out_png(proj, f)) for f in lack)}
        held |= more
    first = [a for a in first if a["id"] in going or a["id"] not in old and a["id"] not in held]
    how = connect(proj, assets, specs, *backend_of(specs, args), first)  # before anything is moved or paid
    api, checked = how["backend"] != "codex", {a["id"] for a in first}
    if args.get("stale"):  # move the stale ones aside (kept for comparison), then they are simply not drawn yet
        why_not = lambda k: never(proj, assets, k, blocked) or "it is drawn from " + ", ".join(
            f"{f} ({never(proj, assets, f, blocked) or 'left out too'})" for f in wait_for[k])
        for k in [k for k in wait_for if k in held]:
            print(f"{k}\tnot drawn: {why_not(k)}")
        for k in [k for k in old if assets[k].get("render")]:  # Codex does not draw these
            print(f"{k}\tstale ({old.pop(k)}), rendered: run turn again")
        for aid, why in old.items():
            if aid in going:
                put_aside(proj, aid, "stale")
                print(f"{aid}\tstale ({why}), redrawing")
            else:  # nothing would draw it: the picture stays
                print(f"{aid}\tstale ({why}), left as it is: {why_not(aid)}")
    for aid in [k for k, a in assets.items() if a.get("render") and not os.path.exists(out_png(proj, k))
                and (only is None or k in only)]:  # rejected in serve, or deleted: Codex does not draw these
        print(f"{aid}\tnot rendered: run turn again")
    idle, told = 0, set()  # seconds waited since the last picture was drawn; what Codex said of it
    settled, unsure, costs = set(), [], []  # over all rounds: blocked or maybe charged, so not tried again; maybe charged; USD
    tries, fails = {}, [0]  # for an API over all rounds too: an entry gets two tries, not two after every limit
    while True:
        if not api:  # connect checked the project as it was: what is edited or rejected during a --wait is for the next run
            blocks, specs, assets, version = load(proj)
            tries, fails = {}, [0]
        todo = [a for a in wanted(assets) if a["id"] not in settled and a["id"] not in held and (not api or a["id"] in checked)]
        quota, got, said = threading.Event(), [], {}

        def ready(a):  # a picture still being drawn may be there already, half written
            half = {out_png(proj, i) for i in running.values()}
            return all(os.path.exists(p) and p not in half for p in (resolve(proj, assets, r["from"]) for r in a.get("refs", [])))

        def one(a):
            try:
                state, secs, usage, err, *own = draw_api(proj, blocks, specs, assets, version, a, how) if api else \
                    draw(proj, blocks, assets, version, a, args)
            except OSError as no:  # no room for the request's files, no curl: stop, but still with the totals below
                if not api:
                    raise
                state, secs, usage, err, *own = "STOP", 0, {}, f"cannot send the request ({type(no).__name__}: {no})"
            for root in {os.path.abspath(proj), os.path.realpath(proj)}:  # the log is shared with the project
                err = err.replace(root + os.sep, "")
            cost = (usage or {}).get("cost")
            with lock:
                got.append(state)
                if state == "LIMIT":  # turned away, not tried
                    tries[a["id"]] -= 1
                said["FAIL" if state == "UNSURE" else state] = err
                if state == "FAIL" and any(own):  # Codex's words; an API's stand in err, on the entry's own line
                    said["words"] = own[0]
                paid = state == "UNSURE" or state not in ("ok", "BLOCKED") and any((usage or {}).get(k) for k in ("cost", "billable_units", "unread_cost", "unfiled"))
                if state == "BLOCKED" or paid or (api and state == "ok"):  # ok too: rejected during a --wait, it waits for
                    settled.add(a["id"])                                  # the next run instead of being paid for again as it was
                if paid:
                    unsure.append(a["id"])
                if isinstance(cost, (int, float)):
                    costs.append(cost)
                if not (api and state == "LIMIT"):  # being turned away does not end a row of failures
                    fails[0] = fails[0] + 1 if state in ("FAIL", "UNSURE") else 0
                if api and fails[0] >= 3:  # also when another request met a limit: waiting would not help
                    said["STOP"] = said.get("STOP") or f"three failures in a row, the last one: {err}"
                if fails[0] >= 3 or state in ("LIMIT", "STOP"):
                    quota.set()  # three plain failures in a row: from Codex, almost always the usage limit
                try:
                    with open(os.path.join(proj, "log.tsv"), "a") as f:
                        f.write(f"{time.strftime('%m-%d %H:%M:%S')}\t{a['id']}\t{state}\t{secs}s\t{json.dumps(usage)}\t{err}\t{how['backend']}"
                                + (f"\t{aimed(how, a.get('refs'))['model'] or ''}\t{'' if cost is None else cost}" if api else "")
                                + (f"\t{how['quality']}" if how["quality"] else "") + "\n")
                except OSError as no:
                    if not api:
                        raise
                    quota.set()  # stop paying, but still say below what was paid for
                    said["STOP"] = said.get("STOP") or f"log.tsv cannot be written: {no}"
            print(f"{a['id']}\t{state}\t{secs}s" + (f"\t{err}" if api and err else ""), flush=True)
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
                    if state not in ("FAIL", "LIMIT", "STOP"):
                        todo = [a for a in todo if a["id"] != aid]
        # those still running when the round was stopped have ended by now
        left = [a["id"] for a in todo if a["id"] not in settled and not os.path.exists(out_png(proj, a["id"]))]
        if got and set(got) == {"FAIL"}:
            quota.set()  # every try failed: with one or two left there are never three failures in a row
        idle = 0 if "ok" in got else idle
        # an API says when it is the limit; from Codex a row of failures is all there is to go by
        limit = quota.is_set() and (not api or "LIMIT" in said and "STOP" not in said)
        if quota.is_set() and "words" in said and said["words"] not in told:  # once, not after every wait
            told.add(said["words"])
            print(f"Codex says: {said['words']}", flush=True)
        if limit and wait_s and idle < RUN_GIVE_UP:
            s = min(wait_s, RUN_GIVE_UP - idle)  # the last wait only up to the limit, then one more try
            print((f"{said['LIMIT']}; " if api else "usage limit? ") + f"waiting {s}s, {len(left)} left", flush=True)
            time.sleep(s)
            idle += s
            continue
        if api:
            why = said.get("STOP") or (said["LIMIT"] + (f"; still so after waiting {idle / 3600:.1f} h" if wait_s else
                                                        "; run again later, or with --wait SECONDS") if limit else
                                       f"only failures, the last one: {said.get('FAIL')}")
        else:
            why = f"nothing drawn after waiting {idle / 3600:.1f} h: not the usage limit, see log.tsv" if quota.is_set() and wait_s \
                else "only failures: usage limit?"
        print((f"STOPPED ({why}) " if quota.is_set() else "finished ") + (f"- not drawn: {', '.join(left)}" if left else ""),
              flush=True)
        missing = [k for k, a in assets.items() if (only is None or k in only) and not a.get("render") and not os.path.exists(out_png(proj, k))]
        rest = [k for k in missing if k not in left and k not in unsure]
        if rest:  # blocked, now or in an earlier run, or rejected since: a run does not try these again by itself
            print(f"no picture either, and not tried again: {', '.join(rest)} (see status)")
        if unsure:
            print(f"may have been charged, but no picture was filed, so not sent again: {', '.join(unsure)}. Look at the "
                  "account's activity page or the server's log; running again draws, and pays for, them once more: the person decides")
        if costs:
            print(f"cost: ${sum(costs):.4f}, as reported for {len(costs)} calls")
        return missing


def open_log(proj):
    path = os.path.join(proj, "log.tsv")
    return open(path).read().splitlines() if os.path.exists(path) else []


def status(proj):
    blocks, specs, assets, _ = load(proj)
    blocked = {l.split("\t")[1] for l in open_log(proj) if "\tBLOCKED\t" in l}
    old = stale(proj, blocks, assets)
    for aid, a in assets.items():
        if os.path.exists(out_png(proj, aid)):
            s = f"stale ({old[aid]})" if aid in old else "ok"
        else:  # a render comes back only from turn, never from run
            s = "BLOCKED" if aid in blocked else "- (rendered: run turn again)" if a.get("render") else "-"
        print(f"{aid}\t{a['kind']}\t{s}" + (f"\tseq {a['seq']}" if a.get("seq") else ""))
    for glb, s in lift_stale(proj).items():
        print(f"{glb}\tmodel\t{s}")
    err, warn = lint(proj, blocks, assets, specs)
    for e in err + warn:
        print("lint:", e)


# ---------- look ----------

def enclosed(solid):
    """Where a mask (255: solid) has gaps that nothing leads to from outside the picture."""
    from PIL import ImageDraw, ImageOps
    m = ImageOps.expand(solid, 1, 0)
    ImageDraw.floodfill(m, (0, 0), 255)
    return ImageOps.invert(ImageOps.crop(m, 1))


def filled(im, b):
    """An RGBA picture with the "fill" of these settings behind what is see-through inside the drawing."""
    from PIL import Image
    if "fill" not in b:
        return im
    under = Image.alpha_composite(Image.new("RGBA", im.size, "#" + b["fill"].lstrip("#")), im)
    return Image.composite(under, im, enclosed(im.getchannel("A").point(lambda v: 255 if v > 249 else 0)))


def eaten(im):
    """How much of an RGBA picture is half see-through inside the drawing, the way an image tool's removal of the background
    leaves a light grey or white part: a wide grey patch that fades into what is solid around it. Not that: a gap (clear,
    with a thin soft edge), glass (it ends at its outline), a coloured glow. On a small copy, whose pixels each stand for a
    square: one pixel in it that is solid, or clear, decides for all."""
    from PIL import ImageChops, ImageFilter
    k, a = max(1, max(im.size) // 256), im.getchannel("A")
    some = lambda test: a.point(lambda v: 255 if test(v) else 0).reduce(k).point(lambda v: 255 if v else 0)
    solid = some(lambda v: v > 249)
    half = ImageChops.subtract(enclosed(solid), some(lambda v: v <= 8))
    share = lambda m: m.histogram()[255] / (m.width * m.height)
    if share(half.filter(ImageFilter.MinFilter(3))) < 0.005:  # without its rim, or every soft edge counts. On 348 pictures: 0.02% at most
        return 0                                              # where nothing is wrong, 7% and more where it is
    low, rim = a.reduce(k), ImageChops.darker(half, solid.filter(ImageFilter.MaxFilter(3)))
    # it fades: nearly solid beside what is solid, or, where it is steep, less so one step further in. A pane is the same all over
    step = ImageChops.subtract(low, low.filter(ImageFilter.MinFilter(3)))
    steep = step.point(lambda v: 255 if v >= 8 else 0)
    fades = ImageChops.lighter(low.point(lambda v: 255 if v >= 240 else 0), ImageChops.darker(low.point(lambda v: 255 if v > 215 else 0), steep)).histogram(rim)
    r, g, b = im.convert("RGB").reduce(k).split()
    tint = ImageChops.subtract(ImageChops.lighter(ImageChops.lighter(r, g), b), ImageChops.darker(ImageChops.darker(r, g), b)).histogram(half)
    deep = sum(low.histogram(ImageChops.darker(half, step.point(lambda v: 255 if v else 0)))[:240])  # and it goes deeper by degrees
    return share(half) if fades[255] > fades[0] and deep > 0.002 * low.width * low.height and sum(tint[:41]) > sum(tint) / 2 else 0


def check(proj, ids):
    from PIL import Image, ImageChops
    _, specs, assets, _ = load(proj)
    if set(ids) - set(assets):
        sys.exit(f"check: not in assets.json: {', '.join(sorted(set(ids) - set(assets)))}")
    for aid in ids or assets:
        path, a = out_png(proj, aid), assets[aid]
        if not os.path.exists(path):
            continue
        im, spec, warn = Image.open(path), specs.get("kind: " + a["kind"], {}), []
        im = im.convert("RGBA") if "transparency" in im.info else im  # a palette, or one colour that is see-through
        if "ar" in spec:
            w, h = map(float, spec["ar"].split(":"))
            if abs(im.width / im.height - w / h) > 0.05 * w / h:  # Codex picks among a few sizes near the asked one
                warn.append(f"aspect {im.width}x{im.height}, want {spec['ar']}")
        alpha = im.getchannel("A") if im.mode in ("RGBA", "LA") else None
        if spec.get("alpha"):
            if alpha is None or alpha.histogram()[0] < 0.05 * im.width * im.height:
                why = None
                with contextlib.suppress(OSError, ValueError):  # no json, or a broken one: status is where that shows
                    why = json.load(open(files_of(proj, "out", aid)[1])).get("keyed", {}).get("uncut")
                warn.append("no transparent background" + (f" (not cut out: {why})" if why else ""))
            else:
                box = alpha.point(lambda v: 255 if v > 128 else 0).getbbox() or (0, 0, 0, 0)
                hit = [e for e, v, lim in (("left", box[0], 2), ("top", box[1], 2), ("right", im.width - box[2], 2),
                                           ("bottom", im.height - box[3], 2)) if v < lim]
                bad = [e for e in hit if e not in spec.get("touch", [])]
                if bad:
                    warn.append("touches the " + "/".join(bad) + " edge")
        line = {k: v for k, v in (bake_line(specs, assets, aid) or {}).items() if k != "fill" or BAKE[k][1](v)}  # lint names a wrong one
        share = eaten(filled(im.convert("RGBA"), line)) if alpha is not None and not line.get("glow") else 0
        if share:
            first = seqs(assets)[a["seq"]][0] if a.get("seq") else aid
            warn.append(f"half see-through inside the drawing ({share:.0%} of the picture): did the removal of the background take a light part "
                        "with it? Look at it on dark (sheet --bg '#101014'); redraw it" + (
                            "; its \"fill\" does not reach it, a gap leads there from outside" if "fill" in line else
                            ", or give its \"bake\" a \"fill\"" if first == aid else
                            f", or give the \"bake\" of {first} a \"fill\", for all frames of {a['seq']}"))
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
            if r.get("same") == "silhouette" and not os.path.exists(resolve(proj, assets, r["from"])):
                warn.append(f"silhouette not compared: {r['from']} has no picture; draw that first")
            elif r.get("same") == "silhouette" and alpha is not None:
                ref = Image.open(resolve(proj, assets, r["from"])).convert("RGBA").getchannel("A").resize(im.size)
                diff = ImageChops.difference(alpha.point(lambda v: 255 if v > 128 else 0),
                                             ref.point(lambda v: 255 if v > 128 else 0))
                share = diff.histogram()[255] / (im.width * im.height)
                if share > 0.02:
                    warn.append(f"silhouette moved {share:.1%} against {r['from']}")
            elif r.get("same") == "silhouette":
                warn.append(f"silhouette not compared with {r['from']}: the picture has no transparency")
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


def scene(proj, out, size="1280x720", fill=None, puts=(), say=None, pixel=1, tile=False):
    from PIL import Image, ImageDraw
    _, specs, assets, _ = load(proj)
    old_bake = bake_old(proj, specs, assets)
    unbaked = {}  # id -> why its drawing is used

    def pick(item):  # an id is what the game shows: the baked picture, cropped, so h is the creature's own height
        why = old_bake.get(item)
        if why == "":
            return baked_png(proj, item)
        if why and os.path.exists(out_png(proj, item)):
            unbaked[item] = why
        return resolve(proj, assets, item)
    W, H = map(int, size.split("x"))
    frame = Image.new("RGB", (W, H), (0, 0, 0))
    rs = Image.NEAREST if pixel > 1 else Image.LANCZOS
    if fill:  # cover the frame, centred; or, with tile, repeat it unscaled (a baked floor tile)
        im = Image.open(pick(fill)).convert("RGBA")  # pasted by its alpha: the colour bake bleeds under it must not show
        if tile:
            for x in range(0, W, im.width):
                for y in range(0, H, im.height):
                    frame.paste(im, (x, y), im)
        else:
            s = max(W / im.width, H / im.height)
            im = im.resize((round(im.width * s), round(im.height * s)), rs)
            frame.paste(im, ((W - im.width) // 2, (H - im.height) // 2), im)
    for p in puts:  # ITEM:x:y:h, x the centre, y the foot (or both its anchor), h the height, all in frame pixels
        item, x, y, h = p.rsplit(":", 3)
        im = Image.open(pick(item)).convert("RGBA")
        foot, (w, tall) = None, im.size  # a frame, or what has an "anchor", has a foot of its own, which engines get too
        if old_bake.get(item) == "":
            foot = anchor_of(proj, specs, assets, item)
        im = im.resize((max(1, round(im.width * int(h) / im.height)), int(h)), rs)
        ax, ay = (round(foot[0] * im.width / w), round(foot[1] * im.height / tall)) if foot else (im.width // 2, im.height)
        frame.paste(im, (int(x) - ax, int(y) - ay), im)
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
    if unbaked:
        print("scene: the drawing, with any empty margin, stands in for " + ", ".join(f"{i} ({why})" for i, why in unbaked.items()))


# ---------- bake ----------

def ar_box(w, h, ar):
    """The middle of a w x h picture in this ratio, in whole pixels."""
    cw, ch = max(1, min(w, h * ratio(ar))), max(1, min(h, w / ratio(ar)))
    x, y = round((w - cw) / 2), round((h - ch) / 2)
    return x, y, x + round(cw), y + round(ch)


def kept_box(im, b):
    """The part of the model's picture that bake_one keeps: the thing without its margin, then the middle in the ratio "ar"; or
    the box with_crop found."""
    if isinstance(b.get("crop"), tuple):  # never from a file: JSON has none
        return b["crop"]
    box = (0, 0, *im.size)
    if not b.get("glow") and b.get("crop", True) and im.getchannel("A").getextrema()[0] < 255:  # the margin the model leaves varies
        box = im.getchannel("A").point(lambda v: 255 if v > b.get("alpha", 128) else 0).getbbox() or box
    if "ar" in b:  # a fixed frame (a card): crop the middle to that ratio
        x, y, x1, y1 = ar_box(box[2] - box[0], box[3] - box[1], b["ar"])
        box = (box[0] + x, box[1] + y, box[0] + x1, box[1] + y1)
    return box


def with_crop(proj, b, size):
    """The settings b for a picture of this size, with a crop that is another entry's worked out: the box that one keeps of
    its own picture, at the same shares of this one. The other's "ar" is in it, so b's own is left out."""
    from PIL import Image
    if not isinstance(b.get("crop"), dict):
        return b
    other = filled(Image.open(out_png(proj, b["crop"]["as"])).convert("RGBA"), b["crop"])
    whole = kept_box(other, b["crop"])
    x0, y0, x1, y1 = [round(v * size[i % 2] / other.size[i % 2]) for i, v in enumerate(whole)]
    x0, y0 = min(x0, size[0] - 1), min(y0, size[1] - 1)
    fits = abs(size[0] * other.height / (size[1] * other.width) - 1) <= 0.02  # "shape": scaled as that one's crop is, to the pixel
    return {**{k: v for k, v in b.items() if k != "ar"}, "crop": (x0, y0, max(x1, x0 + 1), max(y1, y0 + 1)),
            "shape": (whole[2] - whole[0], whole[3] - whole[1]) if fits else None}


def share_in(p, size, box):
    """A point as shares of a picture of this size -> as shares of a box cut out of it; outside the box, below 0 or above 1."""
    return [(p[i] * size[i] - box[i]) / (box[i + 2] - box[i]) for i in (0, 1)]


def bake_one(im, b):
    """The model's picture -> the game's: fill, crop to the thing, scale keeping its shape, palette, hard alpha, wrap, glow.
    b is the kind's bake: line, e.g. {"size": 56, "resample": "box", "palette": ["0b0710", ...], "alpha": 110}."""
    from PIL import Image, ImageChops
    im = filled(im.convert("RGBA"), b)
    box = kept_box(im, b)
    if b.get("glow"):  # added in-game: the model's "black" is dark grey and its glow runs to the edge; both show as a box
        w, h = im.size
        rgb = Image.eval(im.convert("RGB"), lambda v: max(0, v - 24) * 255 // 231)
        fade = Image.new("L", (w, h))
        fade.putdata([int(255 * max(0.0, min(1.0, (0.5 - ((x / w - .5) ** 2 + (y / h - .5) ** 2) ** .5) / .2)))
                      for y in range(h) for x in range(w)])
        im = Image.composite(rgb, Image.new("RGB", (w, h)), fade).convert("RGBA")
    im = im.crop(box)
    rs = {"box": Image.BOX, "nearest": Image.NEAREST}.get(b.get("resample"), Image.LANCZOS)
    if b.get("seamless"):  # the model does not reliably draw tiles that wrap: blend in a copy shifted by half
        n = b.get("size", min(im.size))
        im = im.resize((n * 4, n * 4), rs)
        w, h = im.size
        mask = Image.new("L", (w, h))
        mask.putdata([int(255 * min(1, 2.5 * min(x, w - 1 - x) / w) * min(1, 2.5 * min(y, h - 1 - y) / h))
                      for y in range(h) for x in range(w)])
        im = Image.composite(im, ImageChops.offset(im, w // 2, h // 2), mask)
    w, h = b["shape"] if isinstance(b.get("shape"), tuple) and not b.get("seamless") else im.size
    s = b["w"] / w if "w" in b else b["h"] / h if "h" in b else b["size"] / max(w, h) if "size" in b else 1
    im = im.resize((max(1, round(w * s)), max(1, round(h * s))), rs)
    a = im.getchannel("A")
    if "palette" in b or "colors" in b:
        if "palette" in b:
            hexes = (["000000"] if b.get("glow") else []) + b["palette"]
            pal = Image.new("P", (1, 1))
            flat = [int(h.lstrip("#")[i:i + 2], 16) for h in hexes for i in (0, 2, 4)]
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


def baked_png(proj, aid):
    return os.path.join(proj, "baked", aid + ".png")


def settings(specs, assets, aid):
    """The settings an entry is baked with, its own "bake" laid over its kind's bake: line, or None when it has neither.
    A sequence has those of its frame 0. An entry's size, w or h takes the place of all three, and so do its palette or
    colors: bake_one looks at one of each, and the kind's could be the one it looks at."""
    seq = assets[aid].get("seq")
    a = assets[seqs(assets)[seq][0]] if seq else assets[aid]
    b = specs.get("kind: " + a["kind"], {}).get("bake", {} if seq else None)
    b = b if isinstance(b, dict) else None  # bake: 64, say: lint names it
    if "bake" in a:
        gone = {k for one in (("size", "w", "h"), ("palette", "colors")) if set(one) & set(a["bake"]) for k in one}
        b = {**{k: v for k, v in (b or {}).items() if k not in gone}, **a["bake"]}
    if isinstance((b or {}).get("crop"), dict):  # no setting, lint says so; and bake_line writes one
        b = {**b, "crop": True}
    # a render's frame is the camera's, the same for every view and frame: keep it whole, nothing to align
    return {**b, "align": False, "crop": False} if a.get("render") and b is not None else b


def crop_owner(specs, assets, aid):
    """The entry whose crop this one takes, also through one that takes its own from a third, and "" or why it can't."""
    path = [aid]
    while isinstance(name := (settings(specs, assets, path[-1]) or {}).get("crop"), str):
        path.append(name)
        if name not in assets:
            return name, f"there is no entry {name!r}"
        if name in path[:-1]:
            return name, "the crops go round in a circle: " + " -> ".join(path)
        if assets[name].get("seq"):
            return name, f"{name} is a frame of {assets[name]['seq']}, and a sequence has one crop for all its frames; name a single picture"
    return path[-1], ""


def bake_line(specs, assets, aid):
    """The settings an entry is baked with (settings), or None. A "crop" that names another entry becomes that entry and what
    its own crop goes by, {"as": ID, "alpha": 110}: so a change over there shows in the notes too."""
    b = settings(specs, assets, aid)
    if not isinstance((b or {}).get("crop"), str):
        return b
    like, why = crop_owner(specs, assets, aid)
    return b if why else {**b, "crop": {"as": like, **{k: v for k, v in (settings(specs, assets, like) or {}).items() if k in ("crop", "alpha", "ar", "glow", "fill")}}}


def crop_from(b):
    """The entry that a bake_line takes its crop from, or None."""
    return b["crop"]["as"] if isinstance((b or {}).get("crop"), dict) else None


def bake_notes(proj):
    """baked/bake.json: id -> the settings its picture was baked with."""
    path = os.path.join(proj, "baked", "bake.json")
    return json.load(open(path)) if os.path.exists(path) else {}


def anchor_of(proj, specs, assets, aid):
    """The point of baked/<aid>.png, in its pixels, by which it is put down: a frame has that of its sheet, a single
    picture the "anchor" it was baked with, or None."""
    from PIL import Image
    if assets[aid].get("seq"):
        return json.load(open(os.path.join(proj, "baked", assets[aid]["seq"] + ".sheet.json")))["anchor"]
    b = bake_notes(proj).get(aid, bake_line(specs, assets, aid)) or {}
    if "anchor" not in b or crop_from(b) and not os.path.exists(out_png(proj, crop_from(b))):  # that one rejected: bake_old says so
        return None
    im = Image.open(out_png(proj, aid)).convert("RGBA")
    return [round(p * side) for p, side in zip(share_in(b["anchor"], im.size, kept_box(filled(im, b), with_crop(proj, b, im.size))), Image.open(baked_png(proj, aid)).size)]


def bake_old(proj, specs, assets):
    """id -> why baked/<id>.png is not what the game should have now, or "" when it is. A frame also needs the rest of its
    sequence: it holds pixels of frame 0. A bake with no note of its settings (0.2.0 and earlier) counts as made with
    these: some projects work on baked/ with a script of their own, which a surprise bake would undo."""
    notes, why, sheets = bake_notes(proj), {}, under_sheet(proj, assets, *seqs(assets))
    for aid in assets:
        src, dst, b = out_png(proj, aid), baked_png(proj, aid), bake_line(specs, assets, aid)
        like = crop_from(b)
        why[aid] = "not baked" if not os.path.exists(dst) or aid in sheets else \
            "its drawing was rejected or is gone" if not os.path.exists(src) else \
            "bake older than the drawing" if os.path.getmtime(dst) < os.path.getmtime(src) else \
            f"it is cropped like {like}, whose drawing was rejected or is gone" if like and not os.path.exists(out_png(proj, like)) else \
            f"bake older than the drawing of {like}, which it is cropped like" if like and os.path.getmtime(dst) < os.path.getmtime(out_png(proj, like)) else \
            "" if notes.get(aid, b) == b else \
            "bake: line changed since the bake" if b is not None else "its kind has no bake: line any more"
    for name, ids in seqs(assets).items():
        if not sheet_matches(proj, name, assets, ids) or any(why[i] for i in ids):
            why.update({i: why[i] or OLD_SEQ for i in ids})
    return why


OLD_SEQ = "bake older than its sequence"


def bake(proj, args):
    _, specs, assets, _ = load(proj)
    only = chosen("bake", args, [*assets, *seqs(assets)])
    if collisions(proj, specs, assets)[0]:
        sys.exit("bake: nothing baked. " + "; ".join(collisions(proj, specs, assets)[0]))
    os.makedirs(os.path.join(proj, "baked"), exist_ok=True)
    with locked(os.path.join(proj, "baked"), "bake"):  # a second one waits, or each would lose the other's notes
        bake_all(proj, args, specs, assets, only)


def bake_all(proj, args, specs, assets, only):
    from PIL import Image
    n, groups, notes, unknown, old = 0, seqs(assets), bake_notes(proj), [], bake_old(proj, specs, assets)

    def note(ids, b):
        notes.update(dict.fromkeys(ids, b))
        write_json(os.path.join(proj, "baked", "bake.json"), notes)

    def current(ids, b):
        """Whether these need no baking. Those from before there were notes get theirs, so the next change is seen."""
        if args.get("force") or any(old[i] for i in ids):
            return False
        if not set(ids) <= set(notes):
            unknown.extend(ids)
            note(ids, b)
        return True

    def placed(what, aid, b):
        """b with the crop it takes from another entry worked out, or None when there is none to take."""
        if not isinstance(b.get("crop"), (str, dict)):
            return b
        like, why = crop_owner(specs, assets, aid)
        why = why or ("" if os.path.exists(out_png(proj, like)) else f"{like} is not drawn yet, or was rejected")
        if why:
            print(f"{what}\tnot baked: it takes its crop from another entry, but {why}")
            return None
        size, other = (Image.open(out_png(proj, i)).size for i in (aid, like))
        line = with_crop(proj, b, size)
        if not line["shape"]:
            print("{}\tWARN {}x{}, and {}, which it is cropped like, {}x{}: not one shape, so the two will not fit on each other".format(what, *size, like, *other))
        return line
    for aid in assets:
        b = bake_line(specs, assets, aid)
        if assets[aid].get("seq") or b is None or not os.path.exists(out_png(proj, aid)) or (only and aid not in only):
            continue
        if not current([aid], b) and (line := placed(aid, aid, b)) is not None:
            with placing(baked_png(proj, aid)) as part:
                bake_one(Image.open(out_png(proj, aid)), line).save(part, "PNG")
            note([aid], b)  # after the picture: cut off in between, it is baked again
            n += 1
    for name, ids in groups.items():  # a sequence is baked as one: one crop box, one scale, aligned to frame 0
        if only and name not in only and not only & set(ids):
            continue
        if not all(os.path.exists(out_png(proj, i)) for i in ids):
            print(f"{name}\tnot every frame is drawn yet")
            continue
        b = bake_line(specs, assets, ids[0])
        if not current(ids, b) and (line := placed(name, ids[0], b)) is not None:
            bake_seq(proj, name, ids, assets, line)
            note(ids, b)
            n += len(ids)
    if unknown:
        print(f"{len(unknown)} baked before their settings were noted, taken as they are; if a bake: line changed since, --force 1")
    print(f"baked {n}")


# ---------- frame sequences ----------

def sheet_matches(proj, name, assets, ids):
    """Whether baked/<name>.sheet.json has these frames, in this order, with these ms (as bake_seq writes them), and its
    picture is there."""
    side = os.path.join(proj, "baked", name + ".sheet.json")
    try:
        frames = json.load(open(side))["frames"]
    except (FileNotFoundError, ValueError, KeyError):  # not there, or cut off while it was written
        return False
    return os.path.exists(side[:-5] + ".png") and [(f["id"], f["ms"]) for f in frames] == [(i, assets[i].get("ms", 125)) for i in ids]


def seqs(assets):
    """Sequence name -> its frame ids in manifest order: the assets that carry "seq": NAME."""
    out = {}
    for aid, a in assets.items():
        if a.get("seq"):
            out.setdefault(a["seq"], []).append(aid)
    return out


def warp(im, s, dx, dy):
    """Scale by s about the centre, then shift by (dx, dy) pixels."""
    from PIL import Image
    cx, cy = im.width / 2, im.height / 2
    return im.transform(im.size, Image.AFFINE, (1 / s, 0, cx - (cx + dx) / s, 0, 1 / s, cy - (cy + dy) / s), Image.BICUBIC)


def ink(im):
    """Where the drawing is: alpha, or for an opaque picture how far each pixel is from the corner colour."""
    from PIL import Image, ImageChops
    im = im.convert("RGBA")
    if im.getchannel("A").getextrema()[0] < 255:
        return im.getchannel("A")
    rgb = im.convert("RGB")
    return strongest(ImageChops.difference(rgb, Image.new("RGB", im.size, rgb.getpixel((0, 0)))))


def solid(*ims):
    """Whether none of these RGBA pictures has any transparency."""
    return all(im.getchannel("A").getextrema()[0] == 255 for im in ims)


def strongest(diff):
    """The channel that differs most: yellow on white is a drawing too."""
    from PIL import ImageChops
    r, g, b = diff.split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b)


def overlap(a, b):
    from PIL import ImageChops, ImageStat
    return ImageStat.Stat(ImageChops.darker(a, b)).sum[0] / (ImageStat.Stat(ImageChops.lighter(a, b)).sum[0] or 1)


def align(a, b):
    """The scale and shift (s, dx, dy) that lay ink b most over ink a (soft intersection over union), searched coarse
    to fine: scale within ±10%, shift within about 1/8 of the picture. Not by the outer box: a foot that steps out
    moves the box, not the body."""
    from PIL import Image
    s, dx, dy = 1.0, 0, 0
    for k, step, n, r in ((16, 0.01, 10, 8), (4, 0.004, 3, 4), (2, 0.002, 2, 2)):  # (shrink, scale step, steps, shift)
        A = a.resize((max(1, a.width // k), max(1, a.height // k)), Image.BOX)
        B = b.resize(A.size, Image.BOX)
        _, s, dx, dy = max((overlap(A, warp(B, s + i * step, x, y)), s + i * step, x * k, y * k)
                           for i in range(-n, n + 1) for x in range(round(dx / k) - r, round(dx / k) + r + 1)
                           for y in range(round(dy / k) - r, round(dy / k) + r + 1))
    return round(s, 4), dx, dy


def pin(base, im, cells=64, still=32):
    """Where frame im differs little from frame 0 (base), use frame 0's pixels: Codex redraws every line of every
    frame, and that jitters in play. Blocks are 1/cells of the long side (finer than one art pixel of pixel art drawn
    on a 1/48 grid). A block is still when its mean difference is under `still` of 255: after aligning, a redrawn but
    unmoved part differs by under ~10 (same colours, edges off by part of a pixel), a part that moved by 100 or more.
    Its 8 neighbours must be still too, so the seam never runs through a moving part. Returns (frame, share pinned)."""
    from PIL import Image, ImageChops, ImageFilter
    flat = lambda x: Image.composite(x.convert("RGB"), Image.new("RGB", x.size), x.getchannel("A"))
    diff = ImageChops.difference(flat(base), flat(im))
    d = ImageChops.lighter(strongest(diff) if solid(base, im) else diff.convert("L"),
                           ImageChops.difference(base.getchannel("A"), im.getchannel("A")))
    c = max(1, max(im.size) // cells)
    grid = d.resize((max(1, im.width // c), max(1, im.height // c)), Image.BOX)
    keep = grid.point(lambda v: 255 if v < still else 0).filter(ImageFilter.MinFilter(3))
    inked = ImageChops.lighter(ink(base), ink(im)).resize(grid.size, Image.BOX).point(lambda v: 255 if v else 0)
    share = ImageChops.multiply(keep, inked).histogram()[255] / (inked.histogram()[255] or 1)
    return Image.composite(base, im, keep.resize(im.size, Image.NEAREST)), share


def bake_seq(proj, name, ids, assets, b):
    """Frames -> aligned to frame 0, pinned (unless the bake says "align": false), cropped to the box of all of them,
    all scaled alike, then the sheet."""
    from PIL import Image
    ims = [Image.open(out_png(proj, i)).convert("RGBA") for i in ids]
    ims = [im if im.size == ims[0].size else im.resize(ims[0].size, Image.LANCZOS) for im in ims]
    frames, a0 = [ims[0]], ink(ims[0])
    for aid, im in zip(ids[1:], ims[1:]):
        if b.get("align") is False:  # meant to change size (an explosion, growing): aligning would undo it
            frames.append(im)
            continue
        p = align(a0, ink(im))
        moved = warp(im, *p)
        if solid(ims[0], im):
            moved = Image.alpha_composite(Image.new("RGBA", im.size, ims[0].getpixel((0, 0))), moved)  # opaque stays opaque: background where the shift left nothing
        f, share = pin(ims[0], moved)
        frames.append(f)
        print(f"{aid}\tscale {p[0]} shift {p[1]},{p[2]}\tpinned {share:.0%} of the drawing" +
              ("\tWARN little stays as in frame 0: redrawn, not moved? see the onion picture" if share < 0.2 else ""))
    least = lambda f: b.get("alpha", 128) if f.getchannel("A").getextrema()[0] < 255 else 64  # an opaque picture has colour distances
    boxes = [ink(f).point(lambda v, n=least(f): 255 if v > n else 0).getbbox() for f in frames] if b.get("crop", True) else []
    boxes = [x for x in boxes if x] or [(0, 0, *ims[0].size)]
    box = (min(x[0] for x in boxes), min(x[1] for x in boxes), max(x[2] for x in boxes), max(x[3] for x in boxes))
    if isinstance(b.get("crop"), tuple):  # another entry's
        box = b["crop"]
    b, fill = {k: v for k, v in b.items() if k != "fill"}, b  # before the crop, which may cut a hole open
    out = [bake_one(filled(f, fill).crop(box), {**b, "crop": False}) for f in frames]
    side = os.path.join(proj, "out", ids[0] + ".json")  # a render knows where the floor is, the same in every view
    g = json.load(open(side)).get("ground") if assets[ids[0]].get("render") and os.path.exists(side) else None
    if "anchor" in b:
        g = share_in(b["anchor"], ims[0].size, box)
    if g and "ar" in b:  # that point in the whole picture -> in what is left of it
        size = (box[2] - box[0], box[3] - box[1])
        g = share_in(g, size, ar_box(*size, b["ar"]))
    write_seq(proj, name, out, [assets[i].get("ms", 125) for i in ids], ids,
              g and [round(g[0] * out[0].width), round(g[1] * out[0].height)], "turn" if assets[ids[0]].get("render") else "manifest", single=True)


def write_seq(proj, name, frames, ms, labels, anchor=None, source="manifest", single=False, **extra):
    """Frames of one size -> baked/<name>.sheet.png and .sheet.json (one row; each frame's rectangle, order and ms; the
    anchor, unless given: bottom centre of frame 0's drawing, the same point in every frame; the source: manifest, turn
    or motion; extra keys), with single each frame as baked/<label>.png, .gif to watch, .onion.png to see what changes: the frames, and under each one in pink where it differs
    from frame 0."""
    from PIL import Image, ImageChops
    W, H = frames[0].size
    base = os.path.join(proj, "baked", name)
    os.makedirs(os.path.dirname(base), exist_ok=True)
    sheet = Image.new("RGBA", (W * len(frames), H))
    for i, f in enumerate(frames):
        sheet.paste(f, (i * W, 0))
    a = ink(frames[0]).getbbox() or (0, 0, W, H)
    k = max(1, 256 // H)  # watch small sprites enlarged, pixel for pixel
    big = lambda im: im.resize((W * k, H * k), Image.NEAREST if k > 1 else Image.LANCZOS)
    on_grey = lambda im: Image.alpha_composite(Image.new("RGBA", im.size, (128, 128, 128, 255)), im).convert("RGB")
    views = [on_grey(big(f)) for f in frames]
    onion = Image.new("RGB", (W * k * len(frames), H * k * 2), (36, 36, 40))
    for i, f in enumerate(frames):
        diff = ImageChops.difference(f.convert("RGB"), frames[0].convert("RGB"))
        d = ImageChops.lighter(strongest(diff) if solid(f, frames[0]) else diff.convert("L"),
                               ImageChops.difference(f.getchannel("A"), frames[0].getchannel("A")))
        moved = big(d.point(lambda v: 255 if v > 32 else 0))
        dim = Image.blend(views[i], Image.new("RGB", views[i].size, (128, 128, 128)), 0.6)
        onion.paste(views[i], (i * W * k, 0))
        onion.paste(Image.composite(Image.new("RGB", dim.size, (255, 45, 149)), dim, moved), (i * W * k, H * k))
    meta = {
        "image": os.path.basename(base) + ".sheet.png", "size": [sheet.width, H], "anchor": anchor or [(a[0] + a[2]) // 2, a[3]],
        "source": source, "frames": [{"id": l, "x": i * W, "y": 0, "w": W, "h": H, "ms": m} for i, (l, m) in enumerate(zip(labels, ms))], **extra}
    with contextlib.ExitStack() as put:  # all are written before the first is put in place; the .json goes last
        with open(put.enter_context(placing(base + ".sheet.json")), "w") as f:
            json.dump(meta, f, indent=1)
        for path, im in [(base + ".sheet.png", sheet), (base + ".onion.png", onion)] + [(baked_png(proj, l), f) for l, f in zip(labels, frames) if single]:
            im.save(put.enter_context(placing(path)), "PNG")
        views[0].save(put.enter_context(placing(base + ".gif")), "GIF", save_all=True, append_images=views[1:], duration=ms, loop=0)
        with contextlib.suppress(FileNotFoundError):  # cut off from here on, there is no sheet rather than a mixed one
            os.remove(base + ".sheet.json")


def made_by(meta, name):
    """What wrote a .sheet.json: manifest, turn or motion. Older ones do not say."""
    return meta.get("source") or ("motion" if [f["id"] for f in meta["frames"]] == [f"{name}.{i}" for i in range(len(meta["frames"]))]
                                  else "manifest")


def motion_old(proj, specs, assets, meta):
    """Why a sheet of motion's is not the game's any more, or "": a drawing it was made from has been rejected or redrawn
    since, is to be baked another way or played at another speed, its baked picture is another one now (a script of the
    project's, bake --force 1), or its sequence has other frames. Sheets of 0.2.0 and earlier do not say what they were
    made from, and some do not say from which baked picture. What is gone from the manifest is not compared with it."""
    if not os.path.exists(os.path.join(proj, "baked", meta["image"])):
        return "its .sheet.png is gone"
    seq, made = meta.get("made_from_seq"), meta.get("made_from", {})
    if seq in seqs(assets) and seqs(assets)[seq] != list(made):
        return f"{seq}, which it was made from, has other frames now"
    for aid, (sha, b, ms, *pixels) in made.items():
        if not os.path.exists(out_png(proj, aid)):
            return f"{aid}, which it was made from, was rejected or is gone"
        if file_sha1(out_png(proj, aid)) != sha:
            return f"{aid}, which it was made from, was redrawn"
        if b is not None and aid in assets and bake_line(specs, assets, aid) != b:
            return f"{aid}, which it was made from, has another bake: line now"
        like = crop_from(b)
        if like and len(pixels) > 1 and not (os.path.exists(out_png(proj, like)) and file_sha1(out_png(proj, like)) == pixels[1]):
            return f"{like}, which {aid} is cropped like, was redrawn or rejected"
        if ms is not None and aid in assets and assets[aid].get("ms", 125) != ms:
            return f"{aid}, which it was made from, has another ms now"
        if any(pixels[:1]) and aid in assets and not (os.path.exists(baked_png(proj, aid)) and file_sha1(baked_png(proj, aid)) == pixels[0]):
            return f"{aid}, which it was made from, has another baked picture now"
    return ""


def motion(proj, src, name, bob=0.0, frames=4, swap="", ms=None):
    """Frames made in code, no Codex, from a still (an asset id) or a sequence (its name), its baked pictures where
    there are any: bob squashes the drawing by that share of its height and back over `frames` frames, feet fixed;
    swap recolours exactly, "ff2d95:00e5ff,ffffff:202020" (for baked, palette pictures). Written as baked/<name>.*
    ms for every frame; without it a recoloured sequence keeps each frame's own, and the rest get 125. Refuses a frame
    that is rejected or whose bake is outdated, and notes in the sheet what it was made from (motion_old).
    An anchor (a sequence's, a render's floor point, a still's own) carries over: a recolour keeps it, bob squashes about it."""
    import math
    from PIL import Image, ImageChops
    _, specs, assets, _ = load(proj)
    if src not in assets and src not in seqs(assets):  # a path would get round the checks below
        sys.exit(f"motion: {src!r} is neither an id nor a sequence in assets.json")
    if bad_name(name):
        sys.exit(f"motion: the name {name!r} {bad_name(name)}")
    over = [i for i in under_sheet(proj, assets, name) if bake_line(specs, assets, i) is not None]
    if over:
        sys.exit("motion: it would write over " + ", ".join(f"baked/{i}.png" for i in over) + "; give another name")
    ids = seqs(assets).get(src, [src])
    gone = [i for i in ids if not os.path.exists(out_png(proj, i))]
    if gone:
        sys.exit(f"motion: no drawing of {', '.join(gone)} (rejected, or not drawn yet)")
    sheets = under_sheet(proj, assets, *seqs(assets))  # another sequence's file, not this one's bake
    baked = any(os.path.exists(baked_png(proj, i)) and i not in sheets for i in ids)  # nothing baked: from the drawings themselves
    old = {i: why for i, why in bake_old(proj, specs, assets).items() if i in ids} if baked else {}
    if any(old.values()):
        sys.exit("motion: run bake first; " + "; ".join(f"{i}: {why}" for i, why in old.items() if why))
    ims = [Image.open(baked_png(proj, i) if baked else out_png(proj, i)).convert("RGBA") for i in ids]
    each = [assets[i].get("ms", 125) for i in ids]
    side, anchor = os.path.join(proj, "baked", src + ".sheet.json"), None
    if src in seqs(assets) and os.path.exists(side):
        meta = json.load(open(side))
        anchor = meta["anchor"] if [meta["frames"][0]["w"], meta["frames"][0]["h"]] == list(ims[0].size) else None
    elif baked and "anchor" in (bake_line(specs, assets, ids[0]) or {}):
        anchor = anchor_of(proj, specs, assets, ids[0])
    if bob:
        im, W, H, each = ims[0], ims[0].width, ims[0].height, [125] * frames
        hard = not any(im.getchannel("A").histogram()[1:255])  # pixel art: keep the pixels square
        pad = math.ceil(W * bob / 4) + 1
        x0, _, x1, foot = ink(im).getbbox() or (0, 0, W, H)
        low = lambda p, other: (ink(p).point(lambda v: 255 if v > 128 else 0).getbbox() or (0, 0, 0, other))[3]  # the lowest row drawn
        feet = low(im, foot)
        ax, ay = anchor or ((x0 + x1) / 2, feet)
        ims = []
        for f in range(frames):
            t = (1 - math.cos(2 * math.pi * f / frames)) / 2
            sx, sy = 1 + bob * t / 2, 1 - bob * t
            s = im.resize((max(1, round(W * sx)), max(1, round(H * sy))), Image.NEAREST if hard else Image.LANCZOS)
            c = Image.new("RGBA", (W + 2 * pad, H))
            # the anchor (or bottom centre) stays put: the feet where they are, not half a pixel off by two roundings
            c.paste(s, (round(pad + ax * (1 - sx)), round(ay + (feet - ay) * s.height / H) - low(s, round(feet * s.height / H))))
            ims.append(c)
        anchor = anchor and [anchor[0] + pad, anchor[1]]
    if swap:
        pairs = [p.split(":") for p in swap.lower().replace("#", "").split(",")]
        rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
        for n, im in enumerate(ims):
            far = lambda d: ImageChops.lighter(ImageChops.lighter(*d.split()[:2]), d.split()[2])  # largest channel difference
            masks = [far(ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, rgb(a))))
                     .point(lambda v: 255 if v == 0 else 0) for a, _ in pairs]  # all masks first, so a<->b swaps work
            masks = [ImageChops.multiply(m, im.getchannel("A").point(lambda v: 255 if v else 0)) for m in masks]
            out = im.copy()
            for m, (_, b) in zip(masks, pairs):
                out.paste(rgb(b) + (255,), mask=m)
            out.putalpha(im.getchannel("A"))
            ims[n] = out
    seq = src if src in seqs(assets) else assets[src].get("seq") if baked else None
    kept = lambda i: assets[i].get("ms", 125) if i in ids and not ms and not bob else None
    like = crop_from(bake_line(specs, assets, ids[0])) if baked else None
    write_seq(proj, name, ims, [ms] * len(ims) if ms else each, [f"{name}.{i}" for i in range(len(ims))], anchor, "motion", made_from_seq=seq,
              made_from={i: [file_sha1(out_png(proj, i)), bake_line(specs, assets, i) if baked else None, kept(i),
                             file_sha1(baked_png(proj, i)) if baked and i in ids else None, *([file_sha1(out_png(proj, like))] if like else [])]  # all of a sequence:
                         for i in (seqs(assets)[seq] if seq else ids)})  # a baked frame holds pixels of frame 0
    print(f"baked/{name}.sheet.png\t{len(ims)} frames")


# ---------- export: atlases for engines ----------

def reduced(im, n):
    """An RGBA picture as a palette picture of at most n colours, each with its alpha: what one sees is exactly the same when
    it has no more. Clear pixels are left out of the count and get one entry of their own: the octree would average them
    with what is nearly clear."""
    from PIL import Image
    alpha = im.getchannel("A").tobytes()
    seen = array.array("I", itertools.compress(memoryview(im.tobytes()).cast("I"), alpha))
    row, room = Image.frombytes("RGBA", (len(seen), 1), seen.tobytes()), n - (len(seen) < len(alpha))
    few = row.getcolors(room) if seen else []
    if few is None:
        row = row.quantize(room, Image.Quantize.FASTOCTREE)  # Pillow's only one that keeps alpha
        palette, index = bytes(row.getpalette("RGBA")), row.tobytes()
    else:
        palette = b"".join(bytes(c) for _, c in few)
        at = {v: i for i, v in enumerate(memoryview(palette).cast("I"))}
        index = bytes(map(at.__getitem__, seen))
    clear, index = len(palette) // 4, iter(index)
    out = Image.frombytes("P", im.size, bytes(next(index) if a else clear for a in alpha))
    out.putpalette(palette + bytes(4) * (room < n), "RGBA")
    return out


def extruded(im, e):
    """The picture with its edge pixels repeated e times around it, so a filtering engine never samples a neighbour."""
    from PIL import Image
    if not e:
        return im
    w, h = im.size
    wide = Image.new("RGBA", (w + 2 * e, h))  # first the side columns stretched out, then the top and bottom rows
    wide.paste(im.crop((0, 0, 1, h)).resize((e, h), Image.NEAREST), (0, 0))
    wide.paste(im.crop((w - 1, 0, w, h)).resize((e, h), Image.NEAREST), (w + e, 0))
    wide.paste(im, (e, 0))
    out = Image.new("RGBA", (w + 2 * e, h + 2 * e))
    out.paste(wide.crop((0, 0, w + 2 * e, 1)).resize((w + 2 * e, e), Image.NEAREST), (0, 0))
    out.paste(wide.crop((0, h - 1, w + 2 * e, h)).resize((w + 2 * e, e), Image.NEAREST), (0, h + e))
    out.paste(wide, (0, e))
    return out


def export(proj, out=None, maxside=2048, pad=2, extrude=1, godot=False, colors=None):
    """baked/ -> atlas pages + TexturePacker JSON (hash), which PixiJS and Phaser load: each frame's rectangle, a pivot
    (also as "anchor", the key Pixi reads) for sequence frames and what has an "anchor", and duration in ms for sequence
    frames; sequences under "animations"; several pages linked by meta.related_multi_packs, which only PixiJS follows, so
    atlas.json then lists them all for Phaser's load.multiatlas. Packing is shelves, tallest first; a sequence stays on one page.
    Every picture is extruded (its edge repeated) and padded. godot: also a Godot 4 SpriteFrames .tres per page. colors: each
    page as a palette picture of so many colours (each with its alpha), a tenth of the bytes for flat line art."""
    from PIL import Image
    _, specs, assets, _ = load(proj)
    for own in ("out", "out/raw", "baked", "anchors", "refs", "models", "_rejected"):
        if out and os.path.isdir(out) and os.path.isdir(os.path.join(proj, own)) and os.path.samefile(out, os.path.join(proj, own)):
            sys.exit(f"export: --out is the project's own {own}/, where the atlas could replace a picture; give another folder")
    baked, given, out = os.path.join(proj, "baked"), out, out or os.path.join(proj, "export")
    old_bake = bake_old(proj, specs, assets)
    groups = []  # ([(frame name, picture, extra json)], sequence name or None)
    pivot = lambda at, w, h: {"x": round(at[0] / w, 4), "y": round(at[1] / h, 4)}
    for aid, a in assets.items():
        src, dst = out_png(proj, aid), os.path.join(baked, aid + ".png")
        if not os.path.exists(src):
            print(f"{aid}\tnot drawn")
        elif old_bake[aid] == "not baked":
            print(f"{aid}\tNOT BAKED" + ("" if specs.get("kind: " + a["kind"], {}).get("bake") or a.get("bake") else
                                         f" (kind {a['kind']} has no bake: line)") + ", left out")
        else:
            if old_bake[aid] not in ("", OLD_SEQ):  # the sheet has a line of its own below
                print(f"{aid}\tSTALE BAKE: {old_bake[aid]}, run bake")
            if not a.get("seq"):
                im, at = Image.open(dst).convert("RGBA"), anchor_of(proj, specs, assets, aid)
                groups.append(([(aid, im, {"pivot": pivot(at, *im.size)} if at else {})], None))
    for name, ids in seqs(assets).items():
        if not os.path.exists(os.path.join(baked, name + ".sheet.json")) and all(os.path.exists(baked_png(proj, i)) for i in ids):
            print(f"{name}\tNOT BAKED: it has no sheet (a bake cut off?), left out; run bake")
    for f in with_ending(baked, ".sheet.json"):  # sequences: the manifest's and motion's
        meta, name = json.load(open(os.path.join(baked, f))), f[:-len(".sheet.json")]
        ids = seqs(assets).get(name)
        if not ids and made_by(meta, name) != "motion":
            print(f"{name}\tNOT IN THE MANIFEST: its frames were removed (or turn no longer renders it), left out; "
                  f"delete baked/{name}.sheet.*")
            continue
        if ids and (not sheet_matches(proj, name, assets, ids) or not all(os.path.exists(out_png(proj, i)) for i in ids)):
            print(f"{name}\tNOT BAKED: its sheet does not match the drawn frames (one rejected, added, moved or retimed?), "
                  "left out; run bake")
            continue
        why = "" if ids else motion_old(proj, specs, assets, meta)
        if why:
            print(f"{name}\tOUTDATED: {why}; left out. Run motion again, or delete baked/{name}.sheet.*")
            continue
        sheet = Image.open(os.path.join(baked, meta["image"])).convert("RGBA")
        groups.append(([(fr["id"], sheet.crop((fr["x"], fr["y"], fr["x"] + fr["w"], fr["y"] + fr["h"])),
                         {"pivot": pivot(meta["anchor"], fr["w"], fr["h"]), "duration": fr["ms"]}) for fr in meta["frames"]], name))

    names = [n for frames, _ in groups for n, _, _ in frames]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:  # e.g. an asset "x.0" and frame 0 of motion's "x"
        sys.exit("export: two pictures would share the name " + ", ".join(twice) + "; rename one")

    def fit(shelves, im):  # shelves: [y, height, x used]; returns where im goes, or None
        w, h = im.width + 2 * extrude + pad, im.height + 2 * extrude + pad
        for s in shelves:
            if h <= s[1] and s[2] + w - pad <= maxside:
                s[2] += w
                return s[2] - w, s[0]
        y = sum(s[1] for s in shelves)
        if y + h - pad <= maxside and w - pad <= maxside:
            shelves.append([y, h, w])
            return 0, y

    pages = []  # [shelves, [(name, picture, extra, x, y)], {sequence: [frame names]}]
    for frames, name in sorted(groups, key=lambda g: -max(im.height for _, im, _ in g[0])):
        fresh = [[], [], {}]
        for page in pages + [fresh]:
            shelves = [s[:] for s in page[0]]
            spots = [fit(shelves, im) for _, im, _ in frames]
            if None not in spots:
                break
        else:
            sys.exit(f"export: {name or frames[0][0]} does not fit in {maxside}x{maxside}; raise --max")
        if page is fresh:
            pages.append(page)
        page[0][:] = shelves
        page[1] += [(n, im, x, xy[0], xy[1]) for (n, im, x), xy in zip(frames, spots)]
        if name:
            page[2][name] = [n for n, _, _ in frames]
    if not pages:
        sys.exit("export: nothing baked yet; " + ("run bake first" if any("bake" in b for b in [*specs.values(), *assets.values()]) or seqs(assets) else
                                                  "no kind has a bake: line, so bake has nothing to do: add one to style.md, then run bake"))
    stems = ["atlas"] if len(pages) == 1 else [f"atlas-{i}" for i in range(len(pages))]
    os.makedirs(out, exist_ok=True)
    old = [f for f in os.listdir(out) if re.fullmatch(r"atlas(-\d+)?\.(png|json|tres)", f)]
    ours = {f for f in old if not given or by_export(out, f)}  # export/ is ours, any other folder may not be
    want = [stem + ext for stem, page in zip(stems, pages) for ext in (".png", ".json", ".tres")[:3 if godot and page[2] else 2]]
    want += ["atlas.json"] if len(pages) > 1 else []
    theirs = [f for f in want if f not in ours and os.path.lexists(os.path.join(out, f))]  # Atlas.png is atlas.png on macOS
    if theirs:
        sys.exit(f"export: {', '.join(sorted(theirs))} in {out} is not from an earlier export, and would be replaced; give another --out or move it")
    for f in ours:  # an earlier export may have had more pages
        os.remove(os.path.join(out, f))
    textures = []
    for stem, (_, items, anims) in zip(stems, pages):
        W = max(x + im.width + 2 * extrude for _, im, _, x, _ in items)
        H = max(y + im.height + 2 * extrude for _, im, _, _, y in items)
        atlas, frames = Image.new("RGBA", (W, H)), {}
        for n, im, extra, x, y in items:
            atlas.paste(extruded(im, extrude), (x, y))
            anchor = {"anchor": extra["pivot"]} if "pivot" in extra else {}
            frames[n] = {"frame": {"x": x + extrude, "y": y + extrude, "w": im.width, "h": im.height}, "rotated": False,
                         "trimmed": False, "spriteSourceSize": {"x": 0, "y": 0, "w": im.width, "h": im.height},
                         "sourceSize": {"w": im.width, "h": im.height}, **extra, **anchor}
        meta = {"app": "praxinoscope", "version": "1.0", "image": stem + ".png", "format": "RGBA8888",
                "size": {"w": W, "h": H}, "scale": "1"}
        if len(pages) > 1:
            meta["related_multi_packs"] = [s + ".json" for s in stems if s != stem]
        json.dump({"frames": frames, "animations": anims, "meta": meta}, open(os.path.join(out, stem + ".json"), "w"), indent=1)
        if colors:
            atlas = reduced(atlas, colors)
        atlas.save(os.path.join(out, stem + ".png"), **({"optimize": True} if colors else {}))  # after the .json, which says whose it is
        if godot and anims:
            godot_frames(os.path.join(out, stem + ".tres"), stem + ".png", anims, frames)
        textures.append({"image": stem + ".png", "format": "RGBA8888", "size": {"w": W, "h": H}, "scale": 1,
                         "frames": [{"filename": n, **f} for n, f in frames.items()]})
        print(f"{os.path.join(out, stem)}.png\t{W}x{H}\t{len(frames)} frames\t{len(anims)} sequences")
    if len(pages) > 1:  # Phaser does not follow related_multi_packs. It keeps what else a texture says, the last one's of a key: one says it
        textures[0]["animations"] = {name: ids for _, _, anims in pages for name, ids in anims.items()}
        with open(os.path.join(out, "atlas.json"), "w") as f:
            json.dump({"textures": textures, "meta": {"app": "praxinoscope", "version": "1.0"}}, f, indent=1)
        print(f"{os.path.join(out, 'atlas')}.json\tall {len(pages)} pages, for Phaser's load.multiatlas")
    if colors:
        print(f"at most {colors} colours a page: look at it before the game uses it; a soft glow or a painted sky comes out in rings")


def with_ending(folder, end):
    """The files of a folder with this ending. Not glob: it skips .walk.sheet.json, and reads the brackets of art[1].
    macOS keeps a file's attributes in a ._walk.sheet.json of its own on some disks: those are left out, by their first bytes."""
    def attributes(f):
        with open(os.path.join(folder, f), "rb") as part:
            return part.read(4) == b"\0\5\x16\7"
    return sorted(f for f in os.listdir(folder) if f.endswith(end) and not (f.startswith("._") and attributes(f))) if os.path.isdir(folder) else []


def by_export(folder, name):
    """Whether an atlas file is one that export wrote: its .json says so, and a .tres is still as godot_frames writes it."""
    stem, ext = os.path.splitext(os.path.join(folder, name))
    try:
        if ext == ".tres":  # one saved from the Godot editor has a uid and a res:// path: someone worked on it
            with open(stem + ext) as f:
                head = f.read(400)
            if not head.startswith('[gd_resource type="SpriteFrames" ') or TRES_PAGE.format(os.path.basename(stem) + ".png") not in head:
                return False
        with open(stem + ".json") as f:
            meta = json.load(f)["meta"]
            return meta["app"] == "praxinoscope" and (ext == ".json" or "image" in meta)  # without: the list of all pages, which has no picture
    except (OSError, ValueError, KeyError, TypeError):
        return False


TRES_PAGE = '\n[ext_resource type="Texture2D" path="{}" id="1"]\n'


def godot_frames(path, image, anims, frames):
    """A Godot 4 SpriteFrames resource: one animation per sequence, each frame an AtlasTexture region of the page.
    The texture path is relative to the .tres, so keep the two side by side in the Godot project."""
    subs, out = [], []
    for name, ids in anims.items():
        ms = lambda fid: frames[fid]["duration"] or 125  # 0: a render of an action with one key frame, as turn wrote it once
        base = ms(ids[0])
        cells = []
        for fid in ids:
            r = frames[fid]["frame"]
            subs.append(f'[sub_resource type="AtlasTexture" id="f{len(subs)}"]\natlas = ExtResource("1")\n'
                        f'region = Rect2({r["x"]}, {r["y"]}, {r["w"]}, {r["h"]})\n')
            cells.append(f'{{\n"duration": {ms(fid) / base!r},\n"texture": SubResource("f{len(subs) - 1}")\n}}')
        out.append(f'{{\n"frames": [{", ".join(cells)}],\n"loop": true,\n"name": &{json.dumps(name)},\n"speed": {1000 / base!r}\n}}')
    with open(path, "w") as f:
        f.write(f'[gd_resource type="SpriteFrames" load_steps={len(subs) + 2} format=3]\n'
                + TRES_PAGE.format(image) + "\n" + "\n".join(subs) +
                f'\n[resource]\nanimations = [{", ".join(out)}]\n')


# ---------- turn: sprites rendered from a 3D model with Blender, not drawn ----------

COMPASS = ["s", "sw", "w", "nw", "n", "ne", "e", "se"]  # the way the model faces on screen; s is towards the viewer


def turn_ids(name, views, action=None, frames=1):
    """(view, frame, id) for every render: name.<dir>, or name.<action>.<dir>.<frame> (its sequence: the id without
    the frame). dir is a compass point for 1, 2, 4 or 8 views, otherwise the camera's angle in degrees."""
    dirs = [COMPASS[v * 8 // views] if 8 % views == 0 else f"{v * 360 // views:03d}" for v in range(views)]
    act = re.sub(r"\W+", "-", action.lower()) if action else None
    return [(v, k, f"{name}.{act}.{d}.{k:02d}" if act else f"{name}.{d}") for v, d in enumerate(dirs) for k in range(frames)]


_sha = {}


def file_sha1(path):
    key = (path, os.path.getmtime(path), os.path.getsize(path))
    if key not in _sha:
        _sha[key] = hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]
    return _sha[key]


def turn_stale(proj, a, rec):
    """Why a rendered picture is stale, or "": the manifest's camera is not the one it was rendered with, or the
    model file is not the same any more. No prompt: Codex never drew it. Accepted as it is (serve), the camera and
    model it was accepted with count as its own."""
    model, ok = os.path.join(proj, a["render"]["model"]), rec.get("accepted", {})
    if a["render"] not in (rec.get("render"), ok.get("render")):
        return "render settings changed"
    if not os.path.exists(model):
        return f"model missing: {a['render']['model']}"
    now = (a["render"], file_sha1(model))
    return "" if now in ((rec.get("render"), rec.get("model_sha1")), (ok.get("render"), ok.get("model_sha1"))) else "model changed"


def turn(proj, model, name, kind, views=8, angle=30.0, ortho=True, size=512, action=None, fps=12, light="soft",
         exposure=0.0):
    """A glTF/glb model -> out/<id>.png + out/<id>.json for every view (and every frame of an action), rendered by
    Blender (scripts/turn.py), and the entries in assets.json. Each entry carries "render": the model and the camera.
    run never sends one to Codex; stale asks only whether the model, the camera or the light changed (turn_stale). An action
    gives one sequence per direction. Running it again with the same name and action replaces those entries."""
    if light not in ("studio", "soft", "flat"):
        sys.exit(f"turn: --light {light!r}: studio, soft or flat")
    if fps <= 0:
        sys.exit("turn: --fps is a number of frames above 0")
    blocks, _, assets, version = load(proj)
    if "kind: " + kind not in blocks:
        sys.exit(f"turn: style.md has no '## kind: {kind}'; add one (its bake: line bakes the renders)")
    # models/x.glb as lift says it: inside the project first, then from the current folder
    places = list(dict.fromkeys(os.path.abspath(p) for p in (os.path.join(proj, model), model)))
    there = [p for p in places if os.path.isfile(p)]
    if not there:
        sys.exit("turn: no model at " + " nor ".join(places))
    src = there[0]
    if len(there) > 1 and not os.path.samefile(*there):
        print(f"turn: using {src} (in the project), not {there[1]}")
    rel = os.path.relpath(src, os.path.abspath(proj)) if src.startswith(os.path.abspath(proj) + os.sep) else src

    def mine(a):
        """An earlier turn of this name and action (any model): its id is exactly the one this name gives it, so
        hero's turn never takes hero.big's. An entry whose render does not fit is not ours."""
        r = a.get("render")
        if not isinstance(r, dict) or r.get("action") != action:
            return False
        try:
            ids = turn_ids(name, int(r.get("views")), action, int(r.get("frame")) + 1)
        except (TypeError, ValueError):
            return False
        return a.get("id") == next((i for v, k, i in ids if v == r.get("view") and k == r.get("frame")), None)

    def clash(ids, assets):
        taken = {i for i, a in assets.items() if not mine(a)}
        hit = ids & taken | {n for _, n, here in twins(proj, [*taken, *sorted(ids - taken)]) if here and n in ids}
        if hit:
            sys.exit("turn: these ids are already in assets.json and not from this turn: " + ", ".join(sorted(hit)))
    first = {i for _, _, i in turn_ids(name, views, action, 1)}  # before Blender: every action has a frame 00
    if any(map(bad_name, first)):
        sys.exit(f"turn: the name {name!r} {next(filter(None, map(bad_name, sorted(first))))}")
    clash(first, assets)
    blender = os.environ.get("BLENDER") or shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
    if not shutil.which(blender):
        sys.exit(f"turn: no Blender at {blender}. Install it, or say where it is: BLENDER=/path/to/blender")
    job = {"model": src, "views": views, "angle": angle, "ortho": ortho, "size": size, "action": action, "fps": fps,
           "light": light, "exposure": exposure}
    with tempfile.TemporaryDirectory() as tmp:
        json.dump(job, open(os.path.join(tmp, "job.json"), "w"))
        t = time.time()
        p = subprocess.run([blender, "-b", "--factory-startup", "-P", os.path.join(os.path.dirname(os.path.abspath(__file__)), "turn.py"),
                            "--", os.path.join(tmp, "job.json"), tmp], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if not os.path.exists(os.path.join(tmp, "result.json")):
            sys.exit("turn: Blender did not finish\n" + "\n".join((p.stdout + p.stderr).strip().splitlines()[-8:]))
        res = json.load(open(os.path.join(tmp, "result.json")))
        renders = turn_ids(name, views, action, res["frames"])
        ids = {aid for _, _, aid in renders}
        _, specs, assets, _ = load(proj)  # again: it may have been edited while Blender ran
        clash(ids, assets)
        gone = [i for i, a in assets.items() if mine(a) and i not in ids]
        used = users(proj, specs, assets, gone)
        if used:
            sys.exit(f"turn: nothing written, other entries use pictures it no longer renders: {'; '.join(used)}. Change those first")
        os.makedirs(os.path.join(proj, "out"), exist_ok=True)
        sha, (drawn, us), secs, new = file_sha1(src), now(), round((time.time() - t) / len(renders), 1), []
        try:
            with contextlib.ExitStack() as staged:  # everything written before the first old file is replaced
                for v, k, aid in renders:
                    render = {"model": rel, "action": action, "view": v, "views": views, "angle": angle, "ortho": ortho,
                              "size": size, "fps": fps, "frame": k, "light": light, "exposure": exposure}
                    say = f"rendered by Blender from {rel}, view {v}/{views}, camera {angle} degrees down" + \
                          (f", {action} frame {k}" if action else "")
                    a = {"id": aid, "kind": kind, "subject": say, "render": render}
                    if "bake" in assets.get(aid, {}):  # the person's, not the render's
                        a["bake"] = assets[aid]["bake"]
                    if action:
                        a.update(seq=aid.rsplit(".", 1)[0], ms=res["ms"])
                    new.append(a)
                    with open(staged.enter_context(placing(os.path.join(proj, "out", aid + ".json"))), "w") as f:
                        json.dump({"id": aid, "kind": kind, "style": version, "refs": [], "render": render, "model_sha1": sha,
                                   "prompt": say, "drawn": drawn, "drawn_us": us, "seconds": secs, "ground": res["ground"]}, f, ensure_ascii=False, indent=1)
                    shutil.copy(os.path.join(tmp, f"v{v}_f{k}.png"), staged.enter_context(placing(out_png(proj, aid))))
                # what it no longer renders: or an entry of that name would look drawn
                gone = move_out(proj, "turn: nothing written", assets, gone, [a for a in assets.values() if not mine(a)] + new)
        except OSError as e:  # what was not replaced differs from the manifest: status says stale, or not drawn
            sys.exit(f"turn: the renders could not all be filed ({e}); the same command again does it")
    if gone:
        print(f"no longer rendered, moved to _rejected/<id>.dropped.png: {', '.join(gone)}")
    print(f"{len(renders)} renders ({views} views" + (f" x {res['frames']} frames of {action}, {res['ms']} ms each" if action else "")
          + f") in out/, {res['engine']}; the model's actions: {', '.join(res['actions']) or 'none'}")


# ---------- lift: a picture -> a 3D model (fal.ai), the other way from turn ----------

FAL_PRICE = {"fal-ai/trellis-2": {512: 0.25, 1024: 0.30, 1536: 0.35}}  # USD a call, fal's model page, 2026-12-01
FAL_POLL = 5
FAL_BILLING = "https://fal.ai/dashboard/billing"
FAL_BROKE = r"(?i)\blocked\b|\bbalance\b"
FAL_ACCOUNT = f"Check the account at {FAL_BILLING}, or ask fal support (a new account can stay locked for a while after a top-up)."


def fetch_later(proj, aid, model, rid, params):
    """The command that fetches a request; quoted, since a project from someone else may say what the model is called."""
    own = [w for opt, key, usual in (("--resolution", "resolution", 1024), ("--faces", "decimation_target", 50000), ("--seed", "seed", 1))
           if params.get(key, usual) != usual for w in (opt, str(params[key]))]  # should the record of it be lost
    return "  uv run --with pillow prax.py " + shlex.join(["lift", proj, aid, "--model", model, *own, "--resume", rid])


def lift_waits(proj, aid, pending, force):
    """Stop when a request for this id was paid for and not fetched yet, unless force gives it up."""
    if not os.path.exists(pending):
        return
    try:
        asked = json.load(open(pending))
        later = fetch_later(proj, aid, asked["endpoint"], asked["request_id"], asked["params"])
    except (ValueError, KeyError, TypeError, AttributeError):
        later = f"  {pending} cannot be read: its request id is in what lift printed then, for lift ... --resume REQUEST_ID"
    if not force:
        sys.exit(f"lift: {aid} was submitted before and not fetched yet. Fetch it, without paying again:\n{later}\n"
                 "or, to give it up and pay for a new one: --force 1")
    print(f"lift: giving up an earlier request, which can still be fetched:\n{later}")


def whole_glb(path):
    """Whether a file is all of a binary glTF 2, by its header: not an error page, not a download cut short."""
    with open(path, "rb") as f:
        head = f.read(12)
    return len(head) == 12 and head[:4] == b"glTF" and int.from_bytes(head[4:8], "little") == 2 \
        and 12 < int.from_bytes(head[8:], "little") <= os.path.getsize(path)


def fal_says(text):
    """What an error of fal's says. Decoded, because hide() misses an escaped key."""
    try:
        d = json.loads(text)
    except ValueError:
        return text
    return d.get("detail") or d if isinstance(d, dict) else d


def fal_fail(what, code, text, later=""):
    detail = fal_says(text)
    msg = f"lift: {what} failed (HTTP {code}): {hide(os.environ.get('FAL_KEY', '').strip(), detail)[:400]}"
    if code in (401, 402, 403) or re.search(FAL_BROKE, str(detail)):
        msg += f"\nNot retried. {FAL_ACCOUNT}"
    if later:
        msg += "\nNothing more is charged by fetching it later:\n" + later
    sys.exit(msg)


def lift(proj, aid, model="fal-ai/trellis-2", resolution=1024, faces=50000, seed=1, resume=None, timeout=600, force=False):
    """out/<id>.png -> models/<id>.glb via a fal.ai queue endpoint, and models/<id>.json: endpoint, parameters,
    request id, the picture's sha1, time and estimated price. One submit per call and never a retry, so a failure
    never charges twice; a timeout prints the request id for --resume, which only fetches. What was submitted (endpoint,
    parameters, the picture's sha1) waits in models/pending/<id>.json, so a resume files the model as what was asked
    for, even if the picture was redrawn or rejected since; while it waits, only force submits the id again. FAL_KEY is read from the environment and never written anywhere."""
    import base64, io
    from PIL import Image
    key = os.environ.get("FAL_KEY") or sys.exit("lift: FAL_KEY is not set. Make a key at https://fal.ai/dashboard/keys and "
                                                "export it in your shell profile (e.g. ~/.zshrc); it is never written to the project.")
    src, glb, side = out_png(proj, aid), os.path.join(proj, "models", aid + ".glb"), os.path.join(proj, "models", aid + ".json")
    pending = os.path.join(proj, "models", "pending", aid + ".json")  # its own folder: "chest.pending" is an id too
    asked = {}
    if not resume:
        lift_waits(proj, aid, pending, force)
    elif os.path.exists(pending):
        try:
            asked = json.load(open(pending))
        except ValueError:  # cut off while it was written: as good as none
            pass
    known = resume and asked.get("request_id") == resume  # submitted from here: the record says all, the picture may be gone
    if not known and not os.path.exists(src):
        sys.exit(f"lift: no out/{aid}.png; draw it first")
    sha = None if known else file_sha1(src)

    def lifted():
        if not force and os.path.exists(glb) and os.path.exists(side) and json.load(open(side)).get("source_sha1") == sha:
            sys.exit(f"lift: models/{aid}.glb is already from this picture; --force 1 pays for it again")
    if not resume:
        lifted()
    params = {"resolution": resolution, "decimation_target": faces, "texture_size": 2048, "seed": seed}
    base, t = "https://queue.fal.run/" + "/".join(model.split("/")[:2]), time.time()
    if resume:
        rid = resume
        if known:
            model, params, sha = asked["endpoint"], asked["params"], asked["source_sha1"]
            base = "https://queue.fal.run/" + "/".join(model.split("/")[:2])
        else:
            print(f"lift: no record of submitting {rid}; filing it with out/{aid}.png as it is now and these parameters")
        status_url, response_url = f"{base}/requests/{rid}/status", f"{base}/requests/{rid}"
    else:
        src = os.path.realpath(src)
        if outside(proj, src):  # a project from someone else must not get a picture from elsewhere on this disk uploaded
            sys.exit(f"lift: out/{aid}.png is really {src}, outside the project, and lift would upload it. If it belongs "
                     "to this game, put a copy in its place")
        im = Image.open(src)
        im.thumbnail((1024, 1024))
        buf = io.BytesIO()
        im.save(buf, "PNG")
        body = {"image_url": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), **params}
        try:
            os.makedirs(os.path.dirname(pending), exist_ok=True)  # models/ too, before anything is paid
        except OSError as e:
            sys.exit(f"lift: cannot make {os.path.dirname(pending)}/ for the model ({e}); nothing was submitted")
        with locked(os.path.dirname(pending), "lift"):  # only until it is noted: a second lift waits, then sees it
            if not force:  # another lift may have submitted, or even finished, since
                lift_waits(proj, aid, pending, force)
                lifted()
            code, text = http("https://queue.fal.run/" + model, "Key " + key, body)  # the one call that costs money
            if code != 200:
                fal_fail("submit", code, text)
            sub = json.loads(text)
            rid, status_url, response_url = sub["request_id"], sub["status_url"], sub["response_url"]
            with contextlib.suppress(OSError):  # whoever read this is gone, or its log is full: it is paid for, so note it
                print(f"lift: submitted {aid} to {model}, request {rid}", flush=True)  # first: the disk may fail next
            try:
                write_json(pending, {"request_id": rid, "endpoint": model, "params": params, "source_sha1": sha})
            except OSError as e:
                with contextlib.suppress(OSError):
                    print(f"lift: the request could not be noted in {pending} ({e}); keep its id", flush=True)
    later = fetch_later(proj, aid, model, rid, params)
    while True:
        code, text = http(status_url, "Key " + key)
        if code not in (200, 202):
            fal_fail("status", code, text, later)
        state = json.loads(text).get("status")
        if state == "COMPLETED":
            break
        if time.time() - t > timeout:
            sys.exit(f"lift: still {state} after {timeout} s; fetch it later without paying again:\n{later}")
        time.sleep(FAL_POLL)
    code, text = http(response_url, "Key " + key)
    if code != 200 or "model_glb" not in text:
        fal_fail("result", code, text, later)
    os.makedirs(os.path.join(proj, "models"), exist_ok=True)
    part = f"{glb}.{os.urandom(4).hex()}.part"  # its own: another --resume may be fetching too while this one waits for the lock
    try:
        code, err = http(json.loads(text)["model_glb"]["url"], out=part)  # a public file: no key
        if code != 200:
            fal_fail("download", code, err, later)
        if not whole_glb(part):
            fal_fail("download", code, "what came is not a whole GLB file", later)
        with locked(os.path.dirname(pending), "lift"):  # or a submit in between would lose its note
            os.replace(part, glb)
            price = FAL_PRICE.get(model, {}).get(params["resolution"])
            write_json(side, {"id": aid, "endpoint": model, "params": params, "request_id": rid, "source": f"out/{aid}.png",
                              "source_sha1": sha, "lifted": time.strftime("%Y-%m-%d %H:%M:%S"), "seconds": round(time.time() - t),
                              "price_usd": price})
            try:
                with open(pending, "rb") as f:
                    mine = f'"{rid}"'.encode() in f.read()  # not a newer one, submitted with --force meanwhile; it may be cut off
                if mine:
                    os.remove(pending)
            except OSError:
                pass
    finally:
        discard(part)
    print(f"models/{aid}.glb\t{os.path.getsize(glb) // 1024} KB\t{round(time.time() - t)} s\t~${price}\t"
          f"next: turn PROJECT models/{aid}.glb NAME --kind K")


def lift_stale(proj):
    """models/<id>.glb -> "ok" or why it is stale: its picture was redrawn (or is gone) since it was lifted. Renders
    made from it go stale on their own once it is lifted again (turn_stale follows the model's sha1)."""
    res = {}
    for side in with_ending(os.path.join(proj, "models"), ".json"):
        rec, rel = json.load(open(os.path.join(proj, "models", side))), f"models/{side[:-5]}.glb"
        if "source_sha1" in rec:
            src = os.path.join(proj, rec["source"])
            res[rel] = ("missing (its .json is still there; lift again)" if not os.path.exists(os.path.join(proj, rel)) else
                        f"stale ({rec['source']} missing)" if not os.path.exists(src) else
                        f"stale ({rec['source']} redrawn; lift again)" if file_sha1(src) != rec["source_sha1"] else "ok")
    return res


# ---------- serve: the asset library, and where a person says yes / no ----------

def dated(lines, last):
    """review.tsv's lines, split, each with a full date. Lines of 0.2.0 and earlier have no year ("12-20 18:00:00"): the file
    is in order, so each gets the latest year that does not put it after the line below it, or the last one after `last`,
    when the file was written. A day of slack: clocks and time zones differ.
    shortcut: a gap of over a year between two old lines is not seen; a line since then has its year."""
    from datetime import datetime, timedelta
    form, at = "%Y-%m-%d %H:%M:%S", last
    rows = [l.split("\t") for l in lines]
    for r in reversed(rows):
        for when in [r[0]] + [f"{y}-{r[0]}" for y in range(at.year + 1, at.year - 9, -1)]:  # 8 years back finds any 29 February
            try:
                t = datetime.strptime(when, form)
            except ValueError:
                continue
            if when == r[0] or t <= at + timedelta(days=1):
                r[0], at = when, min(at, t)
                break
    return rows


def library(proj):
    """Everything the page shows, per asset."""
    blocks, specs, assets, version = load(proj)
    blocked = {l.split("\t")[1] for l in open_log(proj) if "\tBLOCKED\t" in l}
    old = stale(proj, blocks, assets)
    rej = sorted(os.listdir(os.path.join(proj, "_rejected"))) if os.path.isdir(os.path.join(proj, "_rejected")) else []
    path, review = os.path.join(proj, "review.tsv"), []
    if os.path.exists(path):
        review = dated(open(path).read().splitlines(), datetime.datetime.fromtimestamp(os.path.getmtime(path)))
    items, old_bake = [], bake_old(proj, specs, assets)
    for aid, a in assets.items():
        side = os.path.join(proj, "out", aid + ".json")
        rec = json.load(open(side)) if os.path.exists(side) else {}
        drawn = os.path.exists(out_png(proj, aid))
        items.append({
            "id": aid, "kind": a["kind"], "subject": a.get("subject", ""), "name": a.get("name"), "look": a.get("look"),
            "refs": a.get("refs", []), "png": f"out/{aid}.png" if drawn else None,
            "baked": None if old_bake[aid] else f"baked/{aid}.png",
            "unbaked": old_bake[aid] if os.path.exists(baked_png(proj, aid)) else "",
            "state": "blocked" if aid in blocked and not drawn else "stale" if aid in old else "ok" if drawn else "todo",
            "why": old.get(aid, ""), "prompt": rec.get("keyed", {}).get("sent") or rec.get("prompt", prompt(blocks, a, specs.get("style", {}).get("backend", "codex"))), "drawn": rec.get("drawn"),
            "seconds": rec.get("seconds"), "rejected": [f"_rejected/{f}" for f in rej if f.startswith(aid + ".")
                                                        and f.endswith(".png") and f[len(aid) + 1:].count(".") == 1],
            "review": [r for r in review if len(r) > 2 and r[1] == aid]})
    err, warn = lint(proj, blocks, assets, specs)
    made = {f[:-11] for f in with_ending(os.path.join(proj, "baked"), ".sheet.json")}
    groups, sq = seqs(assets), []

    def why(name):
        """Why its gif is not the game's animation: not shown as one."""
        if name in groups:
            return next((old_bake[i] for i in groups[name] if old_bake[i]), "")
        try:
            meta = json.load(open(os.path.join(proj, "baked", name + ".sheet.json")))
        except ValueError:
            return "its .sheet.json is cut off; run motion again"
        return motion_old(proj, specs, assets, meta) if made_by(meta, name) == "motion" else "no longer in the manifest"
    for n in list(groups) + sorted(made - set(groups)):  # sequences from the manifest, then those made by motion
        no = "not baked" if n not in made else why(n)
        sq.append({"name": n, "frames": groups.get(n, []), "why": no,
                   **({} if no else {"gif": f"baked/{n}.gif", "onion": f"baked/{n}.onion.png", "sheet": f"baked/{n}.sheet.png"})})
    return {"project": os.path.basename(os.path.abspath(proj)), "style": version, "items": items, "seqs": sq, "lint": err + warn}


def verdict(proj, aid, what, reason=""):
    """keep: noted. reject: the picture goes to _rejected/<id>.<reason>.png and will be drawn again by run (a render:
    by turn again). accept: a stale picture is fine as it is. Every verdict is a line in review.tsv for the agent to act on."""
    blocks, _, assets, _ = load(proj)
    assert aid in assets and what in ("keep", "reject", "accept"), (aid, what)
    own_file(proj, "review.tsv")
    reason = reason.replace("\t", " ").replace("\n", " ").strip()
    with locked(os.path.join(proj, "out"), "serve"):  # key may be filing this very picture
        judge(proj, blocks, assets, aid, what, reason)
    with open(os.path.join(proj, "review.tsv"), "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{aid}\t{what}\t{reason}\n")


def judge(proj, blocks, assets, aid, what, reason):
    """What a verdict does to the picture's files."""
    if what == "reject":
        put_aside(proj, aid, re.sub(r"[^\w-]+", "-", reason)[:40].strip("-") or "no")
    elif what == "accept":
        side = os.path.join(proj, "out", aid + ".json")
        rec = json.load(open(side))
        a, at = assets[aid], ".".join(now())
        rec["accepted"] = {"render": a["render"], "model_sha1": file_sha1(os.path.join(proj, a["render"]["model"])), "at": at} \
            if a.get("render") else {"prompt": prompt(blocks, a), "refs": [r["from"] for r in a.get("refs", [])], "at": at}
        memo = {}
        rec["accepted"]["from"] = {r["from"]: dep_state(proj, blocks, assets, r["from"], memo) for r in a.get("refs", [])
                                   if r.get("keep") and r["from"] in assets}
        write_json(side, rec, ensure_ascii=False)


def ours(method, headers):
    """Whether a request to serve comes from its own page. Host must be a loopback address (any port: ssh -L, --port 0):
    another site's name pointed at 127.0.0.1 (DNS rebinding) is refused. A POST also needs Origin to be that same
    address and Content-Type application/json, which a browser sends across sites only after a CORS preflight that
    serve never answers: no other page can file a verdict."""
    host = headers.get("Host", "")
    if not re.fullmatch(r"(127\.0\.0\.1|localhost|\[::1\])(:\d+)?", host):
        return False
    return method != "POST" or (headers.get("Origin") == "http://" + host and
                                headers.get("Content-Type", "").split(";")[0].strip() == "application/json")


def serve(proj, port=8765, minutes=0):
    import http.server, mimetypes
    root = os.path.realpath(proj)
    page = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "page.html"), "rb").read()

    class H(http.server.BaseHTTPRequestHandler):
        def send(self, code, body, ctype="application/json; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("X-Content-Type-Options", "nosniff")
            if ctype == "application/octet-stream":
                self.send_header("Content-Disposition", "attachment")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def refuse(self):
            url = f"http://127.0.0.1:{self.server.server_address[1]}/"
            self.send(403, json.dumps({"error": f"serve answers only its own page: open {url} (or localhost)"}).encode())

        def do_GET(self):
            if not ours(self.command, self.headers):
                return self.refuse()
            path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
            if path == "/":
                return self.send(200, page, "text/html; charset=utf-8")
            if path == "/api/library":
                try:
                    lib = library(proj)
                except SystemExit as e:  # a manifest load cannot use: the page says so where it shows lint's words
                    lib = {"project": os.path.basename(root), "style": "", "items": [], "seqs": [], "lint": [str(e)]}
                return self.send(200, json.dumps(lib, ensure_ascii=False).encode())
            f = os.path.realpath(os.path.join(root, path.lstrip("/")))
            if not f.startswith(root + os.sep) or not os.path.isfile(f):  # only files inside the project
                return self.send(404, b"{}")
            kind = mimetypes.guess_type(f)[0]  # a page or an SVG of a stranger's project would run as ours and file verdicts
            self.send(200, open(f, "rb").read(), kind if kind in ("image/png", "image/jpeg", "image/webp", "image/gif") else "application/octet-stream")

        def do_POST(self):
            if not ours(self.command, self.headers):
                return self.refuse()
            if self.path != "/api/verdict":
                return self.send(404, b"{}")
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                verdict(proj, body.get("id"), body.get("what"), body.get("reason", ""))
            except (SystemExit, AssertionError, OSError, KeyError, ValueError, TypeError, AttributeError) as e:
                return self.send(400, json.dumps({"error": str(e)}).encode())
            self.send(200, b"{}")

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    if minutes:  # a session that waits for its background jobs before its turn ends (coldstart 3) needs serve to end
        t = threading.Timer(minutes * 60, srv.shutdown)
        t.daemon = True  # Ctrl-C before then still ends the process
        t.start()
    port = srv.server_address[1]  # --port 0: the one the system gave
    print(f"http://127.0.0.1:{port}/  ({proj}; " + (f"stops after {minutes:g} min" if minutes else "Ctrl-C to stop") + ")", flush=True)
    srv.serve_forever()


def describe(proj, pictures, ask, effort="medium"):
    """Codex looks at pictures and writes (no drawing): the style guide when reversing a style pack, or any question.
    The answer is printed and saved to describe.txt in the project."""
    own_file(proj, "describe.txt")
    if not shutil.which("codex"):
        sys.exit("describe: no `codex` command. An agent that can see pictures does this itself: look at them and write the answer")
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["codex", "exec", "--skip-git-repo-check", "--sandbox", "read-only", "-c", f'model_reasoning_effort="{effort}"']
        for i, pic in enumerate(pictures):
            shutil.copy(os.path.join(proj, pic), os.path.join(tmp, f"ref{i + 1}.png"))
            cmd.append(f"--image=ref{i + 1}.png")
        names = ", ".join(f"ref{i + 1} = {called(proj, os.path.join(proj, p))}" for i, p in enumerate(pictures))
        text = f"Do not generate any image and do not write any file. Attached: {names}. {ask}"
        # stdin closed: with it open, codex exec waits for more input forever
        p = subprocess.run(cmd + [text], cwd=tmp, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=1200)
    answer = p.stdout.strip()
    if p.returncode or not answer:
        sys.exit(f"describe: Codex failed, nothing was saved: {(p.stderr or p.stdout).strip()[-500:]}")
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
    own_file(proj, "refs/sources.tsv")
    def leaks(part):
        name = urllib.parse.unquote_plus(part.partition("=")[0])
        return name.lower() in LEAKS_WHOLE or any(re.fullmatch(LEAKS, w.lower()) for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", name))
    try:
        u = urllib.parse.urlsplit(url)
        shown = urllib.parse.urlunsplit((u.scheme, u.netloc.rpartition("@")[2], u.path, "&".join(p for p in u.query.split("&") if not leaks(p)), ""))
    except ValueError:
        sys.exit("ref: that is not an address")
    with Scratch() as tmp:
        # an honest client: if a site refuses (403, hotlink protection), take that answer and look elsewhere
        code, why = http(url, out=os.path.join(tmp, "got"), timeout=60, more=("-A", "praxinoscope-ref/1", "--max-filesize", "30000000"))
        if code != 200:
            sys.exit(f"ref: {shown} refused or failed ({f'HTTP {code}' if code else why}); use another source")
        with open(os.path.join(tmp, "got"), "rb") as f:
            data = f.read()
    try:
        Image.open(io.BytesIO(data)).verify()
    except Exception:
        sys.exit(f"ref: {shown} is not a picture (a page? find the image file's own address)")
    im = Image.open(io.BytesIO(data))
    os.makedirs(os.path.join(proj, "refs"), exist_ok=True)
    with placing(os.path.join(proj, "refs", name + ".png")) as part:
        im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB").save(part, "PNG")
    with open(os.path.join(proj, "refs", "sources.tsv"), "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{name}\t{shown}\t{note}\n")
    print(f"refs/{name}.png\t{im.width}x{im.height}")


def cut(proj, src, grid, box=None, name=None, inset=0.0):
    """Cut a grid of pictures (a contact sheet, a screenshot of a card grid) into refs/<name>-r<row>c<col>.png.
    box = x0,y0,x1,y1 of the grid inside the picture; inset trims that share of each cell (gutters, frames)."""
    from PIL import Image
    im = Image.open(os.path.join(proj, src)).convert("RGB")
    cols, rows = map(int, grid.lower().split("x"))
    if cols < 1 or rows < 1:
        sys.exit(f"cut: --grid {grid}: columns x rows, each at least 1")
    x0, y0, x1, y1 = map(int, box.split(",")) if box else (0, 0, im.width, im.height)
    name = name or os.path.splitext(os.path.basename(src))[0]
    os.makedirs(os.path.join(proj, "refs"), exist_ok=True)
    cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    sizes = {}
    for r in range(rows):
        for c in range(cols):
            l, t = x0 + c * cw, y0 + r * ch
            cell = im.crop((round(l + inset * cw), round(t + inset * ch), round(l + (1 - inset) * cw), round(t + (1 - inset) * ch)))
            with placing(os.path.join(proj, "refs", f"{name}-r{r + 1}c{c + 1}.png")) as part:
                cell.save(part, "PNG")
            sizes[f"{cell.width}x{cell.height}"] = 1
    print(f"{rows * cols} pictures in refs/{name}-r*c*.png ({' or '.join(sizes)} each)")


# ---------- explore: one set of subjects in many looks, the matrix, narrowing to a style pack ----------

def looks(blocks):
    """The "## look: NAME" sections of style.md, in file order."""
    return [n[len("look: "):] for n in blocks if n.startswith("look: ")]


def explore(proj, subjects=(), kind=None):
    """Write the exploration into the manifest: an entry <look>.<subject> with "look": <look> for every "## look:" in
    style.md and every subject. The look's paragraph is not copied into the entry: prompt() adds it after the subject,
    so editing one look makes only its row stale. subjects are NAME=text; with none, the subjects already in the
    matrix (a new look gets its row), each in the kind it already has (a wide scene stays wide). An existing entry
    only has its subject text and look brought up to date."""
    blocks, _, assets, _ = load(proj, new=True)
    lks, old = looks(blocks), [a for a in assets.values() if a.get("look")]
    if not lks:
        sys.exit("explore: style.md has no '## look: NAME' sections")
    odd = [s for s in subjects if not all(x.strip() for x in s.partition("="))]
    if odd:
        sys.exit("explore: --subject wants NAME=\"what it is\", not " + ", ".join(map(repr, odd)))
    kind = kind or next((a["kind"] for a in old), None)
    subs = ({n: (t, kind) for n, t in (s.split("=", 1) for s in subjects)} or
            {a["id"][len(a["look"]) + 1:]: (a["subject"], a["kind"]) for a in old})
    if not subs or not all(k and "kind: " + k in blocks for _, k in subs.values()):
        sys.exit("explore: give --kind K (a '## kind: K' in style.md) and --subject NAME=\"text\" for each subject")
    bad = [n for n in lks + list(subs) if not re.fullmatch(r"[\w-]+", n)]
    assert not bad, f"look and subject names: letters, digits, _ and - only (they make the ids): {bad}"
    path = os.path.join(proj, "assets.json")
    entries = json.load(open(path)) if os.path.exists(path) else []
    byid, added, changed = {a["id"]: a for a in entries}, 0, 0
    for lk in lks:
        for name, (text, k) in subs.items():
            a = byid.get(f"{lk}.{name}")
            if a is None:
                entries.append({"id": f"{lk}.{name}", "kind": k, "look": lk, "subject": text})
                added += 1
            elif (a.get("subject"), a.get("look")) != (text, lk):
                a.update(subject=text, look=lk)
                changed += 1
    save_manifest(proj, entries)
    print(f"{len(lks)} looks x {len(subs)} subjects: {added} added, {changed} changed")


def users(proj, specs, assets, gone):
    """Entries that stay and need a picture of those that go, by id or by path, also for its crop: ["icon uses out/coin.png", ...]."""
    stay = {aid: a for aid, a in assets.items() if aid not in gone}
    return [f"{aid} uses {f}" for aid, a in stay.items() for f in [aid] + [r.get("from") for r in a.get("refs", [])] + [(settings(specs, stay, aid) or {}).get("crop")]
            if f and isinstance(f, str) and any(same_file(resolve(proj, assets, f), p) for g in gone for p in files_of(proj, "out", g)[::2])]


def move_out(proj, words, assets, gone, keep):
    """assets.json becomes keep, and the pictures of the entries gone from it go to _rejected/<id>.dropped.png: both or
    neither, so the same command works once the cause is gone. Returns whose pictures moved."""
    save_manifest(proj, keep)  # before the pictures: an entry without its picture would be drawn, and paid for, again
    drawn, moved = [aid for aid in gone if os.path.exists(out_png(proj, aid))], []
    try:
        for aid in drawn:
            moved.append((aid, put_aside(proj, aid, "dropped")))
    except OSError as e:
        for aid, dst in moved:
            put_back(proj, aid, dst)
        save_manifest(proj, list(assets.values()))
        sys.exit(f"{words}, cannot move pictures to _rejected/ ({e})")
    return drawn


def drop(proj, names):
    """Take subjects out of the exploration, across all looks: their entries leave assets.json, so a later explore does
    not bring them back, and their pictures go to _rejected/<id>.dropped.png. Nothing happens when a name is not in the
    matrix or an entry that stays uses one of the pictures as a reference."""
    _, specs, assets, _ = load(proj)
    subject = {aid: aid[len(a["look"]) + 1:] for aid, a in assets.items()  # only ids explore would write
               if a.get("look") and not bad_name(aid) and aid.startswith(a["look"] + ".")}
    missing = [n for n in names if n not in subject.values()]
    if missing:
        sys.exit(f"explore: no subject {', '.join(map(repr, missing))} to drop; there are: {', '.join(dict.fromkeys(subject.values()))}")
    gone = [aid for aid, name in subject.items() if name in names]
    used = users(proj, specs, assets, gone)
    if used:
        sys.exit(f"explore: nothing dropped, other entries use these pictures: {'; '.join(used)}. Change those first")
    drawn = move_out(proj, "explore: nothing dropped", assets, gone, [a for aid, a in assets.items() if aid not in gone])
    print(f"dropped {', '.join(names)}: {len(gone)} entries" + (f", {len(drawn)} pictures moved to _rejected/<id>.dropped.png" if drawn else ""))


def matrix(proj, out, h=240, pad=10):
    """The exploration as one picture: a row per look (style.md order), a column per subject, look names on the left,
    subject names on top. A cell with no picture says why (not drawn, BLOCKED, no entry) so nothing after it shifts.
    Not sheet: sheet skips missing pictures and wraps long rows, and a grid must do neither."""
    from PIL import Image, ImageDraw
    blocks, _, assets, _ = load(proj)
    rows = [lk for lk in looks(blocks) if any(a.get("look") == lk for a in assets.values())]
    cols = list(dict.fromkeys(aid[len(a["look"]) + 1:] for aid, a in assets.items() if a.get("look") in rows))
    if not rows:
        sys.exit("matrix: no entries with a look in the manifest; run explore first")
    blocked = {l.split("\t")[1] for l in open_log(proj) if "\tBLOCKED\t" in l}
    pics = {}
    for lk in rows:
        for c in cols:
            if os.path.exists(out_png(proj, f"{lk}.{c}")):
                im = Image.open(out_png(proj, f"{lk}.{c}")).convert("RGBA")
                pics[lk, c] = im.resize((max(1, round(im.width * h / im.height)), h), Image.NEAREST if im.height <= h else Image.LANCZOS)
    widths = [max([pics[lk, c].width for lk in rows if (lk, c) in pics] or [h]) for c in cols]
    fs = max(14, h // 12)
    f, measure = font(fs), ImageDraw.Draw(Image.new("RGB", (1, 1)))
    left, top = 2 * pad + max(measure.textlength(lk, font=f) for lk in rows), fs + 2 * pad
    canvas = Image.new("RGB", (round(left) + sum(w + pad for w in widths), top + len(rows) * (h + pad)), (36, 36, 40))
    d, x = ImageDraw.Draw(canvas), round(left)
    for c, w in zip(cols, widths):
        d.text((x, pad), c, fill=(225, 225, 225), font=f)
        x += w + pad
    for r, lk in enumerate(rows):
        y, x = top + r * (h + pad), round(left)
        d.text((pad, y + (h - fs) // 2), lk, fill=(225, 225, 225), font=f)
        for c, w in zip(cols, widths):
            aid = f"{lk}.{c}"
            if (lk, c) in pics:
                im = pics[lk, c]
                at = (x + (w - im.width) // 2, y)
                canvas.paste(Image.new("RGB", im.size, "#808080"), at)  # the grey shows where it is transparent
                canvas.paste(im, at, im)
            else:
                d.rectangle((x, y, x + w - 1, y + h - 1), fill=(52, 52, 58))
                why = "no entry" if aid not in assets else "BLOCKED" if aid in blocked else "not drawn"
                d.text((x + pad, y + (h - fs) // 2), why, fill=(217, 83, 79) if why == "BLOCKED" else (150, 150, 158), font=f)
            x += w + pad
    canvas.save(out)
    print(f"{out}\t{len(rows)} looks x {len(cols)} subjects, {len(rows) * len(cols) - len(pics)} without a picture")


def is_scene(proj, a, spec):
    """Whether a picture is more likely a place with many things in it than one thing alone, by its shape: the kind's
    "ar", else the picture's own. Screen-shaped (4:3 and wider, or tall like a phone) is a scene, unless the kind is
    cut out ("alpha"): a wide platform on nothing is still one thing."""
    if spec.get("alpha"):
        return False
    if spec.get("ar"):
        shape = ratio(spec["ar"])
    else:
        with open(out_png(proj, a["id"]), "rb") as f:
            head = f.read(24)
        shape = int.from_bytes(head[16:20], "big") / int.from_bytes(head[20:24], "big") if picture_type(head) == "png" else 1
    return not 0.6 < shape < 1.3


def narrow(proj, picks, dest):
    """The look(s) the person picked -> the start of a style pack in a new folder; the exploration stays as it is.
    dest/style.md: "## style" is the exploration's style paragraph plus each picked look's paragraph, the other
    sections (kinds, setting) are copied. The picked rows' pictures go to dest/anchors/<look>.<subject>.png. The
    manifest redraws the row's subjects with the new pack, each with another subject's anchor as a style reference, to
    set beside the anchors at the style gate: the next one in the row that is no scene (is_scene), because what is in
    a reference leaks, and a scene may hold the subject itself (Night Orchard: the crow got the field full of crows).
    Whether two subjects are alike the script cannot know, so it prints who got what."""
    blocks, specs, assets, version = load(proj)
    missing = [lk for lk in picks if "look: " + lk not in blocks]
    if missing:
        sys.exit(f"narrow: style.md has no look {', '.join(missing)}; looks: {', '.join(looks(blocks))}")
    row = {lk: [aid for aid, a in assets.items() if a.get("look") == lk and os.path.exists(out_png(proj, aid))] for lk in picks}
    there = [f for f in ["style.md", "assets.json"] + [f"anchors/{aid}.png" for aid in sum(row.values(), [])] if os.path.lexists(os.path.join(dest, f))]
    away = [aid for aid in sum(row.values(), []) if outside(proj, out_png(proj, aid))]
    if away:  # as an anchor it would pass for the new project's own, and run would upload it
        sys.exit(f"narrow: the pictures of {', '.join(away)} are links to files outside the project; put the pictures themselves in out/")
    if there:
        sys.exit(f"narrow: {dest} already has {', '.join(there)}; give a new folder")
    os.makedirs(os.path.join(dest, "anchors"), exist_ok=True)
    for aid in sum(row.values(), []):
        shutil.copy(out_png(proj, aid), os.path.join(dest, "anchors", aid + ".png"))
    raw = open(os.path.join(proj, "style.md")).read()
    rest = [f"## {n.strip()}\n{b.strip()}\n" for n, b in re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", raw, re.S | re.M)
            if n.strip() != "style" and not n.startswith("look: ")]
    style = " ".join([blocks.get("style", "")] + [blocks["look: " + lk] for lk in picks]).strip()
    with open(os.path.join(dest, "style.md"), "w") as f:
        f.write(f"# Style pack (narrowed from an exploration)\n\nVersion 1. From {os.path.basename(os.path.abspath(proj))}, look "
                f"{' + '.join(picks)} (exploration style.md {version}). Same hand: anchors/ are style references.\n"
                "To do before the style gate: " + ("cut the looks' paragraphs in ## style into one (what to take from "
                "each); " if len(picks) > 1 else "") + "write the display size; turn the copied exploration kind(s) "
                "into the game's kinds.\n\n## style\n" + (f"spec: {json.dumps(specs['style'])}\n" if specs.get("style") else "") + style + "\n\n" + "\n".join(rest))
    undrawn = [aid for aid, a in assets.items() if a.get("look") in picks and aid not in sum(row.values(), [])]
    if undrawn:
        print(f"not drawn, so not in the new pack: {', '.join(undrawn)}")
    subs = {}  # subject -> (kind, text), from the picked rows
    for lk in picks:
        for aid in row[lk]:
            subs.setdefault(aid[len(lk) + 1:], (assets[aid]["kind"], assets[aid]["subject"]))
    entries = []
    scenes = {aid for aid in sum(row.values(), []) if is_scene(proj, assets[aid], specs.get("kind: " + assets[aid]["kind"], {}))}
    for name, (kind, text) in subs.items():
        refs = []
        for lk in picks:
            me = f"{lk}.{name}"
            at = row[lk].index(me) + 1 if me in row[lk] else 0
            others = [aid for aid in row[lk][at:] + row[lk][:at] if aid != me]  # the next subject's picture first
            if others:
                nxt = min(others, key=lambda aid: aid in scenes)
                refs.append({"from": f"anchors/{nxt}.png", "role": f"style anchor, look {lk}"})
                print(f"{name}\tref {refs[-1]['from']}" + ("\ta scene: the row has no other picture of one thing" if nxt in scenes else ""))
        if not refs:
            print(f"{name}\tno style reference: the row has no other picture")
        entries.append({"id": name, "kind": kind, "subject": text, **({"refs": refs} if refs else {})})
    json.dump(entries, open(os.path.join(dest, "assets.json"), "w"), ensure_ascii=False, indent=1)
    print(f"{dest}/style.md, {len(entries)} check entries in assets.json, {len(sum(row.values(), []))} anchors")
    if any("refs" in e for e in entries):
        print("where a ref is like its subject (two monsters), or shows it, point \"from\" at another anchor in assets.json before run")


# ---------- the command line ----------

def switch(v):
    if v not in ("0", "1"):
        raise ValueError("takes 0 or 1")
    return v == "1"


def whole(v, least=0):
    if not re.fullmatch(r"\d+", v) or int(v) < least:
        raise ValueError(f"takes a whole number, {least} or more")
    return int(v)


def count(v):
    return whole(v, 1)


def shades(v):
    if not 2 <= whole(v) <= 256:
        raise ValueError("takes a whole number from 2 to 256")
    return int(v)


def number(v):
    if not re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?", v):
        raise ValueError("takes a number")
    return float(v)


def text(v):
    return v


def many(v):
    return [v]


# What each command takes: the words after PROJECT ([...]: may be left out, ...: any number of them) and its options.
# The usage at the top says the same to people and agents; test_prax.py compares the two.
TAKES = {
    "run": ("", {"only": str, "par": count, "wait": whole, "stale": switch, "effort": str, "backend": str, "model": str, "edit": str, "quality": str}),
    "status": ("", {}),
    "lint": ("", {}),
    "check": ("[ID...]", {}),
    "key": ("[ID...]", {}),
    "sheet": ("OUT.png ITEM...", {"h": count, "bg": str}),
    "scene": ("OUT.png", {"size": str, "fill": str, "tile": switch, "put": many, "say": text, "pixel": count}),
    "bake": ("", {"only": str, "force": switch}),
    "motion": ("ID|SEQ NAME", {"bob": number, "frames": count, "swap": str, "ms": count}),
    "export": ("", {"out": str, "max": count, "pad": whole, "extrude": whole, "godot": switch, "colors": shades}),
    "turn": ("MODEL.glb NAME", {"kind": str, "views": count, "angle": number, "ortho": switch, "size": count, "action": str,
                                "fps": number, "light": str, "exposure": number}),
    "lift": ("ID", {"model": str, "resolution": count, "faces": count, "seed": whole, "resume": str, "timeout": whole, "force": switch}),
    "take": ("ID [IMAGE.png]", {}),
    "describe": ("PIC...", {"ask": text, "effort": str}),
    "ref": ("URL NAME", {"note": text}),
    "cut": ("IMAGE", {"grid": str, "box": str, "inset": number, "name": str}),
    "serve": ("", {"port": whole, "minutes": number}),
    "explore": ("", {"kind": str, "subject": many, "drop": str}),
    "matrix": ("OUT.png", {"h": count}),
    "narrow": ("LOOK[,LOOK] NEWDIR", {}),
}


def command_line(argv):
    """argv -> (command, [PROJECT, ...], {option: value}). Anything a command does not take stops it here, by name."""
    cmd = argv[0]
    if cmd not in TAKES:
        sys.exit(f"prax.py: no command {cmd!r}; there are {', '.join(TAKES)}")
    words, takes = ["PROJECT", *TAKES[cmd][0].split()], TAKES[cmd][1]
    pos, opts, i = [], {}, 1
    while i < len(argv):
        word, i = argv[i], i + 1
        if word in ("-h", "--help"):
            sys.exit(__doc__)
        if not word.startswith("--"):
            pos.append(word)
            continue
        key, given, val = word[2:].partition("=")
        if key not in takes:
            sys.exit(f"{cmd}: no option --{key}; " + (f"it takes --{', --'.join(takes)}" if takes else "it takes none"))
        free = takes[key] in (text, many)  # words for people: they may start with --, unless that is the next option
        if not given:
            if i == len(argv) or argv[i].startswith("--") and (not free or argv[i][2:].partition("=")[0] in takes):
                sys.exit(f"{cmd}: --{key} has no value" + (f" (if {argv[i]!r} is the value, write --{key}={argv[i]!r})" if i < len(argv) else ""))
            val, i = argv[i], i + 1
        if not val:
            sys.exit(f"{cmd}: --{key} is empty")
        try:
            val = takes[key](val)
        except ValueError as e:
            sys.exit(f"{cmd}: --{key} {e}, not {val!r}")
        if key in opts and takes[key] is not many:
            sys.exit(f"{cmd}: --{key} is there twice; give it once" + (", as a,b" if key in ("only", "drop") else ""))
        opts[key] = opts.get(key, []) + val if takes[key] is many else val
    need = [w for w in words if not w.startswith("[")]
    if len(pos) < len(need):
        sys.exit(f"{cmd}: {need[len(pos)].rstrip('.')} is missing; it goes {cmd} {' '.join(words)}")
    if len(pos) > len(words) and "..." not in words[-1]:
        sys.exit(f"{cmd}: {pos[len(words)]!r} is one word too many; it goes {cmd} {' '.join(words)} "
                 "(a list is one word: a,b; a text with spaces needs quotes)")
    if "" in pos:
        sys.exit(f"{cmd}: {words[min(pos.index(''), len(words) - 1)].strip('[].')} is empty")
    return cmd, pos, opts


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    cmd, pos, opts = command_line(sys.argv[1:])
    proj = pos[0]
    if cmd == "run":
        sys.exit(1 if run(proj, opts) else 0)  # so that "run && bake" stops
    elif cmd == "status":
        status(proj)
    elif cmd == "lint":
        blocks, specs, assets, _ = load(proj)
        e, w = lint(proj, blocks, assets, specs)
        print("\n".join([f"error: {x}" for x in e] + [f"warn: {x}" for x in w]) or "ok")
        sys.exit(1 if e else 0)
    elif cmd == "check":
        check(proj, pos[1:])
    elif cmd == "key":
        rekey(proj, pos[1:])
    elif cmd == "sheet":
        sheet(proj, pos[1], pos[2:], opts.get("h", 300), opts.get("bg", "#808080"))
    elif cmd == "scene":
        scene(proj, pos[1], opts.get("size", "1280x720"), opts.get("fill"), opts.get("put", ()), opts.get("say"), opts.get("pixel", 1),
              opts.get("tile", False))
    elif cmd == "bake":
        bake(proj, opts)
    elif cmd == "motion":
        motion(proj, pos[1], pos[2], opts.get("bob", 0), opts.get("frames", 4), opts.get("swap", ""), opts.get("ms"))
    elif cmd == "export":
        export(proj, opts.get("out"), opts.get("max", 2048), opts.get("pad", 2), opts.get("extrude", 1), opts.get("godot", False),
               opts.get("colors"))
    elif cmd == "turn":
        turn(proj, pos[1], pos[2], opts.get("kind") or sys.exit("turn: --kind KIND (a '## kind:' in style.md)"),
             opts.get("views", 8), opts.get("angle", 30.0), opts.get("ortho", True), opts.get("size", 512), opts.get("action"),
             opts.get("fps", 12.0), opts.get("light", "soft"), opts.get("exposure", 0.0))
    elif cmd == "lift":
        lift(proj, pos[1], opts.get("model", "fal-ai/trellis-2"), opts.get("resolution", 1024), opts.get("faces", 50000), opts.get("seed", 1),
             opts.get("resume"), opts.get("timeout", 600), opts.get("force", False))
    elif cmd == "take":
        with locked(os.path.join(proj, "out"), "take"):  # key may be filing this very picture
            take(proj, *pos[1:])
    elif cmd == "describe":
        describe(proj, pos[1:], opts.get("ask") or sys.exit("describe: --ask \"what to write\" is missing"), opts.get("effort", "medium"))
    elif cmd == "ref":
        ref(proj, pos[1], pos[2], opts.get("note", ""))
    elif cmd == "cut":
        cut(proj, pos[1], opts.get("grid") or sys.exit("cut: --grid COLUMNSxROWS is missing"), opts.get("box"), opts.get("name"), opts.get("inset", 0.0))
    elif cmd == "explore":
        if "drop" in opts:
            if "subject" in opts or "kind" in opts:
                sys.exit("explore: --drop goes alone; add subjects in a second call")
            with locked(os.path.join(proj, "out"), "explore"):  # as take
                drop(proj, opts["drop"].split(","))
        else:
            explore(proj, opts.get("subject", ()), opts.get("kind"))
    elif cmd == "matrix":
        matrix(proj, pos[1], opts.get("h", 240))
    elif cmd == "narrow":
        narrow(proj, pos[1].split(","), pos[2])
    elif cmd == "serve":
        serve(proj, opts.get("port", 8765), opts.get("minutes", 0))
