#!/usr/bin/env python3
"""Self-check for prax.py's local parts (no Codex calls):  uv run --with pillow test_prax.py"""
import glob, json, os, sys, tempfile

from PIL import Image, ImageChops, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prax


def project(style, assets):
    d = tempfile.mkdtemp()
    open(os.path.join(d, "style.md"), "w").write(style)
    json.dump(assets, open(os.path.join(d, "assets.json"), "w"))
    return d


def test_load_reads_spec_and_bake():
    d = project('## style\nink.\n\n## kind: prop\nspec: {"alpha": true}\nbake: {"size": 8}\nA prop.\n', [{"id": "a", "kind": "prop", "subject": "x"}])
    blocks, specs, _, _ = prax.load(d)
    assert specs["kind: prop"] == {"alpha": True, "bake": {"size": 8}}
    assert blocks["kind: prop"] == "A prop."


def test_bake_crops_keeps_shape_snaps_and_cuts_alpha():
    im = Image.new("RGBA", (200, 200))
    ImageDraw.Draw(im).rectangle((50, 80, 149, 119), fill=(250, 40, 140, 255))  # 100x40 thing in a wide margin
    out = prax.bake_one(im, {"size": 20, "resample": "box", "palette": ["ff2d95", "000000"], "alpha": 110})
    assert out.size == (20, 8), out.size
    assert not any(out.getchannel("A").histogram()[1:255])
    assert out.convert("RGB").getpixel((10, 4)) == (255, 45, 149)


def test_bake_seamless_wraps():
    im = Image.new("L", (64, 64))
    im.putdata([x * 4 for y in range(64) for x in range(64)])  # dark to light: the right edge does not meet the left
    im = im.convert("RGB")
    out = prax.bake_one(im, {"size": 32, "seamless": True}).convert("L")
    left, right = out.crop((0, 0, 1, 32)), out.crop((31, 0, 32, 32))
    assert ImageChops.difference(left, right).getextrema()[1] < 40


def test_bake_glow_has_black_corners():
    im = Image.new("RGB", (64, 64), (30, 30, 30))
    ImageDraw.Draw(im).ellipse((16, 16, 47, 47), fill=(255, 0, 200))
    out = prax.bake_one(im, {"size": 32, "glow": True, "palette": ["ff2d95", "0b0710"]}).convert("RGB")
    assert out.getpixel((0, 0)) == (0, 0, 0) and out.getpixel((16, 16)) != (0, 0, 0)


def test_lint_catches_manifest_mistakes():
    d = project("## kind: s\nspec: {\"ar\": \"2:3\"}\nA card, no portrait of anyone.\n", [
        {"id": "a", "kind": "s", "subject": "x", "refs": [{"from": "b"}, {"from": "b"}]},
        {"id": "b", "kind": "s", "subject": "x", "refs": [{"from": "a", "keep": "all"}]},
        {"id": "c", "kind": "nope", "subject": "x", "refs": [{"from": "anchors/missing.png"}]}])
    blocks, specs, assets, _ = prax.load(d)
    err, warn = prax.lint(d, blocks, assets, specs)
    text = " | ".join(err + warn)
    for want in ("kind s: spec has an aspect ratio", "a: the same ref twice", "circle", "no '## kind: nope'", "neither an id nor a file", "not every one says its role"):
        assert want in text, (want, text)


def test_stale_follows_prompt_and_copied_refs_only():
    d = project("## kind: s\nx\n", [
        {"id": "base", "kind": "s", "subject": "x"},
        {"id": "copy", "kind": "s", "subject": "x", "refs": [{"from": "base", "role": "r", "keep": "all"}]},
        {"id": "copy2", "kind": "s", "subject": "x", "refs": [{"from": "copy", "role": "r", "keep": "all"}]},
        {"id": "styled", "kind": "s", "subject": "x", "refs": [{"from": "base", "role": "r"}]}])
    blocks, _, assets, _ = prax.load(d)
    os.makedirs(os.path.join(d, "out"))
    for i, aid in enumerate(["copy", "copy2", "styled", "base"]):  # base drawn last: newer than what copies it
        Image.new("RGB", (4, 4)).save(os.path.join(d, "out", aid + ".png"))
        json.dump({"prompt": prax.prompt(blocks, assets[aid]), "drawn": f"2026-12-01 10:00:0{i}"},
                  open(os.path.join(d, "out", aid + ".json"), "w"))
    why = prax.stale(d, blocks, assets)
    assert set(why) == {"copy", "copy2"}, why
    assets["styled"]["subject"] = "y"
    assert prax.stale(d, blocks, assets)["styled"] == "prompt changed"


def test_bake_bleeds_colour_under_transparency():
    im = Image.new("RGBA", (64, 64), (255, 0, 0, 0))  # invisible red all around, like Codex leaves it
    ImageDraw.Draw(im).rectangle((12, 28, 18, 36), fill=(255, 0, 0, 10))  # and a faint red halo, as Codex leaves (255,0,0,1..31)
    ImageDraw.Draw(im).ellipse((16, 16, 47, 47), fill=(20, 120, 40, 255))
    out = prax.bake_one(im, {"crop": False})
    r, g, b, a = out.getpixel((32, 14))
    assert a == 0 and g > r, (r, g, b, a)  # the colour next to the edge is the green's, not the red's
    r, g, b, a = out.getpixel((14, 32))
    assert a == 10 and g > r, (r, g, b, a)  # the faint halo keeps its alpha but takes the green
    # farther out, where the 8-bit blurred alpha rounds to 0, no channel may blow up to 255
    bad = [p for p in out.getdata() if p[3] == 0 and p[:3] != (0, 0, 0) and max(abs(x - y) for x, y in zip(p, (20, 120, 40))) > 40]
    assert not bad, bad[:5]


def figure(foot=None, arm=(0, 0), size=512):
    """A body (head on a torso) with an arm, and optionally a foot sticking out: frames of a walk."""
    im = Image.new("RGBA", (size, size))
    d = ImageDraw.Draw(im)
    d.rectangle((200, 220, 311, 330), fill=(240, 240, 230, 255))  # torso
    d.ellipse((215, 170, 296, 251), fill=(90, 30, 120, 255))      # head
    d.rectangle((150 + arm[0], 240 + arm[1], 199 + arm[0], 270 + arm[1]), fill=(250, 140, 60, 255))  # arm
    if foot:
        d.rectangle(foot, fill=(40, 20, 50, 255))
    return im


def test_align_finds_scale_and_shift_not_the_box():
    a = figure()
    b = prax.warp(figure(foot=(230, 330, 260, 420)), 0.95, 14, -9)  # shrunk, moved, and a foot widens its box
    s, dx, dy = prax.align(prax.ink(a), prax.ink(b))
    assert abs(s - 1 / 0.95) < 0.01 and abs(dx + 14 / 0.95) <= 3 and abs(dy - 9 / 0.95) <= 3, (s, dx, dy)


def test_pin_keeps_what_moves():
    base = figure()
    moved = figure(arm=(0, 60))  # the arm moved; everything is redrawn a shade off
    jitter = Image.eval(moved.convert("RGB"), lambda v: min(255, v + 6)).convert("RGBA")
    jitter.putalpha(moved.getchannel("A"))
    out, share = prax.pin(base, jitter)
    assert out.getpixel((255, 300)) == base.getpixel((255, 300))     # the torso is frame 0's again
    assert out.getpixel((175, 315)) == jitter.getpixel((175, 315))   # the arm where it moved to stays
    assert out.getpixel((175, 255))[3] == 0                          # and is not also where it was
    assert 0.3 < share < 1, share


def test_bake_sequence_keeps_the_body_still():
    d = project('## kind: c\nbake: {"size": 64, "resample": "box", "alpha": 110}\nA character.\n',
                [{"id": f"w{i}", "kind": "c", "subject": "x", "seq": "w", "ms": 100} for i in range(3)])
    os.makedirs(os.path.join(d, "out"))
    feet = [None, (100, 300, 180, 320), (230, 340, 260, 440)]  # a foot out to the side, then one down
    for i, foot in enumerate(feet):
        figure(foot=foot).save(os.path.join(d, "out", f"w{i}.png"))
    prax.bake(d, {})
    frames = [Image.open(os.path.join(d, "baked", f"w{i}.png")) for i in range(3)]
    assert len({f.size for f in frames}) == 1, [f.size for f in frames]
    white = lambda im: Image.eval(im.convert("RGB"), lambda v: 255 if v > 200 else 0).convert("L").point(lambda v: 255 if v == 255 else 0)
    torso = lambda im: ImageChops.multiply(white(im), im.getchannel("A")).getbbox()  # visible pixels only: bleed tints the rest
    assert len({torso(f) for f in frames}) == 1, [torso(f) for f in frames]
    alone = [prax.bake_one(figure(foot=f), {"size": 64, "resample": "box", "alpha": 110}) for f in feet]
    assert len({torso(f) for f in alone}) > 1  # baked one by one, the body jumps
    meta = json.load(open(os.path.join(d, "baked", "w.sheet.json")))
    assert [f["x"] for f in meta["frames"]] == [0, frames[0].width, 2 * frames[0].width] and meta["frames"][0]["ms"] == 100
    for ext in (".sheet.png", ".gif", ".onion.png"):
        assert os.path.exists(os.path.join(d, "baked", "w" + ext))


def test_bake_sequence_align_false_keeps_growth():
    def grow(align):
        d = project('## kind: fx\nbake: {"size": 64, "resample": "box", "alpha": 110%s}\nA burst.\n' % align,
                    [{"id": f"g{i}", "kind": "fx", "subject": "x", "seq": "g"} for i in range(3)])
        os.makedirs(os.path.join(d, "out"))
        for i, r in enumerate((80, 86, 92)):  # each frame ~7% bigger: inside what align would scale away
            im = Image.new("RGBA", (256, 256))
            ImageDraw.Draw(im).ellipse((128 - r, 128 - r, 128 + r, 128 + r), fill=(255, 140, 0, 255))
            im.save(os.path.join(d, "out", f"g{i}.png"))
        prax.bake(d, {})
        return [Image.open(os.path.join(d, "baked", f"g{i}.png")).getchannel("A").getbbox() for i in range(3)]
    off = grow(', "align": false')
    widths = [b[2] - b[0] for b in off]
    assert widths[0] < widths[1] < widths[2], off
    on = grow("")
    assert max(b[2] - b[0] for b in on) - min(b[2] - b[0] for b in on) < widths[2] - widths[0], on  # aligned: flattened


def test_motion_swaps_colours_and_bobs():
    d = project("## kind: c\nA character.\n", [{"id": "c", "kind": "c", "subject": "x"}])
    os.makedirs(os.path.join(d, "out"))
    im = Image.new("RGBA", (20, 40))
    ImageDraw.Draw(im).rectangle((5, 10, 14, 39), fill=(255, 45, 149, 255))
    ImageDraw.Draw(im).rectangle((5, 10, 14, 14), fill=(0, 229, 255, 255))
    im.save(os.path.join(d, "out", "c.png"))
    prax.motion(d, "c", "c.team2", swap="ff2d95:00e5ff,00e5ff:ff2d95")
    out = Image.open(os.path.join(d, "baked", "c.team2.sheet.png")).convert("RGBA")
    assert out.getpixel((8, 30)) == (0, 229, 255, 255) and out.getpixel((8, 12)) == (255, 45, 149, 255)
    assert out.getpixel((0, 0))[3] == 0
    prax.motion(d, "c", "c.idle", bob=0.1, frames=4)
    meta = json.load(open(os.path.join(d, "baked", "c.idle.sheet.json")))
    sheet = Image.open(os.path.join(d, "baked", "c.idle.sheet.png"))
    boxes = [sheet.crop((f["x"], 0, f["x"] + f["w"], f["h"])).getchannel("A").getbbox() for f in meta["frames"]]
    assert len(boxes) == 4 and {b[3] for b in boxes} == {40}, boxes  # the feet stay on the ground
    assert boxes[2][1] > boxes[0][1]                                  # half way, the top has come down


def test_export_packs_pages_extrudes_and_reads_back():
    import contextlib, io, random
    rnd = random.Random(1)
    assets = [{"id": f"p{i}", "kind": "k", "subject": "x"} for i in range(12)] + \
             [{"id": f"w{i}", "kind": "k", "subject": "x", "seq": "w", "ms": 100 + 20 * i} for i in range(3)] + \
             [{"id": "raw", "kind": "k", "subject": "x"}, {"id": "nobake", "kind": "plain", "subject": "x"}]
    d = project('## kind: k\nbake: {"size": 40}\nA.\n\n## kind: plain\nB.\n', assets)
    for sub in ("out", "baked"):
        os.makedirs(os.path.join(d, sub))
    pics = {}
    for a in assets:
        im = Image.new("RGBA", (rnd.randint(5, 60), rnd.randint(5, 60)))
        im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256), rnd.choice((0, 255))) for _ in range(im.width * im.height)])
        im.save(os.path.join(d, "out", a["id"] + ".png"))
        if a["id"] not in ("raw", "nobake") and not a.get("seq"):
            im.save(os.path.join(d, "baked", a["id"] + ".png"))
            pics[a["id"]] = im
    frames = [Image.new("RGBA", (24, 30), (40 * i, 200, 90, 255)) for i in range(3)]
    for i, f in enumerate(frames):
        f.save(os.path.join(d, "baked", f"w{i}.png"))
        pics[f"w{i}"] = f
    prax.write_seq(d, "w", frames, [100, 120, 140], ["w0", "w1", "w2"])
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        prax.export(d, maxside=128, pad=2, extrude=1, godot=True)
    assert "raw\tNOT BAKED" in log.getvalue() and "nobake\tNOT BAKED (kind plain has no bake: line)" in log.getvalue(), log.getvalue()
    pages = sorted(glob.glob(os.path.join(d, "export", "atlas-*.json")))
    assert len(pages) > 1, pages  # 14 pictures up to 60px do not fit in one 128px page
    seen = {}
    for p in pages:
        meta = json.load(open(p))
        assert sorted(meta["meta"]["related_multi_packs"]) == sorted(os.path.basename(q) for q in pages if q != p)
        atlas = Image.open(os.path.join(d, "export", meta["meta"]["image"])).convert("RGBA")
        assert max(atlas.size) <= 128
        rects = []
        for n, f in meta["frames"].items():
            r = f["frame"]
            assert list(atlas.crop((r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"])).getdata()) == list(pics[n].getdata()), n
            for y in range(r["h"]):  # extruded: the column left of the picture repeats its first column
                assert atlas.getpixel((r["x"] - 1, r["y"] + y)) == pics[n].getpixel((0, y)), n
            assert atlas.getpixel((r["x"] - 1, r["y"] - 1)) == pics[n].getpixel((0, 0)), n  # and the corner
            rects.append((r["x"] - 1, r["y"] - 1, r["x"] + r["w"] + 1, r["y"] + r["h"] + 1))
            seen[n] = f
        for i, a in enumerate(rects):
            for b in rects[:i]:
                assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (a, b)  # no overlap, extrusion too
        if "w" in meta["animations"]:
            assert meta["animations"]["w"] == ["w0", "w1", "w2"]
            assert [meta["frames"][n]["duration"] for n in meta["animations"]["w"]] == [100, 120, 140]
            assert meta["frames"]["w0"]["pivot"] == meta["frames"]["w0"]["anchor"] == {"x": 0.5, "y": 1.0}
            assert 'name": &"w"' in open(p[:-5] + ".tres").read()
    assert set(seen) == set(pics), set(pics) ^ set(seen)
    os.remove(os.path.join(d, "out", "w1.png"))  # a frame rejected after the bake: its old sheet must not ship
    with contextlib.redirect_stdout(log):
        prax.export(d, maxside=128)
    assert "w\tNOT BAKED" in log.getvalue()
    assert not any("w0" in json.load(open(p))["frames"] for p in glob.glob(os.path.join(d, "export", "atlas*.json")))


def explored():
    """An exploration: 3 looks x 2 subjects, every picture a flat colour of its own, as if drawn."""
    d = project('## style\nA game.\n\n## kind: probe\nspec: {"ar": "1:1"}\nOne square picture.\n\n'
                '## look: ink\nBlack ink lines.\n\n## look: pix\nPixel art.\n\n## look: wash\nWatercolour.\n', [])
    prax.explore(d, ["hero=a girl with a lamp", "coin=an old coin"], "probe")
    blocks, _, assets, _ = prax.load(d)
    os.makedirs(os.path.join(d, "out"))
    for i, aid in enumerate(assets):
        Image.new("RGB", (64, 64), (30 * i, 200 - 30 * i, 90)).save(os.path.join(d, "out", aid + ".png"))
        json.dump({"prompt": prax.prompt(blocks, assets[aid]), "drawn": "2026-12-01 10:00:00"}, open(os.path.join(d, "out", aid + ".json"), "w"))
    return d


def test_explore_writes_looks_times_subjects():
    d = explored()
    blocks, _, assets, _ = prax.load(d)
    assert list(assets) == ["ink.hero", "ink.coin", "pix.hero", "pix.coin", "wash.hero", "wash.coin"], list(assets)
    assert assets["pix.coin"] == {"id": "pix.coin", "kind": "probe", "look": "pix", "subject": "an old coin"}
    p = prax.prompt(blocks, assets["pix.coin"])
    assert "Subject: an old coin Art style: Pixel art. Style: A game." in p and p.count("Pixel art") == 1, p
    assert "Black ink" not in p
    prax.explore(d)  # again, no subjects given: the ones already there; nothing new
    assert len(json.load(open(os.path.join(d, "assets.json")))) == 6
    open(os.path.join(d, "style.md"), "a").write('\n## kind: wide\nspec: {"ar": "16:9"}\nA wide scene, landscape format 16:9.\n')
    prax.explore(d, ["room=a library"], "wide")
    open(os.path.join(d, "style.md"), "a").write("\n## look: neon\nNeon glow.\n")
    prax.explore(d)  # a new look gets its row, each subject in its own kind (coldstart 3: the library came out square)
    entries = json.load(open(os.path.join(d, "assets.json")))
    assert [(a["id"], a["kind"]) for a in entries][-3:] == [("neon.hero", "probe"), ("neon.coin", "probe"), ("neon.room", "wide")]
    blocks, specs, assets, _ = prax.load(d)
    assert prax.lint(d, blocks, assets, specs) == ([], [])
    assets["pix.coin"]["look"] = "gone"
    assert "no '## look: gone'" in " ".join(prax.lint(d, blocks, assets, specs)[0])


def test_editing_one_look_stales_only_its_row():
    d = explored()
    blocks, _, assets, _ = prax.load(d)
    assert prax.stale(d, blocks, assets) == {}
    style = open(os.path.join(d, "style.md")).read().replace("Pixel art.", "Pixel art, 16 colours.")
    open(os.path.join(d, "style.md"), "w").write(style)
    blocks, _, assets, _ = prax.load(d)
    assert set(prax.stale(d, blocks, assets)) == {"pix.hero", "pix.coin"}


def test_matrix_keeps_its_place_when_cells_are_missing():
    d = explored()
    os.remove(os.path.join(d, "out", "ink.coin.png"))  # not drawn
    os.remove(os.path.join(d, "out", "pix.hero.png"))
    open(os.path.join(d, "log.tsv"), "w").write("12-01 10:00:00\tpix.hero\tBLOCKED\t9s\t{}\t\n")
    out = os.path.join(d, "m.png")
    prax.matrix(d, out, h=64, pad=10)
    m = Image.open(out).convert("RGB")
    _, _, assets, _ = prax.load(d)
    left = m.width - 2 * (64 + 10)  # two columns of 64 + pad on the right; labels on the left
    top = m.height - 3 * (64 + 10)
    for i, aid in enumerate(assets):
        r, c = divmod(i, 2)
        px = m.getpixel((left + c * 74 + 50, top + r * 74 + 50))  # away from any "not drawn" text
        want = (52, 52, 58) if aid in ("ink.coin", "pix.hero") else (30 * i, 200 - 30 * i, 90)
        assert px == want, (aid, px, want)


def test_narrow_makes_a_pack_that_loads_and_lints():
    d = explored()
    dest = os.path.join(d, "pack")
    prax.narrow(d, ["pix", "wash"], dest)
    blocks, specs, assets, _ = prax.load(dest)
    assert blocks["style"] == "A game. Pixel art. Watercolour.", blocks["style"]
    assert specs["kind: probe"] == {"ar": "1:1"} and not any(n.startswith("look: ") for n in blocks)
    assert sorted(os.listdir(os.path.join(dest, "anchors"))) == ["pix.coin.png", "pix.hero.png", "wash.coin.png", "wash.hero.png"]
    assert [r["from"] for r in assets["hero"]["refs"]] == ["anchors/pix.coin.png", "anchors/wash.coin.png"]  # unlike its subject
    assert prax.lint(dest, blocks, assets, specs) == ([], [])
    assert len(prax.load(d)[2]) == 6  # the exploration is untouched



def fake_blender(d, frames):
    """Stands in for Blender running turn.py: a picture per view and frame, and result.json."""
    pic = os.path.join(d, "pic.png")
    im = Image.new("RGBA", (64, 64))
    ImageDraw.Draw(im).rectangle((20, 10, 43, 50), fill=(200, 90, 30, 255))
    im.save(pic)
    exe = os.path.join(d, "blender")
    open(exe, "w").write(f"""#!{sys.executable}
import json, shutil, sys
job, out = sys.argv[sys.argv.index("--") + 1:][:2]
job = json.load(open(job))
n = {frames} if job["action"] else 1
for v in range(job["views"]):
    for k in range(n):
        shutil.copy({pic!r}, f"{{out}}/v{{v}}_f{{k}}.png")
json.dump({{"frames": n, "ms": 100, "actions": ["Walk"], "engine": "fake", "ground": [0.5, 0.8]}}, open(out + "/result.json", "w"))
""")
    os.chmod(exe, 0o755)
    return exe


def test_turn_renders_are_entries_codex_never_draws_and_stale_follows_the_model():
    d = project('## kind: k\nbake: {"size": 32}\nA render.\n', [{"id": "hero", "kind": "k", "subject": "x"}])
    os.makedirs(os.path.join(d, "models"))
    os.makedirs(os.path.join(d, "out"))
    blocks, _, assets, _ = prax.load(d)
    Image.new("RGB", (4, 4)).save(prax.out_png(d, "hero"))  # drawn by Codex earlier
    json.dump({"prompt": prax.prompt(blocks, assets["hero"]), "drawn": "2026-12-01 10:00:00"}, open(os.path.join(d, "out", "hero.json"), "w"))
    model = os.path.join(d, "models", "m.glb")
    open(model, "wb").write(b"glb one")
    os.environ["BLENDER"] = fake_blender(d, 3)
    try:
        prax.turn(d, model, "m", "k", views=4, action="Walk")
        prax.turn(d, model, "m", "k", views=4, light="flat")
        prax.turn(d, model, "m", "k", views=4, action="Walk")  # again: replaces its entries, adds none
        try:
            prax.turn(d, model, "m", "k", light="dim")
            assert False, "rendered with a light that does not exist"
        except SystemExit:
            pass
    finally:
        del os.environ["BLENDER"]
    blocks, specs, assets, _ = prax.load(d)
    assert list(assets)[0] == "hero" and len(assets) == 1 + 4 + 4 * 3, list(assets)
    assert [a for a in assets if a.startswith("m.walk.w.")] == ["m.walk.w.00", "m.walk.w.01", "m.walk.w.02"]
    assert set(prax.seqs(assets)) == {"m.walk.s", "m.walk.w", "m.walk.n", "m.walk.e"} and {"m.s", "m.w", "m.n", "m.e"} < set(assets)
    rec = json.load(open(os.path.join(d, "out", "m.walk.e.01.json")))
    assert rec["render"] == assets["m.walk.e.01"]["render"] and rec["render"]["model"] == "models/m.glb" and rec["render"]["frame"] == 1
    assert rec["render"]["light"] == "soft" and json.load(open(os.path.join(d, "out", "m.s.json")))["render"]["light"] == "flat"
    assert prax.lint(d, blocks, assets, specs)[0] == [] and prax.stale(d, blocks, assets) == {}
    prax.bake(d, {})  # the camera's frame for every view and frame: not cropped to each drawing, so one size for all
    assert {Image.open(os.path.join(d, "baked", a + ".png")).size for a in assets if a != "hero"} == {(32, 32)}
    assert json.load(open(os.path.join(d, "baked", "m.walk.n.sheet.json")))["anchor"] == [16, 26]  # the floor, from Blender
    open(model, "wb").write(b"glb two")
    assets["m.s"]["render"]["angle"] = 45
    assets["m.w"]["render"]["light"] = "studio"
    why = prax.stale(d, blocks, assets)
    assert why["m.s"] == why["m.w"] == "render settings changed" and why["m.walk.e.01"] == "model changed" and "hero" not in why, why
    os.remove(prax.out_png(d, "m.n"))
    json.dump(list(assets.values()), open(os.path.join(d, "assets.json"), "w"))
    prax.run(d, {"stale": "1"})  # renders are neither moved aside nor sent to Codex, missing or stale
    assert not os.path.exists(os.path.join(d, "log.tsv")) and os.path.exists(prax.out_png(d, "m.walk.e.01"))


def test_scene_repeats_a_floor_tile():
    d = project("## kind: k\nA.\n", [])
    tile = Image.new("RGB", (16, 16), (10, 10, 10))
    tile.putpixel((0, 0), (255, 0, 0))
    tile.save(os.path.join(d, "tile.png"))
    prax.scene(d, os.path.join(d, "s.png"), "40x20", "tile.png", tile=True)
    s = Image.open(os.path.join(d, "s.png")).convert("RGB")
    assert s.size == (40, 20) and s.getpixel((16, 16)) == s.getpixel((32, 0)) == (255, 0, 0) and s.getpixel((8, 8)) == (10, 10, 10)


def test_take_files_a_session_picture_like_run():
    d = project("## kind: s\nx\n", [{"id": "base", "kind": "s", "subject": "x"},
                                    {"id": "copy", "kind": "s", "subject": "x", "refs": [{"from": "base", "keep": "all"}]}])
    pic = os.path.join(d, "drawn.png")
    Image.new("RGBA", (4, 4)).save(pic)
    open(os.path.join(d, "not.png"), "w").write("jpeg really")
    try:
        prax.take(d, "base", os.path.join(d, "not.png"))
        assert False, "took a file that is not a PNG"
    except SystemExit:
        pass
    prax.take(d, "base", pic)
    blocks, _, assets, version = prax.load(d)
    rec = json.load(open(os.path.join(d, "out", "base.json")))
    assert rec["prompt"] == prax.prompt(blocks, assets["base"]) and rec["style"] == version and rec["by"] == "session"
    assert prax.stale(d, blocks, assets) == {}
    assets["base"]["subject"] = "y"
    assert prax.stale(d, blocks, assets) == {"base": "prompt changed"}


FAKE_CURL = r'''#!%s
# a stand-in for curl that answers like fal's queue; it logs each call's command line and whether a key came in
import json, os, sys
args, conf = sys.argv[1:], sys.stdin.read() if "-K" in sys.argv else ""
url, mode = args[-1], open(os.environ["FAKE_MODE"]).read()
call = {"url": url, "argv": args, "key": "Authorization: Key " in conf}
if "--data-binary" in args:
    import base64, io
    from PIL import Image
    sent = json.load(open(args[args.index("--data-binary") + 1][1:]))["image_url"].split(",", 1)[1]
    call["size"] = Image.open(io.BytesIO(base64.b64decode(sent))).size
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(call) + "\n")
base = "https://queue.fal.run/fal-ai/trellis-2/requests/r1"
if url.endswith("/fal-ai/trellis-2"):
    body, code = ({"detail": "User is locked. Reason: Exhausted balance."}, 403) if mode == "locked" else \
                 ({"request_id": "r1", "status_url": base + "/status", "response_url": base}, 200)
elif url.endswith("/status"):
    body, code = {"status": "IN_QUEUE" if mode == "queue" else "COMPLETED"}, 200
elif url == base:
    body, code = {"model_glb": {"url": "https://v3.fal.media/files/x.glb"}}, 200
else:
    open(args[args.index("-o") + 1], "wb").write(b"glTF fake model")
    body, code = "", 200
sys.stdout.write((json.dumps(body) if body else "") + "\n" + str(code))
'''


def test_lift_submits_once_keeps_the_key_secret_and_goes_stale_with_its_picture():
    import contextlib, io
    d = project("## kind: lift\nx\n", [{"id": "chest", "kind": "lift", "subject": "x"}])
    os.makedirs(os.path.join(d, "out"))
    Image.new("RGBA", (2048, 1024), (200, 100, 0, 255)).save(os.path.join(d, "out", "chest.png"))
    bin_, log, mode, secret = os.path.join(d, "bin"), os.path.join(d, "calls.log"), os.path.join(d, "mode"), "fal_SECRET-key-123"
    os.makedirs(bin_)
    open(os.path.join(bin_, "curl"), "w").write(FAKE_CURL % sys.executable)
    os.chmod(os.path.join(bin_, "curl"), 0o755)
    env = {k: os.environ.get(k) for k in ("PATH", "FAL_KEY", "FAKE_LOG", "FAKE_MODE")}
    os.environ.update(PATH=bin_ + os.pathsep + os.environ["PATH"], FAL_KEY=secret, FAKE_LOG=log, FAKE_MODE=mode)
    prax.FAL_POLL, said = 0, io.StringIO()

    def lift(m, **kw):
        open(mode, "w").write(m)
        if os.path.exists(log):
            os.remove(log)
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            try:
                prax.lift(d, "chest", **kw)
            except SystemExit as e:
                said.write(str(e))
                return str(e)
        return ""

    try:
        why = lift("locked")  # locked: one request, fal's words, the billing page, no model
        calls = [json.loads(l) for l in open(log)]
        assert len(calls) == 1 and "User is locked" in why and prax.FAL_BILLING in why, (calls, why)
        assert not os.path.exists(os.path.join(d, "models", "chest.glb"))
        why = lift("queue", timeout=0)  # still queued at the deadline: the request id to resume, one submit
        assert "--resume r1" in why and sum(c["url"].endswith("trellis-2") for c in map(json.loads, open(log))) == 1, why
        assert lift("ok", resume="r1") == ""  # resume only fetches
        calls = [json.loads(l) for l in open(log)]
        assert [c["url"].rsplit("/", 1)[-1] for c in calls] == ["status", "r1", "x.glb"], calls
        assert all(c["key"] for c in calls[:2]) and not calls[2]["key"]  # the key goes to fal, never to the file host
        assert lift("ok").startswith("lift: models/chest.glb is already") and not os.path.exists(log)  # no paying twice
        assert lift("ok", force=True) == ""
        calls = [json.loads(l) for l in open(log)]
        assert [c["url"].rsplit("/", 1)[-1] for c in calls] == ["trellis-2", "status", "r1", "x.glb"], calls
        assert calls[0]["size"] == [1024, 512], calls[0]  # the picture goes up at 1024 on its long side
        rec = json.load(open(os.path.join(d, "models", "chest.json")))
        assert rec["request_id"] == "r1" and rec["price_usd"] == 0.30 and rec["params"]["resolution"] == 1024
        assert open(os.path.join(d, "models", "chest.glb"), "rb").read() == b"glTF fake model"
        for root, _, files in os.walk(d):  # the key is nowhere: no file, no command line, no output
            for f in files:
                assert secret not in open(os.path.join(root, f), "rb").read().decode(errors="replace"), f
        assert secret not in said.getvalue()
        os.environ.pop("FAL_KEY")
        assert "FAL_KEY is not set" in lift("ok", force=True)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            prax.status(d)
        assert "models/chest.glb\tmodel\tok" in out.getvalue(), out.getvalue()
        Image.new("RGBA", (64, 64), (0, 100, 200, 255)).save(os.path.join(d, "out", "chest.png"))  # redrawn
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            prax.status(d)
        assert "models/chest.glb\tmodel\tstale (out/chest.png redrawn" in out.getvalue(), out.getvalue()
    finally:
        for k, v in env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def test_serve_stops_by_itself_after_minutes():
    # coldstart 3: a headless session waits for its background jobs, and a serve that never ends hangs it
    import threading, urllib.request
    d = project('## style\nA game.\n', [])
    t = threading.Thread(target=prax.serve, args=(d, 8797, 0.02), daemon=True)
    t.start()
    for _ in range(50):
        try:
            assert urllib.request.urlopen("http://127.0.0.1:8797/").status == 200
            break
        except OSError:
            t.join(0.05)
    t.join(10)
    assert not t.is_alive(), "serve --minutes did not stop"


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
