#!/usr/bin/env python3
"""Self-check for prax.py's local parts (no Codex calls):  uv run --with pillow test_prax.py"""
import glob, json, os, shutil, sys, tempfile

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
    ImageDraw.Draw(im).rectangle((90, 80, 99, 119), fill=(250, 40, 140, 150))  # half see-through, inside the crop: there
    ImageDraw.Draw(im).rectangle((100, 80, 109, 119), fill=(250, 40, 140, 90))  # and not there
    out = prax.bake_one(im, {"size": 20, "resample": "box", "palette": ["ff2d95", "000000"], "alpha": 110})
    assert out.size == (20, 8), out.size
    assert not any(out.getchannel("A").histogram()[1:255])
    assert [out.getpixel((x, 4))[3] for x in (2, 8, 9, 10, 11, 17)] == [255, 255, 255, 0, 0, 255]
    assert out.convert("RGB").getpixel((2, 4)) == (255, 45, 149)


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


def test_lint_refuses_ids_that_are_not_file_names():
    # an id names out/<id>.png: "../x" would be written outside out/, "a/b" had no folder to go to
    bad = ["../x", "/tmp/x", "..", "", "a/b", "a\\b", "a:b", "what?", "a\nb", "aux.lever", "CON", "com1.x", "COM\u00b9", "CONIN$", "x" * 191, "\u6708" * 64, 5]
    good = ["girl.cry", "bg.gate.night", "a..b", "console", "auxiliary.x", "com10", "x" * 190, "\u6708", "with space", "-x"]
    d = project("## kind: s\nx\n", [{"id": i, "kind": "s", "subject": "x"} for i in bad + good])
    listed = lambda d: {a["id"]: a for a in json.load(open(os.path.join(d, "assets.json")))}  # load itself stops at a slash
    err, _ = prax.lint(d, {"kind: s": "x"}, listed(d), {})
    assert [e.split(": the id ")[0] for e in err] == [str(i) for i in bad], err
    d = project("## kind: s\nx\n", [{"id": f"f{n}", "kind": "s", "subject": "x", "seq": q} for n, q in enumerate(("../walk", "a/b", "hero.walk"))])
    err, _ = prax.lint(d, {"kind: s": "x"}, listed(d), {})
    assert [e.split(" has ")[0] for e in err] == ["f0: its seq '../walk'", "f1: its seq 'a/b'"], err  # baked/<seq>.* too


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



def test_stale_sees_a_ref_swapped_for_another():
    # review: swapping base1 for an older, already drawn base2 (same role, keep and change) gives the same prompt,
    # and the refs a picture was drawn with were never compared: it stayed current
    d = project("## kind: s\nx\n", [{"id": "base1", "kind": "s", "subject": "x"}, {"id": "base2", "kind": "s", "subject": "x"},
                                     {"id": "copy", "kind": "s", "subject": "x", "refs": [{"from": "base1", "role": "r", "keep": "all"}]}])
    blocks, _, assets, version = prax.load(d)
    pic = os.path.join(d, "p.png")
    Image.new("RGB", (4, 4)).save(pic)
    for aid in ("base2", "base1", "copy"):
        prax.record(d, assets[aid], version, pic, prax.prompt(blocks, assets[aid]))
    assert prax.stale(d, blocks, assets) == {}
    assets["copy"]["refs"][0]["from"] = "base2"
    assert prax.stale(d, blocks, assets) == {"copy": "refs changed"}
    json.dump(list(assets.values()), open(os.path.join(d, "assets.json"), "w"))
    prax.verdict(d, "copy", "accept")
    assert prax.stale(d, *prax.load(d)[::2]) == {}  # accepted with base2


def test_stale_ignores_what_only_codex_is_told():
    # the other backends get the prompt without Codex's own instructions; neither drawing through them nor switching
    # a project over may make a picture stale
    d = project("## kind: s\nA card.\n", [{"id": "a", "kind": "s", "subject": "x"}, {"id": "b", "kind": "s", "subject": "x"}])
    blocks, _, assets, version = prax.load(d)
    pic, sent = os.path.join(d, "p.png"), prax.prompt(blocks, assets["b"], "openrouter")
    Image.new("RGB", (4, 4)).save(pic)
    assert prax.GEN not in sent and prax.TAIL not in sent and sent.startswith("A card."), sent
    prax.record(d, assets["a"], version, pic, prax.prompt(blocks, assets["a"]))  # drawn by Codex
    prax.record(d, assets["b"], version, pic, sent)
    assert prax.stale(d, blocks, assets) == {}
    assets["b"]["subject"] = "y"
    assert prax.stale(d, blocks, assets) == {"b": "prompt changed"}


def test_accepting_an_inherited_stale_holds_until_the_base_changes_again():
    # review: "accept as is" on a copy whose base is stale changed nothing: propagation marked it stale again
    d = project("## kind: s\nx\n", [{"id": "base", "kind": "s", "subject": "x"},
                                     {"id": "copy", "kind": "s", "subject": "x", "refs": [{"from": "base", "role": "r", "keep": "all"}]},
                                     {"id": "copy2", "kind": "s", "subject": "x", "refs": [{"from": "copy", "role": "r", "keep": "all"}]}])
    blocks, _, assets, version = prax.load(d)
    pic = os.path.join(d, "p.png")
    Image.new("RGB", (4, 4)).save(pic)
    for aid in ("base", "copy", "copy2"):
        prax.record(d, assets[aid], version, pic, prax.prompt(blocks, assets[aid]))
    edit = lambda subject: (assets["base"].update(subject=subject),
                            json.dump(list(assets.values()), open(os.path.join(d, "assets.json"), "w")))
    edit("y")
    assert prax.stale(d, blocks, assets) == {"base": "prompt changed", "copy": "drawn from stale base", "copy2": "drawn from stale copy"}
    prax.verdict(d, "copy", "accept")
    assert prax.stale(d, blocks, assets) == {"base": "prompt changed"}  # copy2 copies copy, which is current again
    edit("z")  # the base changes again: the acceptance was for the other base
    assert set(prax.stale(d, blocks, assets)) == {"base", "copy", "copy2"}
    prax.verdict(d, "copy", "accept")
    prax.record(d, assets["base"], version, pic, prax.prompt(blocks, assets["base"]))
    json.dump({**json.load(open(os.path.join(d, "out", "base.json"))), "drawn": "2999-01-01 00:00:00"},
              open(os.path.join(d, "out", "base.json"), "w"))  # redrawn after the acceptance
    assert prax.stale(d, blocks, assets) == {"copy": "redrawn since: base", "copy2": "drawn from stale copy"}
    # review: the acceptance must also end when the base's refs are swapped, or something further up changes
    assets = {"top": {"id": "top", "kind": "s", "subject": "x"}, "top2": {"id": "top2", "kind": "s", "subject": "x"}, **assets}
    assets["base"].update(subject="x", refs=[{"from": "top", "role": "r", "keep": "all"}])
    for aid in assets:
        prax.record(d, assets[aid], version, pic, prax.prompt(blocks, assets[aid]))
    edit("y")
    prax.verdict(d, "copy", "accept")
    assert prax.stale(d, blocks, assets) == {"base": "prompt changed"}
    assets["base"]["refs"][0]["from"] = "top2"  # same role and keep: the same prompt
    assert "copy" in prax.stale(d, blocks, assets)
    edit("y")
    prax.verdict(d, "copy", "accept")
    assert prax.stale(d, blocks, assets) == {"base": "prompt changed"}
    assets["top2"]["subject"] = "y"  # two up
    assert "copy" in prax.stale(d, blocks, assets)
    import time
    chain = [{"id": f"c{i}", "kind": "s", "subject": "x", "refs": [{"from": f"c{j}", "role": "r", "keep": "all"} for j in (i - 1, i - 2) if j >= 0]}
             for i in range(26)]  # review: each keeping its two before it made 300,000 visits; once each now
    t = time.time()
    prax.dep_state(d, blocks, {a["id"]: a for a in chain}, "c25", {})
    assert time.time() - t < 1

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



def two_frame_seq(ms=100):
    """A project with a sequence w of two drawn frames, baked."""
    d = project('## kind: c\nbake: {"size": 32, "align": false}\nA character.\n',
                [{"id": f"w{i}", "kind": "c", "subject": "x", "seq": "w", "ms": ms} for i in range(2)])
    os.makedirs(os.path.join(d, "out"))
    for i in range(2):
        im = Image.new("RGBA", (64, 64))
        ImageDraw.Draw(im).rectangle((20, 10 + 4 * i, 43, 60), fill=(200, 90 * i, 30, 255))
        im.save(os.path.join(d, "out", f"w{i}.png"))
    prax.bake(d, {})
    return d


def test_bake_redoes_a_sheet_when_its_frames_order_count_or_ms_change():
    # review: after reversing a sequence's frames in the manifest, every frame's picture was still fresh, so bake
    # skipped the sheet while export refused it and said "run bake"
    import contextlib, io
    d = two_frame_seq()
    entries = json.load(open(os.path.join(d, "assets.json")))
    sheet = lambda: [(f["id"], f["ms"]) for f in json.load(open(os.path.join(d, "baked", "w.sheet.json")))["frames"]]
    for change, want in ((lambda e: e.reverse(), [("w1", 100), ("w0", 100)]),
                         (lambda e: e[0].update(ms=250), [("w1", 250), ("w0", 100)]),
                         (lambda e: e.pop(), [("w1", 250)])):
        change(entries)
        json.dump(entries, open(os.path.join(d, "assets.json"), "w"))
        prax.bake(d, {})
        assert sheet() == want, (sheet(), want)
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        prax.export(d)
    assert "NOT BAKED" not in log.getvalue() and json.load(open(os.path.join(d, "export", "atlas.json")))["animations"] == {"w": ["w1"]}


def test_export_leaves_out_a_sequence_gone_from_the_manifest():
    # review: a sheet whose sequence was deleted from the manifest (or a direction turn no longer renders) was taken
    # for one of motion's and exported
    import contextlib, io
    d = two_frame_seq()
    prax.motion(d, "w", "w.red", swap="c85a1e:ff0000")
    json.dump([], open(os.path.join(d, "assets.json"), "w"))
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        prax.export(d)
    assert "w\tNOT IN THE MANIFEST" in log.getvalue(), log.getvalue()
    assert list(json.load(open(os.path.join(d, "export", "atlas.json")))["animations"]) == ["w.red"]
    assert json.load(open(os.path.join(d, "baked", "w.sheet.json")))["source"] == "manifest"


def test_motion_recolour_keeps_the_sequence_anchor_and_bob_squashes_about_it():
    # review: recolouring a sequence replaced its anchor (a render's floor point) with frame 0's drawing's bottom
    # centre, so the character jumped when the game switched to the recoloured one
    d = two_frame_seq()
    frames = [Image.open(os.path.join(d, "baked", f"w{i}.png")) for i in range(2)]
    prax.write_seq(d, "w", frames, [100, 100], ["w0", "w1"], [10, 25])  # as a render's ground point would be
    prax.motion(d, "w", "w.red", swap="c85a1e:ff0000")
    assert json.load(open(os.path.join(d, "baked", "w.red.sheet.json")))["anchor"] == [10, 25]
    prax.motion(d, "w", "w.bob", bob=0.2, frames=4)
    meta = json.load(open(os.path.join(d, "baked", "w.bob.sheet.json")))
    pad = (meta["frames"][0]["w"] - frames[0].width) // 2
    assert meta["anchor"] == [10 + pad, 25], (meta["anchor"], pad)
    sheet = Image.open(os.path.join(d, "baked", "w.bob.sheet.png"))
    tops = [sheet.crop((f["x"], 0, f["x"] + f["w"], f["h"])).getchannel("A").getbbox()[1] for f in meta["frames"]]
    assert tops[2] > tops[0], tops  # still squashes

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
    assert sum("w" in json.load(open(p))["animations"] for p in pages) == 1  # or all that is said of w above was never looked at
    os.remove(os.path.join(d, "out", "w1.png"))  # a frame rejected after the bake: its old sheet must not ship
    with contextlib.redirect_stdout(log):
        prax.export(d, maxside=128)
    assert "w\tNOT BAKED" in log.getvalue()
    assert not any("w0" in json.load(open(p))["frames"] for p in glob.glob(os.path.join(d, "export", "atlas*.json")))


def test_an_entry_has_bake_settings_of_its_own():
    # Neon: "bake:" belongs to a kind, so a car and a boombox were fitted into the same 56 px
    line = lambda kind, own, **kw: prax.bake_line({"kind: k": {"bake": kind}} if kind is not None else {}, {"a": {"id": "a", "kind": "k", "bake": own, **kw}}, "a")
    assert line({"size": 56, "alpha": 110}, {"size": 162}) == {"size": 162, "alpha": 110}
    assert line({"size": 56}, {"w": 82}) == {"w": 82} and line({"w": 56}, {"size": 82}) == {"size": 82} and line({"w": 9}, {"h": 8}) == {"h": 8}
    assert line({"palette": ["ff2d95"], "size": 8}, {"colors": 14}) == {"size": 8, "colors": 14}  # bake_one would take the palette
    assert line(None, {"h": 8}) == {"h": 8} and line({"h": 9}, {}) == {"h": 9}
    assert line({"h": 9}, {"crop": True}, render={"view": 0}) == {"h": 9, "crop": False, "align": False}  # a render stays whole

    entry = lambda aid, **kw: {"id": aid, "kind": "s", "subject": "x", **kw}
    assets = [entry("car"), entry("box"), entry("w1", seq="w"), entry("w2", seq="w"), {**entry("lone"), "kind": "bare"}]
    d = project('## kind: s\nbake: {"size": 32, "align": false}\nx\n\n## kind: bare\nx\n', assets)
    os.makedirs(os.path.join(d, "out"))
    for a in assets:
        Image.new("RGBA", (128, 64), "red").save(prax.out_png(d, a["id"]))
    size = lambda f: Image.open(os.path.join(d, "baked", f + ".png")).size

    def own(n, b):
        assets[n]["bake"] = b
        json.dump(assets, open(os.path.join(d, "assets.json"), "w"))
    assert quiet(prax.bake, d, {}) == "baked 4\n" and size("car") == (32, 16)
    assert "lone\tNOT BAKED (kind bare has no bake: line)" in quiet(prax.export, d)
    own(0, {"h": 40})  # this entry and nothing else, and everything knows before
    assert "car\tSTALE BAKE" in quiet(prax.export, d)
    assert quiet(prax.bake, d, {}) == "baked 1\n" and size("car") == (80, 40) and size("box") == (32, 16)
    own(4, {"h": 10})  # its kind has no line
    assert "lone\tNOT BAKED, left out" in quiet(prax.export, d)
    assert quiet(prax.bake, d, {}) == "baked 1\n" and size("lone") == (20, 10)
    own(3, {"size": 8})  # not frame 0: no effect, and lint says so
    assert quiet(prax.bake, d, {}) == "baked 0\n"
    blocks, specs, listed, _ = prax.load(d)
    assert [w for w in prax.lint(d, blocks, listed, specs)[1] if "bake" in w] == ['w2: its "bake" does nothing: that of frame 0, w1, counts for all of sequence w']
    own(2, {"size": 8})  # frame 0: all of them, and what they say agrees now
    assert quiet(prax.bake, d, {}) == "baked 2\n" and size("w1") == size("w2") == (8, 4) and size("w.sheet") == (16, 4)
    blocks, specs, listed, _ = prax.load(d)
    assert not [w for w in prax.lint(d, blocks, listed, specs)[1] if "bake" in w]


def test_an_entry_is_cropped_like_another():
    # Neon: the smashed bar had lost its stools, was cropped to what was left, and the counter jumped when it broke
    d = project('## kind: s\nbake: {"w": 50}\nx\n', [
        {"id": "bar", "kind": "s", "subject": "x", "bake": {"alpha": 100}},
        {"id": "bar.broken", "kind": "s", "subject": "x", "bake": {"crop": "bar", "anchor": [0.5, 0.5]}},
        {"id": "bar.ruin", "kind": "s", "subject": "x", "bake": {"crop": "bar.broken"}},  # through another one
        {"id": "f0", "kind": "s", "subject": "x", "seq": "fall", "bake": {"crop": "bar", "align": False}}, {"id": "f1", "kind": "s", "subject": "x", "seq": "fall"}])
    os.makedirs(os.path.join(d, "out"))
    clock = [os.path.getmtime(d) - 1000]

    def draw(aid, *parts, size=(200, 200)):
        im = Image.new("RGBA", size)
        for x0, y0, x1, y1, colour in parts:
            ImageDraw.Draw(im).rectangle((x0, y0, x1, y1), fill=colour)
        im.save(prax.out_png(d, aid))
        clock[0] += 1
        os.utime(prax.out_png(d, aid), (clock[0], clock[0]))
    counter, stools = (50, 60, 149, 99, "gray"), (60, 100, 139, 139, "white")

    def edit(aid, bake):
        path = os.path.join(d, "assets.json")
        json.dump([{**a, "bake": bake} if a["id"] == aid else a for a in json.load(open(path))], open(path, "w"))
    old = lambda: prax.bake_old(d, *prax.load(d)[1:3])
    size = lambda aid: Image.open(prax.baked_png(d, aid)).size
    grey = lambda aid: Image.open(prax.baked_png(d, aid)).convert("RGBA").getpixel((25, 10))
    draw("bar.broken", counter)
    draw("bar.ruin", (100, 120, 299, 199, "gray"), size=(400, 400))  # the counter, on a canvas twice as big
    draw("f0", counter), draw("f1", (50, 80, 149, 99, "gray"))
    said = quiet(prax.bake, d, {})
    assert "bar.broken\tnot baked: it takes its crop from another entry, but bar is not drawn yet, or was rejected" in said and "fall\tnot baked" in said and "baked 0" in said, said
    draw("bar", counter, stools)
    said = quiet(prax.bake, d, {})
    assert "baked 5" in said and "WARN" not in said, said
    assert [size(i) for i in ("bar", "bar.broken", "bar.ruin", "f0", "f1")] == [(50, 40)] * 5
    assert grey("bar") == grey("bar.broken") == grey("bar.ruin") == (128, 128, 128, 255) and Image.open(prax.baked_png(d, "bar.broken")).getpixel((25, 30))[3] == 0
    assert prax.anchor_of(d, *prax.load(d)[1:3], "bar.broken") == [25, 20]  # (100, 100) of its own drawing
    assert not any(old().values()) and "baked 0" in quiet(prax.bake, d, {})
    assert json.load(open(os.path.join(d, "baked", "bake.json")))["bar.ruin"]["crop"] == {"as": "bar", "alpha": 100}
    # redrawn: what is cropped like it is out of date, and says so
    later = os.path.getmtime(prax.baked_png(d, "f1")) + 5
    clock[0] = later
    draw("bar", counter, stools, (150, 60, 169, 99, "gray"))
    assert old()["bar.broken"] == "bake older than the drawing of bar, which it is cropped like" and old()["f1"] == old()["f0"] == old()["bar.broken"], old()
    assert "bar.broken\tSTALE BAKE: bake older than the drawing of bar" in quiet(prax.export, d)
    os.utime(prax.out_png(d, "bar"), (clock[0] - 500, clock[0] - 500))
    quiet(prax.bake, d, {"force": True})
    assert size("bar") == size("bar.broken") == (50, 33) and not any(old().values())
    edit("bar", {"alpha": 100, "crop": False})  # and when that one is cropped another way
    assert old()["bar.broken"] == "bake: line changed since the bake"
    quiet(prax.bake, d, {})
    assert size("bar.broken") == size("bar.ruin") == size("f1") == (50, 50) and not any(old().values())
    os.rename(prax.out_png(d, "bar"), os.path.join(d, "bar.png"))  # rejected
    assert old()["bar.broken"] == "it is cropped like bar, whose drawing was rejected or is gone"
    assert "bar.broken\tSTALE BAKE: it is cropped like bar, whose" in quiet(prax.export, d) and "not baked: it takes" in quiet(prax.bake, d, {})
    # a crop that cuts through a hole does not open it: the frames are filled whole, as a single picture is
    edit("bar", {"alpha": 100})
    draw("bar", (100, 60, 149, 99, "gray"))
    for aid in ("bar.broken", "f0", "f1"):
        draw(aid, counter, (80, 70, 120, 90, (128, 128, 128, 0)))
    edit("bar.broken", {"crop": "bar", "fill": "808080"}), edit("f0", {"crop": "bar", "fill": "808080", "align": False})
    quiet(prax.bake, d, {"force": True})
    assert [Image.open(prax.baked_png(d, i)).getchannel("A").getextrema()[0] for i in ("bar.broken", "f0", "f1")] == [255] * 3
    draw("bar", (199, 0, 199, 199, "gray"))  # its last column, on a canvas half as big: still inside
    assert prax.with_crop(d, {"crop": {"as": "bar"}}, (100, 100))["crop"] == (99, 0, 100, 100)
    # another shape of canvas cannot lie on it: said, and baked by its shares
    edit("bar", {"alpha": 100})
    draw("bar", (75, 30, 224, 69, "gray"), size=(300, 100))
    assert "bar.broken\tWARN 200x200, and bar, which it is cropped like, 300x100: not one shape" in quiet(prax.bake, d, {"force": True})
    # canvases of two sizes: the same pixels all the same, though the crop does not fall on whole pixels in both
    clock[0] -= 1000
    edit("bar", {})
    draw("bar", (40, 40, 140, 119, "gray"))
    draw("bar.broken", (20, 20, 70, 59, "gray"), size=(100, 100))
    for line in ({}, {"w": 101}, {"h": 33}, {"size": 77}):
        edit("bar", line), edit("bar.broken", {**line, "crop": "bar"})
        quiet(prax.bake, d, {"force": True})
        assert size("bar") == size("bar.broken"), (line, size("bar"), size("bar.broken"))
    # a sheet of motion's, made from it, goes out of date with the other too
    assert "4 frames" in quiet(prax.motion, d, "bar.broken", "rock", 0.1)
    assert "OUTDATED" not in quiet(prax.export, d)
    draw("bar", counter)
    assert "rock\tOUTDATED: bar, which bar.broken is cropped like, was redrawn or rejected" in quiet(prax.export, d)
    os.remove(os.path.join(d, "baked", "rock.sheet.json"))
    assert prax.users(d, *prax.load(d)[1:3], ["bar"]) == ["bar.broken uses bar", "f0 uses bar", "f1 uses bar"]
    edit("f1", {"crop": "bar"}), edit("f0", {})  # frame 0 goes too, so frame 1's own counts
    assert prax.users(d, *prax.load(d)[1:3], ["bar", "f0"]) == ["bar.broken uses bar", "f1 uses bar"]
    edit("f0", {"crop": "bar", "align": False})
    for line in ({"seamless": True, "size": 32}, {"size": 32, "shape": "bar"}):  # a tile stays square; an unknown key does nothing
        edit("bar", line), edit("bar.broken", {**line, "crop": "bar"})
        assert "Traceback" not in quiet(prax.bake, d, {"force": True}) and size("bar") == size("bar.broken"), line
    # its own frame's ratio is the other's
    edit("bar", {"ar": "1:1"})
    draw("bar", counter)
    edit("bar.broken", {"crop": "bar", "ar": "3:1"})
    quiet(prax.bake, d, {"force": True})
    assert size("bar") == size("bar.broken") == (50, 50)

    def lint(aid, bake):
        edit(aid, bake)
        blocks, specs, assets, _ = prax.load(d)
        err, warn = prax.lint(d, blocks, assets, specs)
        assert not err
        return [w for w in warn if w.startswith(aid + ":")]
    assert lint("bar", {}) == [] and lint("bar.broken", {"crop": "bar"}) == [] and lint("f0", {"crop": "bar"}) == []
    but = "bar.broken: it takes its crop from another entry, but "
    assert lint("bar.broken", {"crop": {}}) and old()  # no setting at all: told, and the rest goes on
    assert lint("bar.broken", {"crop": "pub"}) == [but + "there is no entry 'pub'"]
    assert "bar.broken\tnot baked: it takes its crop from another entry, but there is no entry 'pub'" in quiet(prax.bake, d, {"force": True})
    assert lint("bar.broken", {"crop": "bar.broken"}) == [but + "the crops go round in a circle: bar.broken -> bar.broken"]
    assert lint("bar.broken", {"crop": "bar.ruin"}) == [but + "the crops go round in a circle: bar.broken -> bar.ruin -> bar.broken"]
    assert lint("bar.broken", {"crop": "f1"})[0].startswith(but + "f1 is a frame of fall")
    assert lint("bar.broken", {"crop": "bar", "size": 40}) == ['bar.broken: cropped like bar, but scaled by {"size": 40}, not {"w": 50}: the two will not fit on each other']


def test_lint_names_what_bake_would_not_understand():
    good = {"size": 56, "w": 1.5, "h": 8, "crop": False, "seamless": True, "glow": True, "align": False, "ar": "2.5:3.5", "resample": "lanczos",
            "palette": ["ff2d95", "#101014"], "colors": 14, "alpha": 0, "anchor": [0.5, 1], "fill": "#cfcfcf"}
    assert set(good) == set(prax.BAKE) and prax.bake_slips(good) == []
    bad = {"size": "56", "w": 0, "h": True, "crop": 0, "seamless": "yes", "glow": 1, "align": None, "ar": 0.7, "resample": "bilinear",
           "palette": "ff2d95", "colors": 1.5, "alpha": 256, "anchor": [627, 690], "fill": "grey"}
    assert set(bad) == set(prax.BAKE) and len(prax.bake_slips(bad)) == len(bad), prax.bake_slips(bad)
    d = project('## kind: s\nbake: {"sise": 32}\nx\n', [{"id": "a", "kind": "s", "subject": "x", "bake": {"pivot": [0.5, 0.5], "size": "56"}}])
    blocks, specs, assets, _ = prax.load(d)
    err, warn = prax.lint(d, blocks, assets, specs)
    assert not err and len(warn) == 3, (err, warn)
    assert warn[0].startswith("a: bake has no 'pivot'; it knows size, ") and warn[1] == "a: its bake 'size' is \"56\", not a number of pixels, 1 or more" and "kind s: bake has no 'sise'" in warn[2], warn
    for line, said in ((64, ["kind s: its bake: is 64, not settings like {\"size\": 64}"]), (None, [])):  # run goes on: it draws, it does not bake
        assert prax.lint(d, blocks, {"b": {"id": "b", "kind": "s", "subject": "x"}}, {"kind: s": {"bake": line}}) == ([], said)
    json.dump([{"id": "a", "kind": "s", "subject": "x", "bake": 56}], open(os.path.join(d, "assets.json"), "w"))
    assert "a: \"bake\" is not settings" in quiet(prax.bake, d, {})


def test_an_anchor_is_a_point_of_the_drawing_wherever_the_crop_falls():
    # Neon: seen from above and turned by code, a character needs the middle of its head; the crowbar moved the box in every frame
    entry = lambda aid, **kw: {"id": aid, "kind": "c", "subject": "x", **kw}
    d = project('## kind: c\nbake: {"size": 40, "resample": "box", "align": false, "anchor": [0.5, 0.4]}\nx\n',
                [entry("still"), entry("wide", bake={"ar": "1:1", "anchor": [0.25, 0.4]}), entry("s1", seq="s"), entry("s2", seq="s"),
                 entry("plain", kind="p"), entry("out", bake={"anchor": [0, 0.4]})])
    open(os.path.join(d, "style.md"), "a").write('\n## kind: p\nbake: {"size": 40}\nx\n')
    os.makedirs(os.path.join(d, "out"))

    def draw(aid, *bar):  # a body of 40x40 round (100, 80) of 200x200, its head a blue dot on that point, and a weapon
        im = Image.new("RGBA", (200, 200))
        ImageDraw.Draw(im).rectangle((80, 60, 119, 99), fill="red")
        ImageDraw.Draw(im).rectangle(bar, fill="red")
        ImageDraw.Draw(im).rectangle((95, 75, 104, 84), fill="blue")
        im.save(prax.out_png(d, aid))
    for aid in ("still", "s1", "plain", "out"):
        draw(aid, 120, 70, 159, 79)  # to the right: the box is 80..160 x 60..100
    draw("s2", 40, 70, 79, 79)  # and to the left
    draw("wide", 40, 60, 119, 99)  # 80 x 40, cut to its middle: 60..100
    quiet(prax.bake, d, {})
    quiet(prax.export, d)
    frames = json.load(open(os.path.join(d, "export", "atlas.json")))["frames"]
    assert frames["still"]["pivot"] == frames["still"]["anchor"] == {"x": 0.25, "y": 0.5} and "duration" not in frames["still"], frames["still"]
    assert frames["wide"]["pivot"] == {"x": -0.25, "y": 0.5}, frames["wide"]  # 50 lies left of what is kept
    assert frames["out"]["pivot"] == {"x": -1.0, "y": 0.5} and "pivot" not in frames["plain"] and "anchor" not in frames["plain"]
    meta = json.load(open(os.path.join(d, "baked", "s.sheet.json")))  # 40..160 x 60..100 -> 40 x 13
    assert meta["size"] == [80, 13] and meta["anchor"] == [20, 6], meta
    assert frames["s1"]["pivot"] == frames["s2"]["pivot"] == {"x": 0.5, "y": round(6 / 13, 4)}

    def head(item):  # where scene puts the blue dot
        quiet(prax.scene, d, os.path.join(d, "shot.png"), "200x100", puts=[f"{item}:100:50:{Image.open(prax.baked_png(d, item)).height}"])
        r, _, b = Image.open(os.path.join(d, "shot.png")).split()
        x0, y0, x1, y1 = ImageChops.subtract(b, r).point(lambda v: 255 if v > 125 else 0).getbbox()
        return abs((x0 + x1) / 2 - 100) <= 1 and abs((y0 + y1) / 2 - 50) <= 1
    assert head("still") and head("s1") and head("s2") and not head("plain")
    # what motion makes of them turns about the same point
    for src, name in (("still", "still.red"), ("s1", "s1.red"), ("s", "s.red")):
        quiet(prax.motion, d, src, name, swap="0000ff:00ff00")
    at = lambda name: json.load(open(os.path.join(d, "baked", name + ".sheet.json")))["anchor"]
    assert at("still.red") == [10, 10] and at("s1.red") == at("s.red") == [20, 6]
    quiet(prax.motion, d, "still", "breath", bob=0.1)
    assert at("breath") == [12, 10]  # with the margin bob adds


def test_an_atlas_of_several_pages_has_a_list_for_phaser():
    # Neon: load.multiatlas wants one JSON with "textures"; it read a page's, ended with 0 frames and said nothing
    ids = [f"p{i}" for i in range(5)] + ["w1", "w2"]
    d = project('## kind: k\nbake: {"size": 40, "align": false}\nx\n', [{"id": i, "kind": "k", "subject": "x", **({"seq": "w"} if i[0] == "w" else {})} for i in ids])
    os.makedirs(os.path.join(d, "out"))
    for n, i in enumerate(ids):
        Image.new("RGBA", (40, 40), (30 * n, 200, 90, 255)).save(prax.out_png(d, i))
    quiet(prax.bake, d, {})
    there = os.path.join(d, "game")
    read = lambda f: json.load(open(os.path.join(there, f)))
    os.makedirs(there)
    Image.new("RGB", (3, 3)).save(os.path.join(there, "atlas.png"))  # the game's own: no page of ours has this name now
    for _ in range(2):  # the second one clears the first away, and only that
        said = quiet(prax.export, d, there, 100)
        assert "atlas.json\tall 2 pages" in said and Image.open(os.path.join(there, "atlas.png")).size == (3, 3), said
    many, pages = read("atlas.json"), [read("atlas-0.json"), read("atlas-1.json")]
    assert [t["image"] for t in many["textures"]] == [p["meta"]["image"] for p in pages] and "textures" not in pages[0]
    for t, p in zip(many["textures"], pages):
        assert {f["filename"]: {k: v for k, v in f.items() if k != "filename"} for f in t["frames"]} == p["frames"] != {}
    assert many["textures"][0]["animations"] == {"w": ["w1", "w2"]} and "animations" not in many["textures"][1]
    assert "atlas.png" in quiet(prax.export, d, there) and os.path.exists(os.path.join(there, "atlas-0.json"))  # one page would replace it
    os.remove(os.path.join(there, "atlas.png"))
    quiet(prax.export, d, there)
    assert sorted(os.listdir(there)) == ["atlas.json", "atlas.png"] and "textures" not in read("atlas.json")


def test_export_reduces_the_atlas_to_a_palette_when_asked():
    # Neon's ink set: 4.7 MB of black, white and grey in full colour, 0.5 MB in 256 colours
    from PIL import ImageFilter
    d = project('## kind: s\nbake: {"crop": false}\nx\n', [{"id": i, "kind": "s", "subject": "x"} for i in "ab"])
    os.makedirs(os.path.join(d, "out"))
    for i, ink in (("a", (20, 20, 20)), ("b", (216, 30, 20))):
        im, a = Image.effect_noise((200, 200), 12).convert("RGB"), Image.new("L", (200, 200))
        ImageDraw.Draw(im).ellipse((40, 40, 160, 160), outline=ink, width=12)
        ImageDraw.Draw(a).ellipse((40, 40, 160, 160), fill=255)
        im.putalpha(a.filter(ImageFilter.GaussianBlur(2)))  # soft edges
        im.save(prax.out_png(d, i))
    quiet(prax.bake, d, {})
    page, side = (os.path.join(d, "export", "atlas" + end) for end in (".png", ".json"))
    assert "colours" not in quiet(prax.export, d)
    full, text, weight = Image.open(page), open(side).read(), os.path.getsize(page)
    full.load()
    assert "at most 256 colours a page" in quiet(prax.export, d, colors=256)
    few = Image.open(page)
    assert few.mode == "P" and len(few.convert("RGBA").getcolors(1 << 20)) <= 256 and open(side).read() == text
    assert os.path.getsize(page) < weight / 2, (os.path.getsize(page), weight)
    few, on = few.convert("RGBA"), lambda im: Image.alpha_composite(Image.new("RGBA", im.size, (16, 16, 24, 255)), im).convert("RGB")
    assert few.size == full.size and max(hi for _, hi in ImageChops.difference(on(full), on(few)).getextrema()) < 40
    assert len(set(few.getchannel("A").tobytes())) > 4  # soft edges, not all or nothing
    quiet(prax.export, d)
    assert Image.open(page).mode == "RGBA" and os.path.getsize(page) == weight
    # few colours are kept as they are, and what is clear stays clear
    two = Image.new("RGBA", (20, 20), "#000000")
    two.paste("#1f0000", (10, 0, 20, 20))
    assert prax.reduced(two, 2).mode == "P" and prax.reduced(two, 2).convert("RGBA").tobytes() == two.tobytes()
    two.paste(Image.merge("RGBA", [Image.linear_gradient("L")] * 3 + [Image.new("L", (256, 256))]).resize((20, 10)), (0, 0))  # what bake puts under alpha 0
    assert sorted(prax.reduced(two, 3).convert("RGBA").getcolors()) == [(100, (0, 0, 0, 255)), (100, (31, 0, 0, 255)), (200, (0, 0, 0, 0))]
    spot = Image.new("RGBA", (100, 100))  # the clear pixels do not count: red stays, whatever stands first
    spot.paste((255, 0, 0, 255), (40, 40, 60, 60))
    spot.putpixel((50, 30), (0, 0, 0, 1))
    assert prax.reduced(spot, 2).convert("RGBA").getpixel((50, 50))[3] > 250 and prax.reduced(Image.new("RGBA", (4, 4)), 256).convert("RGBA").getextrema()[3] == (0, 0)
    many = Image.merge("RGBA", [Image.linear_gradient("L"), Image.linear_gradient("L").rotate(90), Image.new("L", (256, 256), 7), Image.new("L", (256, 256), 30)])
    many.paste((0, 0, 0, 0), (100, 100, 140, 140))
    for n in (2, 16, 256):
        out = prax.reduced(many, n)
        assert len(out.convert("RGBA").getcolors()) <= n
        with tempfile.TemporaryFile() as f:
            out.save(f, "PNG", optimize=True)
            back = Image.open(f).convert("RGBA").getchannel("A")
        assert back.crop((100, 100, 140, 140)).getextrema() == (0, 0) and back.getpixel((5, 5)) > 20, n
    for bad in ("1", "257", "many"):
        try:
            prax.command_line(["export", d, "--colors", bad])
        except SystemExit as e:
            assert "takes a whole number" in str(e), e
        else:
            assert False, bad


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


def test_explore_drops_a_subject_and_keeps_its_pictures():
    # Night Orchard, Tock: a subject could only be taken out by editing assets.json by hand
    import subprocess
    d = explored()
    path, read = os.path.join(d, "assets.json"), lambda f: open(os.path.join(d, f), "rb").read()
    pic = read("out/pix.coin.png")
    for ext in ("png", "json"):
        os.remove(os.path.join(d, "out", "wash.coin." + ext))  # one not drawn
    os.makedirs(os.path.join(d, "_rejected"))
    open(os.path.join(d, "_rejected", "ink.coin.dropped.png"), "w").write("an earlier one")
    entries = json.load(open(path))

    def refused(names, *words):
        before, there = json.load(open(path)), sorted(os.listdir(os.path.join(d, "out")))
        try:
            prax.drop(d, names)
        except SystemExit as e:
            assert all(w in str(e) for w in words), e
        else:
            assert False, "not refused"
        assert json.load(open(path)) == before and sorted(os.listdir(os.path.join(d, "out"))) == there  # nothing half done

    refused(["coin", "sword"], "'sword'", "hero, coin")
    for ref in ("pix.coin", "out/pix.coin.png", "./out/../out/pix.coin.png"):  # by id or by path, it is the same picture
        json.dump(entries + [{"id": "icon", "kind": "probe", "subject": "x", "refs": [{"from": ref}]}], open(path, "w"))
        refused(["coin"], "icon uses " + ref)
    os.makedirs(os.path.join(d, "out", "raw"))  # the original of one that was cut out would move away too
    shutil.copy(prax.out_png(d, "pix.coin"), prax.raw_png(d, "pix.coin"))
    json.dump(entries + [{"id": "icon", "kind": "probe", "subject": "x", "refs": [{"from": "out/raw/pix.coin.png"}]}], open(path, "w"))
    refused(["coin"], "icon uses out/raw/pix.coin.png")
    shutil.rmtree(os.path.join(d, "out", "raw"))
    os.link(prax.out_png(d, "pix.coin"), os.path.join(d, "twin.png"))  # one file under two names, as Crow.png and crow.png on macOS
    json.dump(entries + [{"id": "icon", "kind": "probe", "subject": "x", "refs": [{"from": "twin.png"}]}], open(path, "w"))
    refused(["coin"], "icon uses twin.png")
    json.dump(entries, open(path, "w"))
    real = prax.json.dump
    prax.json.dump = lambda o, f, **kw: f.write("[") and (_ for _ in ()).throw(OSError("disk full"))
    try:
        prax.drop(d, ["coin"])
        assert False
    except OSError:
        pass
    finally:
        prax.json.dump = real
    assert json.load(open(path)) == entries and not os.path.exists(path + ".part")
    assert os.path.exists(prax.out_png(d, "pix.coin"))  # a full disk costs neither the manifest nor a picture
    open(os.path.join(d, "mine.png"), "w").write("mine")
    json.dump(entries + [{"id": "../mine", "kind": "probe", "look": "pp", "subject": "x"}], open(path, "w"))
    refused(["mine"], "outside its folder")  # nothing outside out/ is moved
    assert os.path.exists(os.path.join(d, "mine.png"))
    os.link(prax.out_png(d, "pix.coin"), prax.out_png(d, "pix.Coin2"))  # two entries, one file: pix.Coin and pix.coin on macOS
    json.dump(entries + [{"id": "pix.Coin2", "kind": "probe", "look": "pix", "subject": "x"}], open(path, "w"))
    refused(["coin"], "pix.Coin2 uses pix.Coin2")
    os.remove(prax.out_png(d, "pix.Coin2"))
    json.dump(entries, open(path, "w"))
    real, calls = prax.put_aside, []

    def second_fails(proj, aid, slug):
        calls.append(aid)
        if len(calls) == 2:
            raise PermissionError("no room")
        return real(proj, aid, slug)
    prax.put_aside = second_fails
    try:
        refused(["hero"], "nothing dropped", "no room")  # one was moved already: it goes back, with its json
    finally:
        prax.put_aside = real
    assert len(calls) == 2 and json.load(open(path)) == entries
    move = prax.os.replace

    def json_stays(src, dst):  # review of 0.2.0: the picture had moved, its json could not: a pair half gone
        if dst.endswith("pix.hero.dropped.json"):
            raise PermissionError("no room")
        move(src, dst)
    prax.os.replace = json_stays
    try:
        refused(["hero"], "nothing dropped", "no room")
    finally:
        prax.os.replace = move
    assert not any("hero" in f for f in os.listdir(os.path.join(d, "_rejected")))
    entries[1]["refs"] = [{"from": "pix.coin"}]  # between two that both go: no reason to refuse
    json.dump(entries, open(path, "w"))
    prax.drop(d, ["coin"])
    assert list(prax.load(d)[2]) == ["ink.hero", "pix.hero", "wash.hero"]
    assert sorted(os.listdir(os.path.join(d, "out"))) == [f"{lk}.hero.{e}" for lk in ("ink", "pix", "wash") for e in ("json", "png")]
    assert read("_rejected/pix.coin.dropped.png") == pic and os.path.exists(os.path.join(d, "_rejected", "pix.coin.dropped.json"))
    assert read("_rejected/ink.coin.dropped.png") == b"an earlier one" and os.path.exists(os.path.join(d, "_rejected", "ink.coin.dropped2.png"))
    prax.explore(d)
    assert list(prax.load(d)[2]) == ["ink.hero", "pix.hero", "wash.hero"]  # it does not come back
    run = lambda *a: subprocess.run([sys.executable, prax.__file__, "explore", d, *a], capture_output=True, text=True)
    p = run("--drop", "hero", "--subject", "bell=a bell")
    assert p.returncode and "--drop goes alone" in p.stderr and len(prax.load(d)[2]) == 3, p
    before = json.load(open(path))
    for slip in ("hero=", "=a hero", "hero"):  # an empty text would have replaced every hero's description
        p = run("--subject", slip)
        assert p.returncode and "NAME=" in p.stderr and json.load(open(path)) == before, p
    assert run("--drop", "hero").returncode == 0 and prax.load(d)[2] == {}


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


def test_narrow_takes_one_thing_before_a_scene():
    # Night Orchard: the crow's style reference was the wide field, which holds crows and ghouls itself
    import contextlib, io
    style = ('## style\nA game.\n\n## kind: probe\nspec: {"ar": "1:1"}\nSquare format 1:1.\n\n## kind: wide\nspec: {"ar": "16:9"}\n'
             'Landscape format 16:9.\n\n## kind: cutout\nspec: {"ar": "3:1", "alpha": true}\nLandscape format 3:1.\n\n'
             '## kind: free\nAny format.\n\n## look: toon\nToon.\n')

    def narrowed(*subjects):  # (name, kind, size of the picture)
        d = project(style, [{"id": f"toon.{n}", "kind": k, "look": "toon", "subject": n} for n, k, _ in subjects])
        os.makedirs(os.path.join(d, "out"))
        for n, _, size in subjects:
            Image.new("RGB", size).save(prax.out_png(d, f"toon.{n}"))
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            prax.narrow(d, ["toon"], os.path.join(d, "pack"))
        refs = {a["id"]: [r["from"][len("anchors/toon."):-4] for r in a.get("refs", [])] for a in prax.load(os.path.join(d, "pack"))[2].values()}
        return refs, said.getvalue()

    refs, said = narrowed(("ghoul", "probe", (64, 64)), ("crow", "probe", (64, 64)), ("field", "wide", (64, 36)), ("brute", "probe", (64, 64)))
    assert refs == {"ghoul": ["crow"], "crow": ["brute"], "field": ["brute"], "brute": ["ghoul"]}, refs
    assert "crow\tref anchors/toon.brute.png\n" in said and "a scene" not in said, said  # every choice is shown
    refs, said = narrowed(("crow", "probe", (64, 64)), ("field", "wide", (64, 36)))
    assert refs == {"crow": ["field"], "field": ["crow"]} and "crow\tref anchors/toon.field.png\ta scene" in said, (refs, said)
    refs, _ = narrowed(("a", "free", (64, 64)), ("b", "free", (64, 36)), ("c", "free", (36, 64)), ("d", "free", (48, 64)))
    assert refs == {"a": ["d"], "b": ["d"], "c": ["d"], "d": ["a"]}, refs  # no "ar": the picture's shape; a phone screen is tall
    refs, _ = narrowed(("a", "probe", (64, 64)), ("ledge", "cutout", (96, 32)), ("b", "probe", (64, 64)))
    assert refs["a"] == ["ledge"], refs  # cut out: wide, but one thing
    refs, said = narrowed(("a", "probe", (64, 64)))
    assert refs == {"a": []} and "another anchor" not in said, (refs, said)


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


def test_turn_again_keeps_a_longer_name_and_finds_the_model_in_the_project():
    import contextlib, io
    # review: turning "m" again also deleted "m.big"'s entries (a prefix match), and models/m.glb (as lift prints it)
    # only worked when the current folder was the project
    d = project('## kind: k\nA render.\n', [])
    os.makedirs(os.path.join(d, "models"))
    open(os.path.join(d, "models", "m.glb"), "wb").write(b"glb")
    here = os.getcwd()
    os.environ["BLENDER"] = fake_blender(d, 2)
    try:
        os.chdir(tempfile.mkdtemp())  # anywhere but the project
        prax.turn(d, "models/m.glb", "m", "k", views=4)
        prax.turn(d, "models/m.glb", "m.big", "k", views=4, size=1024)
        prax.turn(d, "models/m.glb", "m", "k", views=2)  # again, fewer views: all of its own go, m.big's stay
        ids = list(prax.load(d)[2])
        assert ids == ["m.big.s", "m.big.w", "m.big.n", "m.big.e", "m.s", "m.n"], ids
        assert prax.load(d)[2]["m.s"]["render"]["model"] == "models/m.glb"
        open(os.path.join(d, "models", "m2.glb"), "wb").write(b"glb 2")
        prax.turn(d, os.path.join(d, "models", "m2.glb"), "m", "k", views=2)  # another model, same name: replaces
        assets = prax.load(d)[2]
        assert list(assets)[-2:] == ["m.s", "m.n"] and len(assets) == 6 and assets["m.s"]["render"]["model"] == "models/m2.glb"
        entries = json.load(open(os.path.join(d, "assets.json")))  # broken renders are nobody's, and break nothing
        entries += [{"id": "m.w", "kind": "k", "subject": "x", "render": {"action": None, "views": "x"}},
                    {"id": "m.e", "kind": "k", "subject": "x", "render": {"action": None, "views": 4, "view": 3}}]
        json.dump(entries, open(os.path.join(d, "assets.json"), "w"))
        os.environ["BLENDER"] = os.path.join(d, "no-blender")  # what stops below stops before Blender runs
        for model, name, want in (("models/m.glb", "m", "not from this turn: m.e, m.w"), ("models/gone.glb", "g", "no model at"),
                                  (os.path.join(d, "gone.glb"), "g", "no model at")):
            try:
                prax.turn(d, model, name, "k", views=4)
                assert False, (model, name)
            except SystemExit as e:
                assert want in str(e) and str(e).count("gone.glb") <= 2, e
        try:
            prax.turn(d, os.path.join(d, "gone.glb"), "g", "k")
        except SystemExit as e:
            assert str(e) == "turn: no model at " + os.path.join(d, "gone.glb"), e  # absolute: named once
        os.makedirs("models")
        open(os.path.join("models", "m.glb"), "wb").write(b"another file")  # here and in the project: says which
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                prax.turn(d, "models/m.glb", "m", "k", views=4)
            except SystemExit:
                pass
        assert f"turn: using {os.path.join(os.path.abspath(d), 'models', 'm.glb')} (in the project), not " in out.getvalue(), out.getvalue()
    finally:
        os.chdir(here)
        del os.environ["BLENDER"]


def test_a_render_rejected_says_turn_again_and_accept_holds():
    # review: a render rejected in serve never came back and nothing said so; "accept as is" did nothing for a render
    import contextlib, io
    d = project('## kind: k\nA render.\n', [])
    os.makedirs(os.path.join(d, "models"))
    model = os.path.join(d, "models", "m.glb")
    open(model, "wb").write(b"glb one")
    os.environ["BLENDER"] = fake_blender(d, 2)
    try:
        prax.turn(d, model, "m", "k", views=2)
    finally:
        del os.environ["BLENDER"]
    prax.verdict(d, "m.n", "reject", "too dark")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        prax.status(d)
        prax.run(d, {})
    assert "m.n\tk\t- (rendered: run turn again)" in out.getvalue() and "m.n\tnot rendered: run turn again" in out.getvalue(), out.getvalue()
    assert "m.s\tk\tok" in out.getvalue() and not os.path.exists(os.path.join(d, "log.tsv"))  # nothing sent to Codex
    blocks, _, assets, _ = prax.load(d)
    open(model, "wb").write(b"glb two")
    entries = json.load(open(os.path.join(d, "assets.json")))
    entries[0]["render"]["exposure"] = 1
    json.dump(entries, open(os.path.join(d, "assets.json"), "w"))
    blocks, _, assets, _ = prax.load(d)
    assert prax.stale(d, blocks, assets) == {"m.s": "render settings changed"}
    prax.verdict(d, "m.s", "accept")
    assert prax.stale(d, blocks, assets) == {}  # accepted with this camera and this model
    open(model, "wb").write(b"glb three")
    assert prax.stale(d, blocks, assets) == {"m.s": "model changed"}  # and only those



def test_accepting_a_copy_of_a_render_ends_when_its_model_changes():
    # review: the accepted state of a rendered ref held its camera but not its model file, so a new model left the copy current
    d = project('## kind: k\nA render.\n', [])
    os.makedirs(os.path.join(d, "models"))
    model = os.path.join(d, "models", "m.glb")
    open(model, "wb").write(b"glb one")
    os.environ["BLENDER"] = fake_blender(d, 2)
    try:
        prax.turn(d, model, "m", "k", views=1)
    finally:
        del os.environ["BLENDER"]
    entries = json.load(open(os.path.join(d, "assets.json"))) + [
        {"id": "copy", "kind": "k", "subject": "x", "refs": [{"from": "m.s", "role": "r", "keep": "all"}]}]
    json.dump(entries, open(os.path.join(d, "assets.json"), "w"))
    blocks, _, assets, version = prax.load(d)
    prax.record(d, assets["copy"], version, prax.out_png(d, "m.s"), prax.prompt(blocks, assets["copy"]))
    entries[-1]["subject"] = "y"
    json.dump(entries, open(os.path.join(d, "assets.json"), "w"))
    prax.verdict(d, "copy", "accept")
    blocks, _, assets, _ = prax.load(d)
    assert prax.stale(d, blocks, assets) == {}
    open(model, "wb").write(b"glb two")
    assert prax.stale(d, blocks, assets) == {"m.s": "model changed", "copy": "drawn from stale m.s"}

def test_turn_world_gets_nodes_before_blender_5():
    # review: a new world has no node tree before Blender 5.0 (use_nodes, deprecated in 5.0, makes one): turn.py
    # crashed there. The function runs here against a stand-in for bpy, as Blender 4.x and 5.x make worlds.
    import ast, types
    src = open(os.path.join(os.path.dirname(prax.__file__), "turn.py")).read()
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "ambient_world")

    class World:
        def __init__(self, nodes):
            self.node_tree, self.set = (self.tree() if nodes else None), []

        def tree(self):
            return types.SimpleNamespace(nodes={"Background": types.SimpleNamespace(inputs={"Color": types.SimpleNamespace(default_value=None)})})

        def __setattr__(self, k, v):
            if k == "use_nodes":
                self.set.append(v)
                if v and self.node_tree is None:
                    self.node_tree = self.tree()
            object.__setattr__(self, k, v)

    for nodes, sets in ((False, [True]), (True, [])):  # 4.x: needs use_nodes; 5.x: has nodes, never touches it
        made = World(nodes)
        space = {"bpy": types.SimpleNamespace(data=types.SimpleNamespace(worlds=types.SimpleNamespace(new=lambda name: made)))}
        exec(compile(ast.Module([fn], []), "turn.py", "exec"), space)
        w = space["ambient_world"](0.5)
        assert w.node_tree.nodes["Background"].inputs["Color"].default_value == (0.5, 0.5, 0.5, 1) and w.set == sets



def test_turn_plays_shape_key_actions_and_rests_what_an_action_does_not_drive():
    # review: a glb animated by morph targets keeps its actions on the mesh's shape keys, not on an object: turn.py never
    # switched them, so --action Small and --action Stretch rendered the same. Checked for real in Blender 5.3; here the
    # part of turn.py that picks what to play runs against a stand-in for bpy.
    import types
    src = open(os.path.join(os.path.dirname(prax.__file__), "turn.py")).read()
    part = src[src.index("# what an action can drive"):src.index("\ndef span(")]
    N = types.SimpleNamespace

    class AD:
        def __init__(self, owner, action):
            self.owner, self.action, self.action_slot, self.nla_tracks = owner, action, None, [N(mute=False, strips=[])]

        @property
        def action_suitable_slots(self):
            return [s for s in self.action.slots if s.target_id_type == self.owner.id_type]

    class Matrix(list):
        def copy(self):
            return Matrix(self)

    act = lambda kind, name: N(name=name, slots=[N(target_id_type=kind, identifier=kind[:2] + m) for m in ("Other", "Cube")])
    small, stretch, hop = act("KEY", "Small"), act("KEY", "Stretch"), act("OBJECT", "Hop")
    # review: a Key is named like Key.001, its slot after the mesh object (KECube), and not the action's first
    key = N(id_type="KEY", name="Key.001", key_blocks=[N(value=1.0), N(value=0.0)], as_pointer=lambda: 1)
    key.animation_data = AD(key, small)
    cube = N(id_type="OBJECT", type="MESH", name="Cube", data=N(shape_keys=key), pose=None, matrix_basis=Matrix([0]))
    cube.animation_data = AD(cube, hop)
    # review: another mesh with a morph action of its own (slot KEFace only) must not play Cube's, nor Cube its
    grow = N(name="Grow", slots=[N(target_id_type="KEY", identifier="KEFace")])
    face_key = N(id_type="KEY", name="Key.002", key_blocks=[N(value=1.0), N(value=0.0)], as_pointer=lambda: 2)
    face_key.animation_data = AD(face_key, None)
    face = N(id_type="OBJECT", type="MESH", name="Face", data=N(shape_keys=face_key), pose=None, animation_data=None)
    space = {"sc": N(objects=[cube, face]), "bpy": N(data=N(actions=[small, stretch, hop, grow]))}
    exec(compile(part, "turn.py", "exec"), space)
    assert space["animated"] == [cube, key, face_key]
    space["use"](None)
    space["still"] = [space["pose_of"](o) for o in space["animated"]]
    cube.matrix_basis = Matrix([5])  # where the last frame looked at left it
    key.key_blocks[1].value = 0.9  # review of 0.2.0: a channel stretch does not drive kept what the action before it left there
    space["use"](stretch)
    assert key.animation_data.action is stretch and key.animation_data.action_slot.identifier == "KECube"
    assert key.key_blocks[1].value == 0.0
    assert cube.animation_data.action is None and cube.matrix_basis == [0]  # not this action's: back as in the still
    assert all(t.mute for t in key.animation_data.nla_tracks)
    assert face_key.animation_data.action is None  # stretch has slots for KEY, but none for Face
    face_key.key_blocks[1].value = 0.7  # where the last frame looked at left it
    space["use"](grow)
    assert face_key.animation_data.action is grow and face_key.animation_data.action_slot.identifier == "KEFace"
    assert key.animation_data.action is None and key.key_blocks[1].value == 0.0  # grow fits a KEY, not Cube's
    space["use"](stretch)
    assert face_key.animation_data.action is None and face_key.key_blocks[1].value == 0.0
    space["use"](hop)
    assert cube.animation_data.action is hop and key.animation_data.action is None and key.key_blocks[1].value == 0.0

def test_scene_repeats_a_floor_tile():
    d = project("## kind: k\nA.\n", [])
    tile = Image.new("RGB", (16, 16), (10, 10, 10))
    tile.putpixel((0, 0), (255, 0, 0))
    tile.save(os.path.join(d, "tile.png"))
    prax.scene(d, os.path.join(d, "s.png"), "40x20", "tile.png", tile=True)
    s = Image.open(os.path.join(d, "s.png")).convert("RGB")
    assert s.size == (40, 20) and s.getpixel((16, 16)) == s.getpixel((32, 0)) == (255, 0, 0) and s.getpixel((8, 8)) == (10, 10, 10)


def test_scene_places_what_the_game_uses():
    # Night Orchard, Tock: an id meant the drawing, so a creature placed at 110 px was smaller by its empty margins
    import contextlib, io
    d = project('## kind: c\nbake: {"h": 20}\nA.\n\n## kind: t\nbake: {"size": 8, "resample": "box"}\nA.\n',
                [{"id": "crow", "kind": "c", "subject": "x"}, {"id": "floor", "kind": "t", "subject": "x"}, {"id": "gone", "kind": "c", "subject": "x"}])
    os.makedirs(os.path.join(d, "out"))
    im = Image.new("RGBA", (80, 80))
    ImageDraw.Draw(im).rectangle((20, 20, 59, 59), fill=(250, 0, 0, 255))  # 40x40 in a margin of 20
    im.save(prax.out_png(d, "crow"))
    im = Image.new("RGB", (64, 64), (0, 0, 200))
    ImageDraw.Draw(im).rectangle((0, 0, 31, 63), fill=(0, 200, 0))  # left half green
    im.save(prax.out_png(d, "floor"))

    def shot(**kw):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            prax.scene(d, os.path.join(d, "s.png"), "80x40", **kw)
        return Image.open(os.path.join(d, "s.png")), said.getvalue()

    red = lambda im: im.getchannel("R").point(lambda v: 255 if v > 125 else 0).getbbox()
    drawn, said = shot(fill="floor", tile=True, puts=["crow:40:40:20", "crow:10:40:20"])
    assert red(drawn)[3] == 35 and drawn.getpixel((40, 5)) == (0, 0, 200), red(drawn)  # its feet float by the margin
    assert said.count("\n") == 1 and "floor (not baked), crow (not baked)" in said, said
    with contextlib.redirect_stdout(io.StringIO()):
        prax.bake(d, {})
    im, said = shot(puts=["crow:40:40:20"])
    assert red(im) == (30, 20, 50, 40) and said == "", (red(im), said)  # 20 px high, standing on its foot line
    im, said = shot(fill="floor", tile=True)
    assert [im.getpixel((x, 0)) for x in (1, 6, 9, 14)] == [(0, 200, 0), (0, 0, 200)] * 2 and said == ""  # the 8 px tile, repeated
    im, _ = shot(fill="floor")
    assert im.getpixel((5, 5)) == (0, 200, 0) and im.getpixel((75, 35)) == (0, 0, 200)  # covers the frame
    im, said = shot(puts=["out/crow.png:40:40:20"])
    assert red(im) == red(shot(puts=["./out/crow.png:40:40:20"])[0]) and red(im)[3] == 35 and said == ""  # a path is that file
    im, _ = shot(fill="crow")
    assert im.getpixel((40, 20)) == (250, 0, 0)
    os.utime(prax.out_png(d, "crow"), (2e9, 2e9))  # drawn again after the bake
    im, said = shot(puts=["crow:40:40:20"])
    assert red(im)[3] == 35 and "crow (bake older than the drawing)" in said and said.count("\n") == 1, said
    halo = Image.new("RGBA", (80, 40), (255, 0, 0, 0))  # the model's hidden colour under its transparency
    halo.save(os.path.join(d, "halo.png"))
    assert red(shot(fill="halo.png")[0]) is None and red(shot(fill="halo.png", tile=True)[0]) is None


def test_scene_does_not_use_a_frame_of_an_outdated_sequence():
    import contextlib, io
    d = project('## kind: c\nbake: {"h": 20, "align": false}\nA.\n',
                [{"id": f"walk.{i}", "kind": "c", "subject": "x", "seq": "walk"} for i in (0, 1)])
    os.makedirs(os.path.join(d, "out"))
    for i in (0, 1):
        Image.new("RGBA", (40, 40), (250, 0, 0, 255)).save(prax.out_png(d, f"walk.{i}"))

    def said():
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            prax.scene(d, os.path.join(d, "s.png"), "80x40", puts=["walk.1:40:40:20"])
        return out.getvalue()

    with contextlib.redirect_stdout(io.StringIO()):
        prax.bake(d, {})
    assert said() == ""
    os.utime(prax.out_png(d, "walk.0"), (2e9, 2e9))  # only frame 0 is drawn again
    assert "walk.1 (bake older than its sequence)" in said()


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


def test_take_keeps_the_picture_an_id_already_has():
    # review of 0.2.0: take over a drawn id overwrote the picture and its prompt; eight bytes of a PNG were enough
    d = project("## kind: s\nx\n", [{"id": "a", "kind": "s", "subject": "x"}, {"id": "b", "kind": "s", "subject": "y"}])
    read, there = lambda f: open(os.path.join(d, f), "rb").read(), lambda f: sorted(os.listdir(os.path.join(d, f)))
    new = lambda name, colour: Image.new("RGB", (40, 40), colour).save(os.path.join(d, name)) or os.path.join(d, name)
    prax.take(d, "a", new("one.png", "red"))
    one, two = read("out/a.png"), new("two.png", "blue")
    side = read("out/a.json")
    whole = read("two.png")
    noise = os.path.join(d, "noise.png")
    Image.effect_noise((400, 400), 90).save(noise)  # big enough for several IDAT parts
    gap = open(noise, "rb").read()
    assert gap.count(b"IDAT") > 2 and prax.whole_png(gap)
    first = gap.index(b"IDAT") - 4
    gap = gap[:first] + gap[first + 12 + int.from_bytes(gap[first:first + 4], "big"):]
    last = gap.rindex(b"IDAT") - 4
    assert not prax.whole_png(open(noise, "rb").read()[:-12 - (len(gap) - 12 - last)] + gap[-12:])  # the last part missing
    import tracemalloc, zlib
    part = lambda kind, body: len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")
    flat = zlib.compress(bytes(50 << 20))
    tracemalloc.start()
    assert prax.whole_png(whole[:33] + part(b"IDAT", flat) + whole[-12:]) and not prax.whole_png(whole[:33] + part(b"IDAT", flat[:-1]) + whole[-12:])
    assert prax.whole_png(whole[:33] + part(b"IDAT", flat + b"more") + whole[-12:])  # bytes after the stream's end: it once never came back
    assert tracemalloc.get_traced_memory()[1] < 8 << 20  # a small file that unpacks to 50 MB is not held in memory
    tracemalloc.stop()
    for bad in (whole[:8], whole[:-1], whole[:-12], whole[:60] + b"?" + whole[61:], b"GIF89a", gap):
        open(os.path.join(d, "bad.png"), "wb").write(bad)
        try:
            prax.take(d, "a", os.path.join(d, "bad.png"))
            assert False, "took half a PNG"
        except SystemExit as e:
            assert "not a whole PNG" in str(e)
        assert read("out/a.png") == one and read("out/a.json") == side and not os.path.exists(os.path.join(d, "_rejected"))
    real = prax.record, prax.os.replace

    def half(proj, a, *rest, **kw):
        open(prax.out_png(proj, a["id"]), "w").write("half")
        raise OSError("disk full")

    def no_json(src, dst):
        if dst.endswith("replaced.json"):
            raise OSError("no room")
        real[1](src, dst)
    def broken(*a, **kw):
        raise KeyError("from")
    for prax.record, prax.os.replace in ((half, real[1]), (broken, real[1]), (real[0], no_json)):  # whatever fails, the old pair is back
        try:
            prax.take(d, "a", two)
            assert False
        except (SystemExit, OSError, KeyError):
            pass
        finally:
            prax.record, prax.os.replace = real
        assert read("out/a.png") == one and read("out/a.json") == side and there("_rejected") == []
    prax.record = half
    try:
        prax.take(d, "b", two)
        assert False
    except SystemExit:
        assert there("out") == ["a.json", "a.png"]  # a new id: half a record does not look drawn
    finally:
        prax.record = real[0]
    prax.take(d, "a", two)
    os.rename(os.path.join(d, "log.tsv"), os.path.join(d, "log"))
    os.mkdir(os.path.join(d, "log.tsv"))  # it cannot be written: the picture is filed all the same, and take says so
    assert "the picture is filed; only its line in log.tsv is missing" in quiet(prax.take, d, "b", two) and "b.png" in there("out")
    os.rmdir(os.path.join(d, "log.tsv"))
    os.rename(os.path.join(d, "log"), os.path.join(d, "log.tsv"))
    prax.take(d, "a", prax.out_png(d, "a"))  # its own source
    assert read("out/a.png") == whole and read("_rejected/a.replaced.png") == one and read("_rejected/a.replaced.json") == side
    assert there("_rejected") == ["a.replaced.json", "a.replaced.png", "a.replaced2.json", "a.replaced2.png"]
    os.remove(os.path.join(d, "out", "a.json"))
    prax.take(d, "a", prax.out_png(d, "a"))  # drawn straight into out/, never filed: nothing to keep
    assert len(there("_rejected")) == 4 and read("out/a.png") == whole and os.path.exists(os.path.join(d, "out", "a.json"))


FAKE_CODEX = r'''#!%s
# a stand-in for codex exec: counts its calls, fails the first FAKE_FAILS of them, else draws a new out.png and
# ends with a JSON line cut off half way, as a timeout leaves it
import os, sys
calls = os.environ["FAKE_CALLS"]
n = (int(open(calls).read()) if os.path.exists(calls) else 0) + 1
open(calls, "w").write(str(n))
if n <= int(os.environ["FAKE_FAILS"]):
    if os.environ.get("FAKE_SAYS"):
        sys.exit(print(os.environ["FAKE_SAYS"]) or 1)
    sys.exit("error: not logged in")
from PIL import Image
Image.new("RGB", (8, 8), (n * 20 %% 256, 0, 0)).save("out.png")
print('{"type": "thread.started", "thread_id": "t1"}')
print('{"type": "turn.completed", "usage": {"input_tokens": 9}}')
print('{"type": "item.compl', end="")
'''


def fake_codex(test):
    """Run test(project, say, calls) with codex replaced by FAKE_CODEX; say() is everything run printed so far."""
    import contextlib, io
    d = project("## kind: s\nx\n", [{"id": "a", "kind": "s", "subject": "x"}])
    bin_ = os.path.join(d, "bin")
    os.makedirs(bin_)
    open(os.path.join(bin_, "codex"), "w").write(FAKE_CODEX % sys.executable)
    os.chmod(os.path.join(bin_, "codex"), 0o755)
    env, out = {k: os.environ.get(k) for k in ("PATH", "FAKE_CALLS", "FAKE_FAILS", "FAKE_SAYS")}, io.StringIO()
    os.environ.update(PATH=bin_ + os.pathsep + os.environ["PATH"], FAKE_CALLS=os.path.join(d, "calls"), FAKE_FAILS="0")
    give_up, generated, prax.GENERATED = prax.RUN_GIVE_UP, prax.GENERATED, os.path.join(d, "generated")
    try:
        with contextlib.redirect_stdout(out):
            test(d, out.getvalue, lambda: int(open(os.path.join(d, "calls")).read()))
    finally:
        prax.RUN_GIVE_UP, prax.GENERATED = give_up, generated
        for k, v in env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def test_run_survives_a_cut_off_line_and_keeps_every_stale_picture():
    # review: a JSON line cut off by the timeout stopped the whole batch; a second stale redraw overwrote the first
    def test(d, say, calls):
        prax.run(d, {})
        rec = json.load(open(os.path.join(d, "out", "a.json")))
        assert rec["usage"] == {"input_tokens": 9} and "a\tok" in say(), say()
        olds = []
        for subject in ("y", "z"):
            olds.append(open(prax.out_png(d, "a"), "rb").read())
            json.dump([{"id": "a", "kind": "s", "subject": subject}], open(os.path.join(d, "assets.json"), "w"))
            prax.run(d, {"stale": "1"})
        kept = sorted(os.listdir(os.path.join(d, "_rejected")))
        assert kept == ["a.stale.json", "a.stale.png", "a.stale2.json", "a.stale2.png"], kept
        assert [open(os.path.join(d, "_rejected", f), "rb").read() for f in ("a.stale.png", "a.stale2.png")] == olds
        assert calls() == 3
    fake_codex(test)


def test_the_usage_and_the_command_line_name_the_same_options():
    # review of 0.2.0: --effort was accepted and in no usage; what the usage prints is the contract
    import re
    said = {}
    for line in prax.__doc__.split("PROJECT is a folder")[0].split("\nA number or word shown")[0].splitlines():
        cmd = re.search(r"prax\.py ([a-z]+) ", line)
        now = cmd.group(1) if cmd else now if said else None
        if now:
            said.setdefault(now, set()).update(re.findall(r"--([a-z]+)", line.replace("--with pillow", "")))
    assert said == {cmd: set(takes) for cmd, (_, takes) in prax.TAKES.items()}


def test_a_wrong_command_stops_and_names_the_slip():
    # review of 0.2.0: --onyl a, --only=a and --only "" each drew the whole project, and --stale 0 redrew
    def wrong(*argv):
        try:
            got = prax.command_line(list(argv))
        except SystemExit as e:
            return str(e)
        assert False, got
    for argv, word in ((("run", "P", "--onyl", "a"), "--onyl"), (("run", "P", "--godot", "1"), "--godot"), (("run", "P", "--only"), "--only has no value"),
                       (("run", "P", "--only", "--par", "1"), "--only has no value"), (("run", "P", "--only", ""), "--only is empty"),
                       (("run", "P", "--only="), "--only is empty"), (("run", "P", "a"), "'a' is one word too many"),
                       (("run", "P", "--only", "a,", "b"), "'b' is one word too many"), (("run", "P", "--only", "a", "--only", "b"), "twice"),
                       (("run", "P", "--stale", "yes"), "--stale takes 0 or 1"), (("run", "P", "--par", "0"), "1 or more"),
                       (("run", "P", "--wait", "-5"), "0 or more"), (("run",), "PROJECT is missing"), (("run", ""), "PROJECT is empty"),
                       (("draw", "P"), "'draw'"), (("motion", "P", "a"), "NAME is missing"), (("sheet", "P", "o.png"), "ITEM is missing"),
                       (("motion", "P", "a", "b", "--bob", "much"), "takes a number"), (("describe", "P", "a.png", "--ask", "--effort", "low"), "--ask has no value"),
                       (("explore", "P", "--kind", "a", "--subject", "x=y", "--kind", "b"), "--kind is there twice"), (("scene", "P", "o.png", "--tile", "2"), "0 or 1"),
                       (("scene", "P", "o.png", "--say="), "--say is empty"), (("scene", "P", "o.png", "--put", ""), "--put is empty")):
        assert word in wrong(*argv), (argv, wrong(*argv))
    assert prax.command_line(["run", "P", "--only=a,b", "--par", "2", "--stale", "0"]) == ("run", ["P"], {"only": "a,b", "par": 2, "stale": False})
    assert prax.command_line(["scene", "P", "o.png", "--say", "--A=B|--no--", "--put", "a:1:2:3", "--put=b:1:2:3"])[2] == \
        {"say": "--A=B|--no--", "put": ["a:1:2:3", "b:1:2:3"]}  # a person's words may look like an option
    assert prax.command_line(["explore", "P", "--subject", "--x=a=b", "--subject=c=--d"])[2] == {"subject": ["--x=a=b", "c=--d"]}
    assert prax.command_line(["describe", "P", "a.png", "--ask=--effort?"])[2] == {"ask": "--effort?"}
    assert prax.command_line(["turn", "P", "m.glb", "n", "--ortho", "0", "--exposure", "-1"])[2] == {"ortho": False, "exposure": -1.0}


def test_a_slip_in_only_draws_nothing_and_zero_is_off():
    import subprocess

    def test(d, say, calls):
        open(os.path.join(d, "style.md"), "a").write('bake: {"size": 4}\n')
        px = lambda *a: subprocess.run([sys.executable, prax.__file__, *a], capture_output=True, text=True)
        for only in ("", ",", "b", "a,b", "a "):
            p = px("run", d, "--only", only)
            assert p.returncode and "--only" in p.stderr and not os.path.exists(os.path.join(d, "calls")), p
        assert px("run", d, "--only=a", "--stale=0").returncode == 0 and calls() == 1
        both = [{"id": i, "kind": "s", "subject": "x"} for i in "ab"]  # "run && bake" must not go on with half a set
        json.dump(both, open(os.path.join(d, "assets.json"), "w"))
        open(os.path.join(d, "log.tsv"), "a").write("01-01 00:00:00\tb\tBLOCKED\t1s\n")
        p = px("run", d)
        assert p.returncode == 1 and "not tried again: b" in p.stdout and not p.stderr and calls() == 1, p
        assert px("run", d, "--only", "a").returncode == 0  # what it was not asked for does not count
        json.dump([{"id": "a", "kind": "s", "subject": "other"}], open(os.path.join(d, "assets.json"), "w"))
        px("run", d, "--stale", "0")
        assert calls() == 1 and not os.path.exists(os.path.join(d, "_rejected"))
        assert px("bake", d).stdout == "baked 1\n" and px("bake", d, "--force", "0").stdout == "baked 0\n"
        for argv in (("bake", d, "--only", "b"), ("check", d, "b")):
            p = px(*argv)
            assert p.returncode and "b" in p.stderr and "Traceback" not in p.stderr, p
    fake_codex(test)


def test_a_second_run_stops_until_the_first_has_ended():
    # review of 0.2.0: two runs on one project both found the picture missing, and both paid for it
    import signal, subprocess, time

    def test(d, say, calls):
        os.environ["FAKE_FAILS"] = "2"
        os.symlink(d, d + "-link")
        px = lambda *a: subprocess.run([sys.executable, prax.__file__, *a], capture_output=True, text=True)
        there = lambda: sorted(set(os.listdir(d)) - {"calls", "log.tsv"})
        before = there()
        first = subprocess.Popen([sys.executable, prax.__file__, "run", d, "--wait", "60"], stdout=subprocess.PIPE, text=True)
        try:
            for line in first.stdout:  # it met the limit and sleeps: nothing is being drawn, the lock is held all the same
                if "waiting 60s" in line:
                    break
            assert calls() == 2
            for name in (d, d + "-link"):
                p = px("run", name)
                assert p.returncode and "another run is already drawing" in p.stderr and calls() == 2, p
            assert px("status", d).returncode == 0 and px("take", d, "a").returncode == 0
            assert there() == before  # no lock file for git to pick up
        finally:
            first.send_signal(signal.SIGKILL)
            first.wait()
            os.remove(d + "-link")
        assert px("run", d).returncode == 0 and calls() == 3 and os.path.exists(prax.out_png(d, "a"))
        os.remove(prax.out_png(d, "a"))
        import errno, fcntl
        real = fcntl.flock

        def fails(code):
            def flock(*a):
                raise OSError(code, os.strerror(code))
            return flock
        try:
            fcntl.flock = fails(errno.EACCES)  # no lock for a reason we do not know: better no run than two
            try:
                prax.run(d, {})
                assert False
            except SystemExit as e:
                assert "cannot lock" in str(e) and calls() == 3
            fcntl.flock = fails(errno.ENOLCK)  # a disk without locks: it goes on, and says so
            prax.run(d, {})
        finally:
            fcntl.flock = real
        assert "this disk cannot lock" in say() and calls() == 4 and os.path.exists(prax.out_png(d, "a"))
    if os.name != "nt":
        fake_codex(test)


def test_stale_moves_only_what_it_redraws_and_only_must_be_complete():
    # review of 0.2.0: --stale 1 moved a picture aside that a BLOCKED line in the log kept it from drawing; and
    # --only of a copy paid for a drawing of its outdated base, or ended "finished" with the base missing
    def test(d, say, calls):  # --par 1: the stand-in counts its calls in a file
        def manifest(**words):
            copy = lambda aid, base: {"id": aid, "kind": "s", "subject": words.get(aid, aid), "refs": [{"from": base, "keep": "all"}]}
            json.dump([{"id": "a", "kind": "s", "subject": words.get("a", "x")}, copy("b", "a"), copy("c", "b"), {"id": "z", "kind": "s", "subject": words.get("z", "z")},
                       {"id": "hand", "kind": "s", "subject": "h", "refs": [{"from": "z"}]}], open(os.path.join(d, "assets.json"), "w"))
        there = lambda: sorted(f[:-4] for f in os.listdir(os.path.join(d, "out")) if f.endswith(".png")) if os.path.isdir(os.path.join(d, "out")) else []
        n = lambda: calls() if os.path.exists(os.path.join(d, "calls")) else 0

        def stops(opts, *words):
            before = n(), there()
            try:
                prax.run(d, {"par": "1", **opts})
            except SystemExit as e:
                assert all(w in str(e) for w in words), e
            else:
                assert False, say()
            assert (n(), there()) == before and not os.path.exists(os.path.join(d, "_rejected"))
        manifest()
        stops({"only": "c"}, "c is drawn from b: not drawn yet", "b is drawn from a: not drawn yet", "add them: --only a,b,c")
        stops({"only": "hand"}, "hand is drawn from z: not drawn yet", "--only z,hand")  # a style reference that is missing counts too
        prax.run(d, {"par": "1", "only": "a,b,c,z"})
        assert n() == 4
        manifest(a="other", z="other")
        prax.run(d, {"par": "1", "only": "hand"})  # one only borrowed from, outdated: fine
        assert n() == 5
        stops({"only": "c", "stale": "1"}, "c is drawn from b: stale (drawn from stale a)", "b is drawn from a: stale (prompt changed)", "--only a,b,c --stale 1", "accept")
        open(os.path.join(d, "log.tsv"), "a").write("12-01 00:00:00\ta\tBLOCKED\t0s\t{}\t\tcodex\n")
        stops({"only": "a,b", "stale": "1"}, "b is drawn from a: stale (prompt changed); BLOCKED before")
        prax.run(d, {"par": "1", "stale": "1"})  # z is redrawn; a was blocked once, so it stays, and so do its copies
        assert n() == 6 and there() == ["a", "b", "c", "hand", "z"] and sorted(os.listdir(os.path.join(d, "_rejected"))) == ["z.stale.json", "z.stale.png"]
        for line in ("z\tstale (prompt changed), redrawing", "a\tstale (prompt changed), left as it is: BLOCKED before",
                     "b\tstale (drawn from stale a), left as it is: it is drawn from a (BLOCKED", "c\tstale (drawn from stale b), left as it is: it is drawn from b (left out too)"):
            assert line in say(), say()
        os.remove(prax.out_png(d, "c"))
        prax.run(d, {"par": "1", "stale": "1"})  # nor is a missing copy of it drawn: it would be stale at once
        assert n() == 6 and "c\tnot drawn: it is drawn from b (left out too)" in say(), say()
        shutil.copy(prax.out_png(d, "b"), prax.out_png(d, "c"))
        os.remove(prax.out_png(d, "b"))
        os.remove(prax.out_png(d, "c"))
        real, sent, prax.connect = prax.connect, [], lambda *a: sent.append([x["id"] for x in a[-1]]) or real(*a)
        path = os.path.join(d, "assets.json")
        text = open(path).read()
        entries = {e["id"]: e for e in json.loads(text)}
        entries["c"]["refs"].append({"from": "gone", "keep": "all"})  # c also waits for one that was blocked before it was drawn
        gone = {"id": "gone", "kind": entries["c"]["kind"], "subject": "x"}
        open(os.path.join(d, "log.tsv"), "a").write("12-01 00:00:00\tgone\tBLOCKED\t0s\t{}\t\tcodex\n")
        try:
            for order in ("abc", "cba"):  # c waits for b, which is held: the backend is not asked about either
                json.dump([entries[k] for k in order] + [entries["z"], entries["hand"], gone], open(path, "w"))
                before = len(say())
                prax.run(d, {"par": "1", "stale": "1"})
                assert "c\tnot drawn: it is drawn from b (left out too), gone (BLOCKED" in say()[before:], say()[before:]
        finally:
            prax.connect = real
            open(path, "w").write(text)
        assert n() == 6 and sent == [[], []], sent
        shutil.copy(prax.out_png(d, "a"), prax.out_png(d, "b"))
        shutil.copy(prax.out_png(d, "a"), prax.out_png(d, "c"))
        prax.run(d, {"par": "1", "only": "a", "stale": "1"})
        assert n() == 6 and "a" in there()
        os.remove(prax.out_png(d, "a"))  # never drawn again: its copies must not be moved away to wait for it
        prax.run(d, {"par": "1", "stale": "1"})
        assert n() == 6 and there() == ["b", "c", "hand", "z"]

    def advice(d, say, calls):  # the ids it says to add draw what was asked for, and no more
        entry = lambda aid, subject, *refs: {"id": aid, "kind": "s", "subject": subject, "refs": [{"from": r, "keep": "all"} for r in refs]}

        def says(entries, **opts):
            json.dump(entries, open(os.path.join(d, "assets.json"), "w"))
            try:
                prax.run(d, {"par": "1", **opts})
            except SystemExit as e:
                return str(e)
            return ""
        assert says([entry("a", "x"), entry("b", "x", "a"), entry("z", "x")]) == ""
        now = [entry("a", "new"), entry("b", "x", "a"), entry("c", "x", "a"), entry("z", "new")]
        assert "add them: --only a,c --stale 1" in says(now, only="c,z")  # z is stale too, but was not asked for with --stale
        os.remove(prax.out_png(d, "a"))
        assert "add them: --only a,b --stale 1" in says([entry("a", "x"), entry("b", "new", "a"), entry("z", "x")], only="b", stale="1")
        open(os.path.join(d, "out", "z.json"), "w").close()  # half a record: a plain run does not look at what is drawn
        assert says([entry("a", "x"), entry("b", "x", "a"), entry("z", "x")]) == "" and calls() == 4
        assert says([entry("a", "x"), entry("n", "x", "a"), entry("z", "x")], only="n") == "" and calls() == 5  # nor --only, elsewhere
        assert "add them: --only 'red fox,m'" in says([entry("red fox", "x"), entry("m", "x", "red fox")], only="m")

    def between(d, say, calls):  # review of 0b22bf8: a and c rejected, b between them kept: c was paid for from the old b
        path, there = os.path.join(d, "assets.json"), lambda i: os.path.exists(prax.out_png(d, i))
        copy = lambda aid, base, **kw: {"id": aid, "kind": "s", "subject": "x", "refs": [{"from": base, **kw}]}
        json.dump([{"id": "a", "kind": "s", "subject": "x"}, copy("b", "a", keep="all"), copy("c", "b", keep="all"),
                   copy("hand", "a"), copy("d", "hand", keep="all")], open(path, "w"))
        prax.run(d, {"par": "1"})
        for i in "ac":
            prax.put_aside(d, i, "no")
        try:
            prax.run(d, {"par": "1", "only": "a,c"})
            assert False, "paid for a copy of what it outdates"
        except SystemExit as e:
            assert "c is drawn from b: it copies a" in str(e) and "add them: --only a,b,c --stale 1" in str(e), e
        assert calls() == 5 and there("b") and not there("a")
        prax.run(d, {"par": "1", "only": "a,b,c", "stale": "1"})  # what it said to run is enough
        assert calls() == 8 and prax.stale(d, *prax.load(d)[::2]) == {}
        for i in "ad":
            prax.put_aside(d, i, "no")
        prax.run(d, {"par": "1", "only": "a,d"})  # d copies hand, which only borrows a's style: fine
        assert calls() == 10
        for i in "ac":
            os.remove(prax.out_png(d, i))
        prax.run(d, {"par": "1", "stale": "1"})  # the same without --only: b is redrawn before c
        assert calls() == 13 and prax.stale(d, *prax.load(d)[::2]) == {}

    def held(d, say, calls):  # review of the fix: what cannot be drawn neither outdates a picture nor has one redrawn for it
        there = lambda: {i for i in "abcdeg" if os.path.exists(prax.out_png(d, i))}
        chain = lambda aid, *refs: {"id": aid, "kind": "s", "subject": "x", "refs": [{"from": r, "keep": "all"} for r in refs]}

        def start(entries, gone, blocked):
            json.dump(entries, open(os.path.join(d, "assets.json"), "w"))
            for f in ("log.tsv", "out", "_rejected"):
                shutil.rmtree(os.path.join(d, f), ignore_errors=True) if f != "log.tsv" else prax.discard(os.path.join(d, f))
            prax.run(d, {"par": "1"})
            for i in gone:
                prax.put_aside(d, i, "no")
            open(os.path.join(d, "log.tsv"), "a").write(f"12-01 00:00:00\t{blocked}\tBLOCKED\t0s\t{{}}\t\tcodex\n")
            return calls()
        n = start([chain("a"), chain("b", "a"), chain("g"), chain("c", "b", "g")], "acg", "g")
        prax.run(d, {"par": "1", "stale": "1"})  # c waits for g, which is blocked: b is not redrawn for it
        assert calls() == n + 1 and there() == {"a", "b"} and not glob.glob(os.path.join(d, "_rejected", "b.*")), say()
        n = start([chain("a"), chain("b", "a"), chain("c", "b"), chain("d", "c"), chain("e", "d")], "ace", "b")
        prax.run(d, {"par": "1", "stale": "1"})  # b is blocked, so c is not drawn, so d is still good to copy
        assert calls() == n + 2 and there() == {"a", "b", "d", "e"}, say()
    fake_codex(test)
    fake_codex(advice)
    fake_codex(between)
    fake_codex(held)


def test_run_wait_sees_the_limit_with_one_left_and_gives_up_when_waiting_never_helps():
    # review: one entry gets 2 tries, never the 3 failures in a row that mean the limit, so --wait ended at once;
    # and a failure waiting does not cure (not logged in) made --wait retry every 30 minutes for ever
    def limit(d, say, calls):
        os.environ["FAKE_FAILS"] = "2"  # the limit: both tries fail, the next round after the wait draws
        prax.run(d, {"wait": "1"})
        assert "usage limit? waiting 1s, 1 left" in say() and say().rstrip().endswith("finished"), say()
        assert calls() == 3 and os.path.exists(prax.out_png(d, "a"))

    def never(d, say, calls):
        os.environ["FAKE_FAILS"] = "999"
        prax.RUN_GIVE_UP = 1
        prax.run(d, {"wait": "1"})
        assert say().count("usage limit? waiting") == 1 and calls() == 4, (say(), calls())
        prax.RUN_GIVE_UP = 3  # a --wait longer than what is left: the last wait is cut to fit, then one more try
        prax.run(d, {"wait": "2"})
        assert "waiting 2s" in say() and "waiting 1s, 1 left" in say() and calls() == 10, (say(), calls())
        assert "STOPPED (nothing drawn after waiting" in say() and "not drawn: a" in say(), say()
        prax.run(d, {})  # no --wait: stops at once, says why
        assert "STOPPED (only failures: usage limit?) - not drawn: a" in say() and calls() == 12, say()
    fake_codex(limit)
    fake_codex(never)


def test_run_says_once_what_codex_said_and_never_a_key():
    # Neon's ink set: 35 tries were refused with "out of credits", and the console said only "usage limit?"
    own = "Your workspace is out of credits. Add credits to continue."
    refused = lambda text: "\n".join(json.dumps(e) for e in (
        {"type": "thread.started", "thread_id": "t1"}, {"type": "item.completed", "item": {"type": "agent_message", "text": "I will draw it."}},
        {"type": "error", "message": text}, {"type": "turn.failed", "error": {"message": text}}))

    def waits(d, say, calls):
        json.dump([{"id": i, "kind": "s", "subject": i} for i in "abc"], open(os.path.join(d, "assets.json"), "w"))
        os.environ.update(FAKE_FAILS="999", FAKE_SAYS=refused(own))
        prax.RUN_GIVE_UP = 2
        prax.run(d, {"wait": "1", "par": 1})
        assert say().count("Codex says: " + own + "\n") == 1 and say().count("usage limit? waiting 1s, 3 left") == 2, say()
        assert say().index("Codex says") < say().index("usage limit?") and "STOPPED (nothing drawn after waiting" in say(), say()

    def stops(d, say, calls):
        os.environ.update(FAKE_FAILS="999", FAKE_SAYS=refused(json.dumps({"error": {"message": "Incorrect API key provided: sk-proj-Ab1."}})))
        prax.run(d, {})
        assert "Codex says: Incorrect API key provided: ***\nSTOPPED (only failures: usage limit?)" in say(), say()
    def turns(d, say, calls):  # A, B, A: each of them once
        os.environ.update(FAKE_FAILS="999", FAKE_SAYS="")
        prax.RUN_GIVE_UP = 2
        said, prax.codex_says = prax.codex_says, lambda *_: "the reason is " + "AABBAA"[calls() - 1]
        try:
            prax.run(d, {"wait": "1"})
        finally:
            prax.codex_says = said
        assert calls() == 6 and [say().count("the reason is " + c) for c in "AB"] == [1, 1], say()
    sleep, prax.time.sleep = prax.time.sleep, lambda s: None  # run counts what it asked for
    try:
        fake_codex(waits)
        fake_codex(stops)
        fake_codex(turns)
    finally:
        prax.time.sleep = sleep
    assert prax.codex_says([], "warning: x\nerror: not logged in\n") == "error: not logged in"
    assert prax.codex_says([json.loads(l) for l in refused("x").splitlines()[:2]], "noise") == "I will draw it."
    assert prax.codex_says([{"type": "error"}, {"type": "turn.failed", "error": None}, {"type": "item.completed", "item": None}], "") == ""
    for secret in ("sk-abc", "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.abc", "sess-************************wxyz"):
        for text in ("bad %s here", "Bearer %s", "see https://x.example/a?sig=%s now", '{"api_key": "%s"}'):
            shown = prax.codex_says([], text % secret)
            assert not any(part in shown for part in (secret, "wxyz", "sk-abc", "eyJ")), shown
    for name, key in (("FAL_KEY", "a-b-c:hunter2"), ("CODEX_API_KEY", "ab1"), ("OPENAI_API_KEY", "key")):
        had, os.environ[name] = os.environ.get(name), key
        try:
            assert prax.codex_says([], "no: " + key) == "no: ***" and "hunter2" not in prax.codex_says([], "api_key: hunter2")
        finally:
            os.environ.pop(name) if had is None else os.environ.__setitem__(name, had)
    assert prax.codex_says([{"type": "turn.failed", "error": "connection lost"}, {"type": "item.completed", "item": "x"}], "") == "connection lost"
    for text in ("Bearer hunter2", "token: Bearer hunter2", "headers[Authorization] = Key hunter2", "https://x.example/reset?hunter2==", "https://x.example/?auth=basic password: hunter2", "https://x.example/?auth=Basic hunter2", '"api_key": "Basic hunter2"', "Bearer  hunter2", "basic\thunter2", "Authorization: Key 12345678-1234-1234-1234-123456789012:hunter2", "password: hunter2", '"token":"hunter2"', "https://x.example/?t=hunter2"):
        assert "hunter2" not in prax.codex_says([], text), text
    assert prax.codex_says([], 'password: "!@#$%="') == "password: ***"
    assert prax.codex_says([], "The 'gpt-5.2-codex' model is not supported, see https://chatgpt.com/codex/settings/usage") .endswith("/codex/settings/usage")
    assert prax.codex_says([], "a\x1b[31mred\tb") == "a [31mred b"


FAKE_CURL = r'''#!%s
# a stand-in for curl that answers like fal's queue; it logs each call's command line and whether a key came in
import json, os, sys
GLB = b"glTF" + (2).to_bytes(4, "little") + (16).to_bytes(4, "little") + b"fake"
args, conf = sys.argv[1:], sys.stdin.read() if "-K" in sys.argv else ""
url, mode = conf.split('url = "')[1].split('"')[0], open(os.environ["FAKE_MODE"]).read()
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
    open(args[args.index("-o") + 1], "wb").write(GLB)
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
        assert open(os.path.join(d, "models", "chest.glb"), "rb").read() == b"glTF" + bytes([2, 0, 0, 0, 16, 0, 0, 0]) + b"fake"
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


class FakeImages:
    """A local server with both image APIs (OpenRouter's /images, OpenAI's /images/edits and /images/generations) and
    their lists of models. `answer` says what a picture request gets: (code, body) or a function of the request."""

    MODELS = {"g/full": {"input_references": {"min": 0, "max": 2}, "background": {"values": ["auto", "transparent"]},
                         "aspect_ratio": {"values": ["auto", "1:1", "2:3", "3:4"]}, "output_format": {"values": ["jpeg", "png"]}},
              "g/plain": {"aspect_ratio": {"values": ["1:1"]}, "output_format": {"values": ["png"]}},
              "g/edit": {"input_references": {"min": 1, "max": 1}, "output_format": {"values": ["png"]}},
              "g/token": {"input_references": {"min": 0, "max": 4}, "output_format": {"values": ["png"]}, "quality": {"values": ["auto", "low", "high"]}},
              "g/any": {"input_references": {"min": 0, "max": 4}},
              "g/vector": {"output_format": {"values": ["svg"]}}}

    SIZES = {"anyOf": [{"$ref": "#/components/schemas/ImageSize"}, {"type": "string", "enum": ["square"]}]}
    PNG = {"type": "string", "enum": ["jpeg", "png"]}
    FAL = {"f/klein": ("text-to-image", {"image_size": SIZES, "output_format": PNG}, []),
           "f/klein/edit": ("image-to-image", {"image_size": SIZES, "output_format": PNG, "image_urls": {
               "type": "array", "description": "A maximum of 2 images are allowed."}}, ["image_urls"]),
           "f/banana": ("text-to-image", {"aspect_ratio": {"anyOf": [{"type": "string", "enum": ["auto", "3:4", "1:1"]}, {"type": "null"}]},
                                          "background": {"type": "string", "enum": ["auto", "transparent"]}, "output_format": PNG}, []),
           "f/gpt": ("text-to-image", {"output_format": PNG, "quality": {"anyOf": [{"type": "string", "enum": ["low", "high"]}, {"type": "null"}]}}, []),
           "f/video": ("text-to-video", {}, []), "f/bare": ("text-to-image", {}, []),
           "f/shape": ("text-to-image", {"aspect_ratio": {"enum": ["2:3"]}}, ["aspect_ratio"]),
           "f/one": ("image-to-image", {"image_url": {"type": "string"}}, ["image_url"]),
           "f/pair": ("image-to-image", {"image_urls": {"type": "array", "minItems": 3}, "output_format": PNG}, ["output_format"])}

    def schema(self, name, category, props, need):
        return {"info": {"x-fal-metadata": {"category": category}}, "paths": {"/" + name: {"post": {"requestBody": {"content": {
            "application/json": {"schema": {"$ref": "#/components/schemas/In"}}}}}}},
            "components": {"schemas": {"In": {"properties": {"prompt": {"type": "string"}, **props}, "required": ["prompt", *need]}}}}

    def __init__(self):
        import http.server, threading
        me, self.calls, self.answer, self.charge = self, [], None, False  # charge: failures are billed too
        self.key, self.listing = (200, {"data": {}}), (200, {"data": [{"id": "qwen/edit"}]})

        class H(http.server.BaseHTTPRequestHandler):
            def reply(self, code, body):
                data = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(data)))
                if code == 200 or me.charge:
                    self.send_header("X-Fal-Billable-Units", "1.5")
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == "/or/images/models":
                    return self.reply(200, {"data": [{"id": k, "supported_parameters": v} for k, v in me.MODELS.items()]})
                if self.path.startswith("/schema?endpoint_id="):
                    name = self.path.split("=")[1]
                    return self.reply(200, me.schema(name, *me.FAL[name]) if name in me.FAL else None)
                if self.path.startswith("/api/models/pricing"):
                    if self.headers.get("Authorization") != "Key " + SECRET:
                        return self.reply(401, {"error": {"message": "no key"}})
                    return self.reply(200, {"prices": [{"endpoint_id": n, "unit_price": 0.01, "unit": "megapixels", "currency": "USD"}
                                                       for n in self.path.split("=")[1].split(",")]})
                if self.path == "/or/key":
                    return self.reply(*me.key)
                if self.path.startswith("/pic"):
                    me.calls.append({"path": self.path, "auth": self.headers.get("Authorization")})
                    return self.reply(200, png_bytes())
                self.reply(*me.listing)

            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                call = {"path": self.path, "auth": self.headers.get("Authorization"), "raw": raw}
                if "json" in self.headers["Content-Type"]:
                    call["json"] = json.loads(raw)
                me.calls.append(call)
                got = me.answer(call) if callable(me.answer) else me.answer
                try:
                    self.reply(*got)
                except OSError:
                    pass  # the client hung up (the timeout test)

            def log_message(self, *a):
                pass
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()


def png_bytes(fmt="PNG", size=(8, 12)):
    import io
    b = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(b, fmt)
    return b.getvalue()


def picture(data=None, **usage):
    import base64
    return 200, {"data": [{"b64_json": base64.b64encode(data or png_bytes()).decode()}], **({"usage": usage} if usage else {})}


SECRET = "sk-or-SECRET-key-123"


def with_images(f):
    """Runs f(server, run) where run(project, **options) is prax.run with everything it prints, or exits with, returned."""
    import contextlib, io
    srv = FakeImages()
    env = {"OPENROUTER_API_KEY": SECRET, "FAL_KEY": SECRET, "PRAX_IMAGE_URL": srv.url + "/v1", "PRAX_IMAGE_KEY": SECRET, "no_proxy": "127.0.0.1",
           "CURL_HOME": tempfile.mkdtemp()}
    trace = os.path.join(env["CURL_HOME"], "trace")  # a ~/.curlrc that would write the key to a file and hide what errors say
    open(os.path.join(env["CURL_HOME"], ".curlrc"), "w").write(f'trace-ascii = "{trace}"\nfail\n')
    old, base, limit, pillow = {k: os.environ.get(k) for k in env}, prax.OPENROUTER, prax.API_TIMEOUT, prax.has_pillow
    os.environ.update(env)
    prax.OPENROUTER = srv.url + "/or"
    fal = prax.FAL_RUN, prax.FAL_SCHEMA, prax.FAL_API
    prax.FAL_RUN, prax.FAL_SCHEMA, prax.FAL_API = srv.url + "/run", srv.url + "/schema", srv.url + "/api"
    spawn, argvs = prax.subprocess.run, []
    prax.subprocess.run = lambda cmd, **kw: argvs.append(" ".join(cmd)) or spawn(cmd, **kw)

    def run(d, **opts):
        said = io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            try:
                prax.run(d, {"par": "1", **opts})
            except SystemExit as e:
                said.write("EXIT " + str(e))
        for root, _, files in os.walk(d):  # after every run: the key is in no file and no output
            for n in files:
                assert SECRET.encode() not in open(os.path.join(root, n), "rb").read(), n
        assert SECRET not in said.getvalue(), said.getvalue()
        assert not os.path.exists(trace)
        assert not any(SECRET in c for c in argvs)  # nor on a command line, where ps shows it
        return said.getvalue()
    try:
        f(srv, run)
    finally:
        prax.FAL_RUN, prax.FAL_SCHEMA, prax.FAL_API = fal
        prax.OPENROUTER, prax.API_TIMEOUT, prax.has_pillow, prax.subprocess.run = base, limit, pillow, spawn
        srv.httpd.shutdown()
        for k, v in old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


SPRITES = '## style\n%sink.\n\n## kind: s\nspec: {"ar": "2:3", "alpha": true}\nPortrait format 2:3.\n'
BASE_AND_COPY = [{"id": "a", "kind": "s", "subject": "x"},
                 {"id": "b", "kind": "s", "subject": "y", "refs": [{"from": "a", "role": "r", "keep": "all"}, {"from": "ref.jpg", "role": "hand"}]}]


def sprites(spec="", assets=BASE_AND_COPY):
    d = project(SPRITES % (f"spec: {json.dumps(spec)}\n" if spec else ""), assets)
    open(os.path.join(d, "ref.jpg"), "wb").write(png_bytes("JPEG"))
    return d


def side(d, aid):
    return json.load(open(os.path.join(d, "out", aid + ".json")))


def test_run_draws_through_openrouter():
    def f(srv, run):
        srv.answer = picture(cost=0.04, total_tokens=9)
        d = sprites({"backend": "openrouter", "model": "g/full"})
        said = run(d)
        a, b = srv.calls
        assert a["path"] == b["path"] == "/or/images" and a["auth"] == "Bearer " + SECRET
        assert {k: v for k, v in a["json"].items() if k != "prompt"} == {
            "model": "g/full", "aspect_ratio": "2:3", "background": "transparent", "output_format": "png"}, a["json"]
        assert prax.GEN not in a["json"]["prompt"] and prax.TAIL not in a["json"]["prompt"]
        refs = [r["image_url"]["url"].split(",")[0] for r in b["json"]["input_references"]]
        assert refs == ["data:image/png;base64", "data:image/jpeg;base64"] and b["json"]["input_references"][0]["type"] == "image_url"
        rec = side(d, "b")
        assert (rec["backend"], rec["model"], rec["cost"]) == ("openrouter", "g/full", 0.04) and rec["prompt"] == b["json"]["prompt"]
        assert "cost: $0.0800, as reported for 2 calls" in said and "warn" not in said, said
        assert open(os.path.join(d, "log.tsv")).read().splitlines()[0].split("\t")[6:] == ["openrouter", "g/full", "0.04"]
        blocks, _, assets, _ = prax.load(d)
        assert prax.stale(d, blocks, assets) == {}
        open(os.path.join(d, "style.md"), "w").write(SPRITES % "")  # the project goes back to Codex
        assert prax.stale(d, *prax.load(d)[::2]) == {}
        assert prax.library(d)["items"][0]["state"] == "ok"
    with_images(f)


def test_run_draws_through_an_openai_server():
    def f(srv, run):
        srv.answer = picture()
        d = sprites()
        said = run(d, backend="openai")
        a, b = srv.calls
        assert a["path"] == "/v1/images/generations" and a["auth"] == "Bearer " + SECRET
        assert {k: v for k, v in a["json"].items() if k != "prompt"} == {
            "model": "qwen/edit", "size": "832x1248", "background": "transparent", "output_format": "png"}, a["json"]
        assert b["path"] == "/v1/images/edits" and b["raw"].count(b'name="image"; filename=') == 2, b["raw"][:2000]
        assert b"Content-Type: image/png" in b["raw"] and b"Content-Type: image/jpeg" in b["raw"] and png_bytes("JPEG") in b["raw"]
        for field, value in (("model", "qwen/edit"), ("size", "832x1248"), ("prompt", side(d, "b")["prompt"])):
            assert f'name="{field}"\r\n\r\n{value}\r\n'.encode() in b["raw"], field
        assert "does not say whether its model can draw one" in said and "cost:" not in said and "cost" not in side(d, "a"), said
        assert side(d, "a")["model"] == "qwen/edit"
        os.environ.pop("PRAX_IMAGE_KEY")  # a server without a key, that lists no models and answers with a link
        srv.listing, srv.answer, srv.calls[:] = (404, {"detail": "Not Found"}), (200, {"data": [{"url": srv.url + "/pic"}]}), []
        d = sprites(assets=BASE_AND_COPY[:1])
        assert "the model is not checked" in run(d, backend="openai") and "model" not in srv.calls[0]["json"]
        assert side(d, "a")["model"] is None and [c["auth"] for c in srv.calls] == [None, None]
        srv.listing = (501, b"Unsupported method")
        assert "the model is not checked" in run(sprites(assets=BASE_AND_COPY[:1]), backend="openai", model="m") and srv.calls[2]["json"]["model"] == "m"
        os.environ["PRAX_IMAGE_KEY"], srv.calls[:] = "e", []  # a one-letter dummy key must not eat the picture
        srv.listing, srv.answer = (200, {"data": [{"id": "q"}]}), picture()
        d = sprites(assets=BASE_AND_COPY[:1])
        assert "finished" in run(d, backend="openai") and open(prax.out_png(d, "a"), "rb").read() == png_bytes()
    with_images(f)


def test_run_stops_before_the_first_paid_call():
    def f(srv, run):
        srv.answer = picture()
        d = sprites()
        for opts, want in (({"model": "g/full"}, "Codex picks its own"), ({"backend": "x"}, "no backend 'x'"),
                           ({"backend": "openrouter"}, "name a model"),
                           ({"backend": "openrouter", "model": "g/ful"}, "no image model 'g/ful'; close: g/full"),
                           ({"backend": "openrouter", "model": "g/plain"}, "g/plain takes no reference pictures; not so: b (2)"),
                           ({"backend": "openrouter", "model": "g/edit"}, "g/edit takes 1 to 1 reference pictures; not so: a (0)"),
                           ({"backend": "openrouter", "model": "g/vector", "only": "a"}, "only with svg"),
                           ({"backend": "openai", "model": "nope"}, "has no model 'nope', only qwen/edit")):
            said = run(d, **opts)
            assert "EXIT" in said and want in said, (opts, said)
        prax.has_pillow = lambda: False
        assert "converting needs Pillow: uv run" in run(d, backend="openrouter", model="g/any")
        plain = sprites(assets=BASE_AND_COPY[:1])
        open(os.path.join(plain, "style.md"), "w").write((SPRITES % "").replace(', "alpha": true', ""))
        assert "EXIT" not in run(plain, backend="openrouter", model="g/plain")  # a PNG for sure: plain python3 is enough
        assert len(srv.calls) == 1
        d = sprites()
        open(os.path.join(d, "ref.jpg"), "w").write("<html>")
        assert "ref.jpg is not a PNG, JPEG or WebP" in run(d, backend="openrouter", model="g/full")
        srv.listing = (401, {"error": "bad key " + SECRET})
        assert "refused the key (HTTP 401): check PRAX_IMAGE_KEY" in run(d, backend="openai")
        os.environ["PRAX_IMAGE_URL"] = "http://me:pass@127.0.0.1/v1"
        assert "not in the address" in run(d, backend="openai")
        os.environ["PRAX_IMAGE_URL"] = "http://127.0.0.1:9/v1"
        assert "nothing answers at http://127.0.0.1:9/v1" in run(d, backend="openai")
        for k, opts in (("PRAX_IMAGE_URL", {"backend": "openai"}), ("OPENROUTER_API_KEY", {"backend": "openrouter", "model": "g/full"})):
            os.environ.pop(k)
            assert k + " is not set" in run(d, **opts)
        os.environ["OPENROUTER_API_KEY"] = 'x"\nurl = "http://evil.example'  # must not reach curl's config
        assert "does not look like a key" in run(d, backend="openrouter", model="g/full")
        assert len(srv.calls) == 1 and not os.path.exists(os.path.join(d, "log.tsv"))
        path, os.environ["PATH"] = os.environ["PATH"], d  # neither is a missing Codex a reason to use something else
        try:
            assert "no `codex` command" in run(d)
        finally:
            os.environ["PATH"] = path
    with_images(f)


def test_the_key_is_hidden_where_an_answer_is_shown_and_nowhere_else():
    # review: cutting it out of the raw answer missed a JSON-escaped key, and a dummy key broke pictures, links and states
    def f(srv, run):
        opts = {"backend": "openai"}
        for key in ("aB/7c6", "e", "localhost"):
            os.environ["PRAX_IMAGE_KEY"] = key
            srv.answer = (500, json.dumps({"error": {"message": "x" * 296 + key}}).replace("/", "\\/").encode())
            d = sprites(assets=BASE_AND_COPY[:1])
            run(d, **opts)
            line = open(os.path.join(d, "log.tsv")).read().splitlines()[0].split("\t")[5]
            assert key not in line and line.endswith("***"), line
        os.environ["PRAX_IMAGE_KEY"] = "demo/key"  # under a name nobody expected, or under none
        for code, body in ((500, {"errors": ["bad demo/key"]}), (500, ["bad demo/key"]), (500, "bad demo/key"), (200, {"error": {"code": 0, "message": "bad demo/key"}})):
            srv.answer, d = (code, json.dumps(body).replace("/", "\\/").encode()), sprites(assets=BASE_AND_COPY[:1])
            assert "bad ***" in run(d, **opts) and "demo" not in open(os.path.join(d, "log.tsv")).read(), body
        os.environ["PRAX_IMAGE_KEY"] = SECRET  # a link with the key in it: with_images looks for it on the command line
        listing, srv.listing = srv.listing, (404, {})
        bad = "its link gave HTTP 404)"  # and not the link: it can be signed, or have the key percent-encoded
        for link, want in (("/pic?key=" + SECRET, "finished"), ("/gone?" + "x" * 260 + SECRET, bad), ("/gone?key=" + SECRET.replace("-", "%2D"), bad),
                           ('/pic"\noutput = "injected', "a\tUNSURE")):
            srv.answer, d = (200, {"data": [{"url": srv.url + link}]}), sprites(assets=BASE_AND_COPY[:1])
            assert want in run(d, **opts), link
            assert SECRET[:6] not in open(os.path.join(d, "log.tsv")).read()
        srv.listing = listing
        assert not [n for n in os.listdir(".") if "injected" in n]  # nor can a link add an option to curl's config
        os.environ["PRAX_IMAGE_KEY"] = "e"
        srv.answer = (200, {"data": [], "error": {"code": 400, "message": "Your input was flagged"}})
        assert "BLOCKED" in run(sprites(assets=BASE_AND_COPY[:1]), **opts)
        os.environ["PRAX_IMAGE_KEY"] = "127.0.0.1"
        srv.answer = (200, {"data": [{"url": srv.url + "/pic"}], "usage": {"cost": 1, "note": "127.0.0.1"}})
        d = sprites(assets=BASE_AND_COPY[:1])
        assert "finished" in run(d, **opts) and side(d, "a")["usage"] == {"cost": 1}
        try:
            prax.fal_fail("result", 200, json.dumps({"detail": "bad " + SECRET}))
        except SystemExit as e:
            assert "bad ***" in str(e) and SECRET not in str(e)
    with_images(f)


def test_run_stale_moves_nothing_when_the_backend_is_not_ready():
    def f(srv, run):
        srv.answer = picture()
        d = sprites(assets=BASE_AND_COPY[:1])
        run(d, backend="openrouter", model="g/full")
        json.dump([{"id": "a", "kind": "s", "subject": "other"}], open(os.path.join(d, "assets.json"), "w"))
        assert "EXIT" in run(d, backend="openrouter", model="nope", stale="1") and os.path.exists(prax.out_png(d, "a"))
        srv.key = (401, {"error": {"message": "User not found"}})
        assert "refused the key" in run(d, backend="openrouter", model="g/full", stale="1") and os.path.exists(prax.out_png(d, "a"))
        for srv.key in ((500, json.dumps({"error": {"message": SECRET}}).replace("-", "\\u002d").encode()), (429, {}), (302, {})):
            said = run(d, backend="openrouter", model="g/full", stale="1")
            assert "SECRET" not in said and "EXIT run: OpenRouter could not check the key just now" in said and "try again later" in said, said
            assert os.path.exists(prax.out_png(d, "a")) and len(srv.calls) == 1
        for code in (402, 429, 500, 503):
            srv.listing = (code, {})
            said = run(d, backend="openai", stale="1")
            assert f"EXIT run: the server is not ready (HTTP {code}" in said and os.path.exists(prax.out_png(d, "a")) and len(srv.calls) == 1, said
        srv.key = (200, {})
        assert "redrawing" in run(d, backend="openrouter", model="g/full", stale="1") and len(srv.calls) == 2
    with_images(f)


def test_references_outside_the_project_are_not_uploaded():
    def f(srv, run):
        srv.answer = picture()
        away = tempfile.mkdtemp()
        private = os.path.join(away, "private.png")
        open(private, "wb").write(png_bytes())

        def with_ref(name):
            d = sprites(assets=[THREE[0], {**THREE[1], "refs": [{"from": name, "role": "r"}]}])
            os.symlink(private, os.path.join(d, "link.png"))
            os.symlink(away, os.path.join(d, "dir"))
            os.symlink("ref.jpg", os.path.join(d, "inside.jpg"))
            return d
        for backend in ({"backend": "openrouter", "model": "g/full"}, {"backend": "openai"}, {"backend": "fal", "model": "f/klein", "edit": "f/klein/edit"}):
            for name in (private, "link.png", "dir/private.png", os.path.relpath(private, os.path.realpath(with_ref("x")))):
                said = run(with_ref(name), **backend)
                assert f"EXIT run: b: its reference '{name}' is outside the project" in said and not srv.calls, said
        d = with_ref("a")  # a drawn picture can be a link too
        os.makedirs(os.path.join(d, "out"))
        os.symlink(private, prax.out_png(d, "a"))
        assert "its reference 'a' is outside" in run(d, backend="openai") and not srv.calls
        assert "finished" in run(with_ref("inside.jpg"), backend="openai") and len(srv.calls) == 2
        d = with_ref("inside.jpg")  # inside when it was checked, outside by the time it is sent
        srv.calls[:], path = [], os.path.join(d, "inside.jpg")
        srv.answer = lambda call: (os.remove(path), os.symlink(private, path), picture())[2]
        said = run(d, backend="openai")
        assert "b\tSTOP" in said and "now points outside the project" in said and "not drawn: b" in said and len(srv.calls) == 1, said
        which, prax.shutil.which = prax.shutil.which, lambda name: name
        try:  # Codex runs are as before
            _, specs, assets, _ = prax.load(d)
            assert prax.connect(d, assets, specs, "codex", None, None, None, list(assets.values()))["backend"] == "codex"
        finally:
            prax.shutil.which = which
    with_images(f)


def test_run_warns_of_what_the_model_cannot_do():
    def f(srv, run):
        srv.answer = picture()
        d = sprites(assets=BASE_AND_COPY[:1])
        said = run(d, backend="openrouter", model="g/plain")
        assert "kind s: g/plain draws the background in magenta (#ff00ff), and run cuts it out" in said and "has 1:1 at the nearest" in said, said
        assert "background" not in srv.calls[0]["json"] and srv.calls[0]["json"]["aspect_ratio"] == "1:1"
    with_images(f)


def cutout_truth():
    """A small figure with what a cut finds hard: a gap between arm and body, thin lines, a pink scarf and purple hair at
    the edge, antialiased all over."""
    big = Image.new("RGBA", (960, 1440))
    d = ImageDraw.Draw(big)
    d.ellipse((330, 120, 630, 420), fill=(128, 60, 190, 255))  # hair
    d.rectangle((360, 420, 600, 1300), fill=(60, 90, 70, 255), outline=(15, 15, 20, 255), width=24)
    d.arc((560, 480, 860, 900), 250, 110, fill=(200, 150, 110, 255), width=60)  # the arm: a gap inside it
    d.polygon([(360, 430), (140, 560), (180, 640), (360, 520)], fill=(255, 105, 180, 255))  # scarf
    for i in range(6):
        d.line((400 + 40 * i, 140, 360 + 60 * i, 24), fill=(30, 20, 20, 255), width=10)
    return big.resize((240, 360), Image.BOX)


def on_colour(im, colour, noise=0, jpeg=0):
    """A sprite on a colour, as a model would send it; its bytes."""
    import io
    out = Image.new("RGB", im.size, colour)
    out.paste(im, mask=im.getchannel("A"))
    if noise:
        grain = Image.merge("RGB", [Image.effect_noise(im.size, noise) for _ in range(3)])
        out = ImageChops.add(out, grain, 1, -128)
    b = io.BytesIO()
    out.save(b, "JPEG", quality=jpeg) if jpeg else out.save(b, "PNG")
    return b.getvalue()


def test_the_cut_finds_the_background_and_keeps_the_subject():
    from PIL import ImageFilter, ImageStat
    truth, tmp = cutout_truth(), tempfile.mkdtemp()
    src, dst, ta = os.path.join(tmp, "src"), os.path.join(tmp, "cut.png"), truth.getchannel("A")
    inside = ta.point(lambda v: 255 if v == 255 else 0).filter(ImageFilter.MinFilter(3))
    outside = ta.point(lambda v: 255 if v == 0 else 0).filter(ImageFilter.MinFilter(3))
    for key, colour in (("ff00ff", (255, 0, 255)), ("ff00ff", (238, 18, 226)), ("00ff00", (14, 240, 30))):
        for noise, jpeg in ((0, 0), (4, 0), (4, 85)):
            open(src, "wb").write(on_colour(truth, colour, noise, jpeg))
            found, why = prax.cut_out(src, [key], dst)
            assert not why and max(abs(a - b) for a, b in zip(prax.rgb_of(found), colour)) <= 3, (found, why)
            cut = Image.open(dst)
            a = cut.getchannel("A")
            assert cut.mode == "RGBA" and a.getpixel((190, 172)) == 0, "the gap between arm and body"
            assert a.getpixel((60, 135)) == 255 and a.getpixel((120, 60)) == 255, "the pink scarf and the purple hair"
            lost, left = ImageChops.multiply(inside, a.point(lambda v: 255 * (v < 200))), ImageChops.multiply(outside, a.point(lambda v: 255 * (v > 55)))
            assert lost.histogram()[255] < 0.003 * inside.histogram()[255] and left.histogram()[255] < 0.001 * outside.histogram()[255], (colour, noise, jpeg, lost.histogram()[255], left.histogram()[255])
            assert any(a.histogram()[40:215]), "soft edges"
            for back in ((0, 0, 0), (255, 255, 255)):  # what a player sees: no rim of the key's colour
                seen, want = (Image.composite(im.convert("RGB"), Image.new("RGB", im.size, back), im.getchannel("A")) for im in (cut, truth))
                off = ImageStat.Stat(ImageChops.difference(seen, want)).mean
                assert max(off) < (4 if jpeg else 3), (colour, noise, jpeg, back, off)


def test_the_cut_opens_a_gap_one_pixel_wide():
    # review: what hid single noisy pixels in a subject also closed every enclosed gap under three pixels
    tmp = tempfile.mkdtemp()
    src, dst = os.path.join(tmp, "src"), os.path.join(tmp, "cut.png")
    im = Image.new("RGB", (120, 120), (255, 0, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((20, 20, 99, 99), fill=(10, 10, 10))
    d.rectangle((40, 30, 40, 89), fill=(255, 0, 255))
    d.rectangle((60, 30, 61, 89), fill=(255, 0, 255))
    im.putpixel((80, 60), (255, 0, 255))  # grain
    im.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst) == ("ff00ff", "")
    a = Image.open(dst).getchannel("A")
    assert a.getpixel((40, 60)) == a.getpixel((60, 60)) == a.getpixel((61, 60)) == 0 and a.getpixel((80, 60)) == a.getpixel((50, 60)) == 255


def test_the_cut_takes_the_shade_the_model_drew():
    # live test, 2026-12-21: beside a muted palette Klein's flat magenta was cc3e6f, and rust hair on it came out with olive edges
    tmp = tempfile.mkdtemp()
    src, dst = os.path.join(tmp, "src"), os.path.join(tmp, "cut.png")
    im = Image.new("RGBA", (200, 200))
    ImageDraw.Draw(im).ellipse((40, 40, 160, 160), fill=(176, 92, 48, 255), outline=(12, 8, 8, 255), width=3)
    for key, colour in (("ff00ff", (204, 62, 111)), ("00ff00", (60, 170, 80))):
        open(src, "wb").write(on_colour(im, colour))
        assert prax.cut_out(src, [key], dst) == ("%02x%02x%02x" % colour, "")
        cut = Image.open(dst)
        assert cut.getpixel((5, 5))[3] == 0
        for x in range(43, 60):  # right behind the outline
            assert max(abs(a - b) for a, b in zip(cut.getpixel((x, 100)), (176, 92, 48, 255))) <= 6, (key, x, cut.getpixel((x, 100)))
    coat = Image.new("RGB", (200, 200), (255, 0, 255))  # review: a coat of a shade of magenta that reaches the border made it "not even"
    ImageDraw.Draw(coat).rectangle((40, 100, 159, 199), fill=(120, 0, 40))
    coat.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst) == ("ff00ff", "") and Image.open(dst).getpixel((100, 199)) == (120, 0, 40, 255)
    open(src, "wb").write(on_colour(im, (203, 62, 112)))
    speck = Image.open(src).convert("RGB")  # live test: the corner Klein drew, which stayed as a speck
    speck.putpixel((199, 0), (211, 112, 146))
    speck.putpixel((198, 0), (215, 83, 130))
    speck.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst)[1] == "" and Image.open(dst).getchannel("A").getbbox() == im.getchannel("A").getbbox()
    hair = Image.new("RGB", (200, 200), (204, 62, 111))  # review: rust on that shade is faint, but thin hair of it is no speck
    ImageDraw.Draw(hair).rectangle((20, 80, 79, 139), fill=(10, 10, 10))
    ImageDraw.Draw(hair).rectangle((80, 100, 159, 103), fill=(176, 92, 48))
    ImageDraw.Draw(hair).line((80, 120, 159, 120), fill=(176, 92, 48))
    ImageDraw.Draw(hair).rectangle((149, 49, 151, 51), fill=(176, 92, 48))  # nor is a spark with a dark heart
    hair.putpixel((150, 50), (10, 10, 10))
    hair.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst)[1] == ""
    assert all(Image.open(dst).getpixel((x, y))[3] > 128 for x in (149, 150, 151) for y in (49, 50, 51))  # what bake counts
    assert all(Image.open(dst).getpixel((x, y))[3] > 100 for x in range(82, 158) for y in (101, 102, 120))  # a speck went to 0
    tip = Image.new("RGB", (200, 200), (203, 62, 112))  # live test: a lock that fades into the background between its outlines came out green
    ImageDraw.Draw(tip).rectangle((60, 20, 139, 100), fill=(176, 101, 58))
    ImageDraw.Draw(tip).rectangle((96, 100, 104, 180), fill=(10, 4, 2))
    ImageDraw.Draw(tip).rectangle((98, 100, 102, 180), fill=(168, 72, 85))
    tip.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst)[1] == ""
    green = [p for p in Image.open(dst).getdata() if p[3] > 16 and p[1] > max(p[0], p[2]) + 20]
    assert not green, green[:3]
    gap = Image.new("RGB", (200, 200), (237, 59, 207))  # live test: a small gap that is not quite the shade of the rest, and a darker corner
    ImageDraw.Draw(gap).rectangle((60, 60, 139, 139), fill=(200, 40, 30), outline=(0, 0, 0))
    ImageDraw.Draw(gap).rectangle((90, 90, 100, 100), fill=(223, 69, 205), outline=(0, 0, 0))
    ImageDraw.Draw(gap).rectangle((0, 193, 6, 199), fill=(215, 45, 181))
    gap.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst)[1] == ""
    cut = Image.open(dst)
    assert cut.getpixel((95, 95))[3] == 0 and cut.getchannel("A").getbbox() == (60, 60, 140, 140)
    assert cut.getpixel((60, 100)) == (0, 0, 0, 255) == cut.getpixel((100, 139)), "review: a thin black outline took on the red behind it"
    ImageDraw.Draw(gap).rectangle((0, 150, 30, 199), fill=(215, 45, 181))  # review: a wide blotch came out opaque
    gap.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst)[1] == "" and Image.open(dst).getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox() == (60, 60, 140, 140)
    glass = Image.new("RGB", (200, 200), (245, 8, 245))  # a sprite of the ground truth: its pink is 20 off the background
    ImageDraw.Draw(glass).rectangle((60, 60, 139, 139), fill=(247, 28, 233), outline=(30, 0, 40), width=4)
    glass.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst)[1] == "" and Image.open(dst).getpixel((100, 100)) == (247, 28, 233, 255)
    soft = Image.new("RGB", (200, 200), (169, 76, 119))  # review: a soft green on Klein's muted magenta went half transparent all over
    ImageDraw.Draw(soft).rectangle((60, 60, 75, 139), fill=(96, 128, 96))
    soft.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst)[1] == "" and Image.open(dst).getpixel((67, 100)) == (96, 128, 96, 255)
    assert min(Image.open(dst).getchannel("A").crop((60, 60, 76, 140)).getdata()) > 200
    two = Image.new("RGB", (200, 200), (204, 62, 136))  # review: one background, half of it past the distance that counts as magenta
    two.paste((204, 62, 126), (0, 100, 200, 200))
    ImageDraw.Draw(two).rectangle((60, 60, 139, 139), fill=(10, 10, 10))
    two.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst)[1] == "" and Image.open(dst).getchannel("A").histogram()[0] == 200 * 200 - 80 * 80
    three = Image.new("RGB", (400, 400), (204, 62, 136))  # and a stripe that those past it must not outvote
    three.paste((204, 62, 134), (0, 200, 400, 400))
    three.paste((204, 62, 160), (0, 168, 400, 232))
    ImageDraw.Draw(three).rectangle((120, 120, 279, 279), fill=(10, 10, 10))
    three.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst)[1] == "" and Image.open(dst).getchannel("A").histogram()[0] == 400 * 400 - 160 * 160
    band = Image.new("RGB", (400, 400), (204, 62, 136))  # nor may those of the key's own
    band.paste((204, 62, 112), (0, 164, 400, 236))
    ImageDraw.Draw(band).rectangle((170, 100, 229, 399), fill=(150, 90, 205))
    band.save(src, "PNG")
    assert prax.cut_out(src, ["ff00ff"], dst)[1] == "" and Image.open(dst).getpixel((50, 200))[3] == 0
    half = Image.new("RGB", (200, 200), (255, 0, 135))  # two colours with the key right between them: no pixel is near their middle
    half.paste((135, 0, 255), (0, 100, 200, 200))
    half.save(src, "PNG")
    assert "is not even" in prax.cut_out(src, ["ff00ff"], dst)[1]
    for key, colour in (("ff00ff", (210, 40, 40)), ("ff00ff", (240, 200, 220)), ("ff00ff", (128, 128, 128)), ("00ff00", (200, 200, 40)), ("808080", (255, 0, 0))):
        open(src, "wb").write(on_colour(im, colour))
        assert "the background is not" in prax.cut_out(src, [key], dst)[1], (key, colour)


def test_the_cut_leaves_what_is_no_flat_key_colour():
    truth, tmp = cutout_truth(), tempfile.mkdtemp()
    src, dst = os.path.join(tmp, "src"), os.path.join(tmp, "cut.png")
    slope = Image.linear_gradient("L").resize(truth.size)
    scene = Image.merge("RGB", (slope, Image.new("L", truth.size, 0), slope))
    for picture_, want in ((on_colour(truth, (250, 250, 250)), "is not magenta (#ff00ff)"), (on_colour(truth, (120, 160, 90), 20), "is not magenta"),
                           (png_of(scene), "not even"), (png_of(truth), "transparency of its own")):
        open(src, "wb").write(picture_)
        found, why = prax.cut_out(src, ["ff00ff"], dst)
        assert found is None and want in why and not os.path.exists(dst), (want, why)


def png_of(im):
    import io
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def test_a_prompt_on_a_key_colour_does_not_contradict_itself():
    for words in ("on a transparent background", "Genuine transparent background; no floor", "Transparent background with a real alpha channel, so it fits",
                  "with empty transparent space around it", "the background is fully transparent", "no background", "a transparent PNG", "on transparency",
                  "leave the rest of the picture fully transparent", "transparent space between the arms and torso", "transparent margins all around",
                  "transparent space to the left of it"):
        said = prax.on_key(f"One figure, {words}. Subject: a knight.", "ff00ff")
        assert "transparen" not in said.lower() and "alpha" not in said and "no background" not in said, said
        assert said.lower().count("flat solid magenta (#ff00ff)") == 1 and "One figure" in said and "Subject: a knight." in said, said
        assert "no magenta in the subject" in said and "No shadow, gradient" in said and "whatever the style and its palette say" in said, said
    own = "A bottle of transparent glass, a transparent spaceship, a shield with a semi-transparent area around it and a transparent area in its middle, " \
          "a partly transparent canvas, no background figures"
    said = prax.on_key(own + ", on a transparent background.", "00ff00")
    assert said.startswith(own + ", on a flat solid green (#00ff00) background."), said
    assert (prax.colour("FE01F0"), prax.colour("808080"), prax.colour("ff8000")) == ("magenta (#fe01f0)", "#808080", "#ff8000")  # no white for a grey
    assert "flat solid #808080 background" in prax.on_key("On a transparent background.", "808080") and "white" not in prax.on_key("x", "808080")


KLEIN = {"backend": "fal", "model": "f/klein", "edit": "f/klein/edit"}
CLEAR = '## style\nink.\n\n## kind: s\nspec: {"ar": "2:3", "alpha": true%s}\nbake: {"h": 90}\nPortrait format 2:3, on a transparent background.\n'


def keyed(assets, key=""):
    d = sprites(assets=assets)
    open(os.path.join(d, "style.md"), "w").write(CLEAR % (key and f', "key": "{key}"'))
    return d


def status_of(d):
    return prax.stale(d, *prax.load(d)[::2])


def test_run_keys_a_model_that_draws_no_transparency():
    # a kind with "alpha" failed check on every picture of such a model (Flux Klein, 56 of 69 on OpenRouter)
    import base64

    def f(srv, run):
        came = on_colour(cutout_truth(), (246, 12, 240))
        srv.answer = picture(came)
        copy = {**BASE_AND_COPY[1], "refs": [*BASE_AND_COPY[1]["refs"][:1], {"from": "ref.jpg", "role": "hand"}]}
        d = keyed([BASE_AND_COPY[0], copy])
        said = run(d, **KLEIN)
        a, b = (c["json"] for c in srv.calls)
        assert "magenta (#ff00ff) background" in a["prompt"] and "transparent" not in a["prompt"] and "background" not in a, a
        assert "kind s: f/klein draws the background in magenta (#ff00ff), and run cuts it out" in said and "warn" not in said, said
        rec = side(d, "a")
        assert "on a transparent background" in rec["prompt"] and rec["keyed"] == {
            "key": "ff00ff", "sent": a["prompt"], "raw": rec["keyed"]["raw"], "found": "f60cf0"}, rec
        cut = Image.open(prax.out_png(d, "a"))
        assert cut.mode == "RGBA" and cut.getpixel((0, 0))[3] == 0 and open(prax.raw_png(d, "a"), "rb").read() == came
        assert quiet(prax.check, d, []) == "a\tOK\nb\tOK\n", quiet(prax.check, d, [])
        # the reference that is cut out goes on the key colour, the opaque one as it is, and neither changes on disk
        refs = [base64.b64decode(u.split(",")[1]) for u in b["image_urls"]]
        import io
        first = Image.open(io.BytesIO(refs[0]))
        assert first.mode == "RGB" and first.getpixel((0, 0)) == (255, 0, 255) and refs[1] == open(os.path.join(d, "ref.jpg"), "rb").read()
        assert Image.open(prax.out_png(d, "a")).mode == "RGBA"
        assert prax.library(d)["items"][0]["prompt"] == a["prompt"]  # the page shows what was sent
        # neither keying nor another backend makes a picture stale
        assert status_of(d) == {}
        srv.calls[:] = []
        assert "finished" in run(d, **KLEIN) and "finished" in run(d, backend="openrouter", model="g/full") and not srv.calls
        # a model that can draw transparency is asked for it, with "key" or not; Codex is never keyed
        for key in ("", "00ff00"):
            d, srv.calls[:] = keyed(BASE_AND_COPY[:1], key), []
            run(d, backend="openrouter", model="g/full")
            assert srv.calls[0]["json"]["background"] == "transparent" and "on a transparent background" in srv.calls[0]["json"]["prompt"]
            assert "keyed" not in side(d, "a") and not os.path.exists(prax.raw_png(d, "a"))
        # a server that cannot say: only with a key of the kind's own
        srv.calls[:] = []
        run(keyed(BASE_AND_COPY[:1]), backend="openai")
        srv.answer = picture(on_colour(cutout_truth(), (0, 255, 0), jpeg=90))
        d = keyed(BASE_AND_COPY[:1], "00ff00")
        assert "draws the background in green (#00ff00)" in run(d, backend="openai")
        plain, green = (c["json"] for c in srv.calls)
        assert plain["background"] == "transparent" and "background" not in green and "green (#00ff00)" in green["prompt"], green
        assert Image.open(prax.out_png(d, "a")).getpixel((0, 0))[3] == 0 and Image.open(prax.raw_png(d, "a")).format == "PNG"
        # Pillow is asked for before anything is paid
        srv.calls[:] = []
        from PIL import ImageMath
        new = ImageMath.lambda_eval
        del ImageMath.lambda_eval  # as in Pillow 9
        try:
            assert "needs a newer Pillow" in run(keyed(BASE_AND_COPY[:1]), **KLEIN) and not srv.calls
        finally:
            ImageMath.lambda_eval = new
        prax.has_pillow = lambda: False
        d = keyed(BASE_AND_COPY[:1])
        assert "cutting that out needs Pillow: uv run" in run(d, **KLEIN) and not srv.calls and not os.path.exists(os.path.join(d, "log.tsv"))
    with_images(f)


def test_a_picture_that_cannot_be_cut_is_filed_as_it_came():
    def f(srv, run):
        for came, broken, want in ((on_colour(cutout_truth(), (90, 140, 200)), False, "the background is not magenta (#ff00ff)"),
                                   (on_colour(cutout_truth(), (255, 0, 255)), True, "MemoryError: no room")):
            srv.answer, srv.calls[:] = picture(came), []
            d, cut_out = keyed(BASE_AND_COPY[:1]), prax.cut_out

            def fails(*a):
                raise MemoryError("no room")
            prax.cut_out = fails if broken else cut_out
            try:
                said = run(d, **KLEIN)
            finally:
                prax.cut_out = cut_out
            assert f"a\tok" in said and f"filed as it came, not cut out: {want}" in said and "may have been charged" not in said, said
            assert open(prax.out_png(d, "a"), "rb").read() == came and not os.path.exists(prax.raw_png(d, "a"))
            assert f"no transparent background (not cut out: {want})" in quiet(prax.check, d, [])
            run(d, **KLEIN)
            assert len(srv.calls) == 1 and status_of(d) == {}
            if broken:  # once the cause is gone it is cut without paying
                assert "cut out again" in quiet(prax.rekey, d, []) and quiet(prax.check, d, []) == "a\tOK\n"
                assert open(prax.raw_png(d, "a"), "rb").read() == came and "uncut" not in side(d, "a")["keyed"] and len(srv.calls) == 1
            else:
                assert "left as it is: the background is not magenta" in quiet(prax.rekey, d, [])
                open(os.path.join(d, "out", "a.json"), "w").write('{"id"')  # cut off: check goes on
                assert quiet(prax.check, d, []) == "a\tWARN no transparent background\n", quiet(prax.check, d, [])
    with_images(f)


def test_the_original_stays_with_its_picture():
    def f(srv, run):
        colours = iter([(255, 0, 255), (250, 0, 250), (245, 0, 245), (240, 0, 240)])
        came = []

        def answer(call):
            came.append(on_colour(cutout_truth(), next(colours)))
            return picture(came[-1])
        srv.answer = answer
        d = keyed(BASE_AND_COPY[:1])
        raw, read = prax.raw_png(d, "a"), lambda *p: open(os.path.join(d, *p), "rb").read()
        run(d, **KLEIN)
        dst = prax.put_aside(d, "a", "no")
        assert not os.path.exists(raw) and read("_rejected", "raw", "a.no.png") == came[0]
        prax.put_back(d, "a", dst)
        assert open(raw, "rb").read() == came[0] and not os.path.exists(os.path.join(d, "_rejected", "raw", "a.no.png"))
        prax.verdict(d, "a", "reject", "no")
        run(d, **KLEIN)
        assert open(raw, "rb").read() == came[1] and read("_rejected", "raw", "a.no.png") == came[0]
        json.dump([{"id": "a", "kind": "s", "subject": "other"}], open(os.path.join(d, "assets.json"), "w"))
        run(d, stale="1", **KLEIN)
        assert open(raw, "rb").read() == came[2] and read("_rejected", "raw", "a.stale.png") == came[1]
        for ext in (".png", ".json"):  # moved by hand, as the skill says to, without the original
            os.remove(prax.out_png(d, "a")[:-4] + ext)
        run(d, **KLEIN)
        assert open(raw, "rb").read() == came[3] and read("_rejected", "raw", "a.left.png") == came[2]
        assert [i["id"] for i in prax.library(d)["items"]] == ["a"] and len(prax.library(d)["items"][0]["rejected"]) == 2
        os.remove(prax.out_png(d, "a")[:-4] + ".json")  # a picture from elsewhere takes the place: the original is not its own
        open(os.path.join(d, "new.png"), "wb").write(png_bytes())
        quiet(prax.take, d, "a", os.path.join(d, "new.png"))
        assert not os.path.exists(raw) and "not drawn on a key colour" in quiet(prax.rekey, d, ["a"])
    with_images(f)


def test_a_failed_filing_deletes_no_earlier_original():
    # review: the original of a picture moved by hand went with the files of the one that could not be filed
    def f(srv, run):
        came = [on_colour(cutout_truth(), (255, 0, 255)), on_colour(cutout_truth(), (250, 0, 250))]
        srv.answer, d = picture(came[0]), keyed(BASE_AND_COPY[:1])
        run(d, **KLEIN)
        for ext in (".png", ".json"):
            os.remove(prax.out_png(d, "a")[:-4] + ext)
        srv.answer, real, dump = picture(came[1]), prax.os.replace, prax.json.dump

        sha1 = prax.file_sha1

        def unreadable(path):
            if path == prax.raw_png(d, "a"):
                raise PermissionError("not yours")
            return sha1(path)

        def no_room(src, dst):
            if "left" in dst:
                raise OSError("no room")
            return real(src, dst)

        def no_json(*a, **kw):
            if a and isinstance(a[0], dict) and "keyed" in a[0]:
                raise OSError("no room")
            return dump(*a, **kw)
        try:
            prax.os.replace = no_room
            prax.file_sha1 = unreadable  # what was paid for is told and kept all the same
            said = run(d, **KLEIN)
            prax.file_sha1 = sha1
            assert "a\tSTOP" in said and "may have been charged" in said and "what came is in _rejected/a.unfiled" in said, said
            assert open(prax.raw_png(d, "a"), "rb").read() == came[0]
            prax.os.replace, prax.json.dump = real, no_json
            assert "a\tSTOP" in run(d, **KLEIN)  # past that: only the new one's files go
        finally:
            prax.os.replace, prax.json.dump, prax.file_sha1 = real, dump, sha1
        assert os.listdir(os.path.join(d, "out")) == ["raw"] and os.listdir(os.path.join(d, "out", "raw")) == []
        kept = [open(os.path.join(d, "_rejected", f), "rb").read() for f in sorted(os.listdir(os.path.join(d, "_rejected"))) if "unfiled" in f]
        assert came[1] in kept and open(os.path.join(d, "_rejected", "raw", "a.left.png"), "rb").read() == came[0]
    with_images(f)


def test_a_picture_rejected_while_it_is_cut_again_stays_rejected():
    def f(srv, run):
        srv.answer = picture(on_colour(cutout_truth(), (255, 0, 255)))
        d, cut_out, real = keyed(BASE_AND_COPY[:1]), prax.cut_out, prax.os.replace
        run(d, **KLEIN)
        Image.new("RGBA", (9, 9)).save(prax.out_png(d, "a"))

        def slow(*a):
            got = cut_out(*a)
            prax.verdict(d, "a", "reject", "no")
            return got
        prax.cut_out = slow
        try:
            assert "it changed while it was being cut" in quiet(prax.rekey, d, [])
        finally:
            prax.cut_out = cut_out
        assert not os.path.exists(prax.out_png(d, "a")) and not os.path.exists(prax.raw_png(d, "a"))
        prax.put_back(d, "a", os.path.join(d, "_rejected", "a.no"))
        import threading
        late = threading.Thread(target=prax.verdict, args=(d, "a", "reject", "no"))

        def between(src, dst):  # a verdict in the middle of the filing waits until it is whole
            real(src, dst)
            if dst == prax.out_png(d, "a") and not late.ident:
                late.start()
                late.join(0.3)
                assert late.is_alive()
        prax.os.replace = between
        try:
            assert "cut out again" in quiet(prax.rekey, d, [])
            late.join()
        finally:
            prax.os.replace = real
        assert os.listdir(os.path.join(d, "out")) == ["raw"] and os.path.exists(os.path.join(d, "_rejected", "raw", "a.no.png"))
    with_images(f)


def test_cutting_again_is_free_and_only_the_bake_is_older():
    def f(srv, run):
        srv.answer = picture(on_colour(cutout_truth(), (255, 0, 255)))
        d = keyed([BASE_AND_COPY[0], {**BASE_AND_COPY[1], "refs": BASE_AND_COPY[1]["refs"][:1]}])
        run(d, **KLEIN)
        quiet(prax.bake, d, {})
        _, specs, assets, _ = prax.load(d)
        png, drawn = prax.out_png(d, "a"), side(d, "a")["drawn"]
        good = open(png, "rb").read()
        assert "a\tthe same as before" in quiet(prax.rekey, d, []) and prax.bake_old(d, specs, assets) == {"a": "", "b": ""}
        Image.new("RGBA", (240, 360), (9, 9, 9, 9)).save(png)  # what an older version of the script made of it
        os.utime(prax.baked_png(d, "a"))
        open(os.path.join(d, "style.md"), "w").write(CLEAR % ', "key": "00ff00"')  # a key it was not drawn on: its own still counts
        assert quiet(prax.rekey, d, ["a"]) == "a\tcut out again; bake it again\n" and open(png, "rb").read() == good
        assert prax.bake_old(d, specs, assets) == {"a": "bake older than the drawing", "b": ""}
        assert side(d, "a")["drawn"] == drawn and status_of(d) == {} and len(srv.calls) == 2
        cut_short = {**side(d, "a"), "keyed": {**side(d, "a")["keyed"], "uncut": "MemoryError: "}}
        cut_short["keyed"].pop("found")
        json.dump(cut_short, open(os.path.join(d, "out", "a.json"), "w"))  # the picture was filed, and then the disk was full
        assert "a\tcut out again" in quiet(prax.rekey, d, ["a"]) and "uncut" not in side(d, "a")["keyed"] and side(d, "a")["keyed"]["found"] == "ff00ff"
        open(prax.raw_png(d, "a"), "wb").write(png_bytes())
        assert "a\tleft as it is: its original is gone" in quiet(prax.rekey, d, ["a"]) and open(png, "rb").read() == good
        assert "not in assets.json: x" in quiet(prax.rekey, d, ["x"])
    with_images(f)


def test_lint_knows_a_key_colour():
    for spec, want in (('"alpha": true, "key": "ff00"', "six hex digits"), ('"alpha": true, "key": "#ff00ff"', "six hex digits"), ('"alpha": true, "key": 5', "six hex digits"),
                       ('"key": "00ff00"', "does nothing without"), ('"alpha": true, "key": "00FF00"', "ok")):
        d = project("## kind: s\nspec: {%s}\nx\n" % spec, [{"id": "a", "kind": "s", "subject": "x"}])
        blocks, specs, assets, _ = prax.load(d)
        err, warn = prax.lint(d, blocks, assets, specs)
        assert want in " ".join(err + warn) if want != "ok" else not err + warn, (spec, err, warn)
        assert bool(err) == (want == "six hex digits")


THREE = [{"id": i, "kind": "s", "subject": "x"} for i in "abc"]


def test_api_refusals_stop_wait_or_block():
    openrouter = {"backend": "openrouter", "model": "g/full"}

    def f(srv, run):
        for code, body, want in (
                (401, {"error": {"code": 401, "message": "User not found, key " + SECRET}}, "The key was refused: check OPENROUTER_API_KEY"),
                (402, {"error": {"code": 402, "message": "Insufficient credits"}}, "openrouter.ai/settings/credits"),
                (402, {"error": {"code": 402, "message": "busy", "metadata": {"limit_source": "openrouter_in_flight_budget"}}}, "lower --par"),
                (429, {"error": {"message": "limited and charged"}, "usage": {"cost": 0.1}}, "cost: $0.1000"),
                (403, {"error": {"code": 403, "message": "Key limit exceeded", "metadata": {"limit_source": "openrouter_key_limit"}}}, "spending limit")):
            srv.answer, srv.calls[:] = (code, body), []
            d = sprites(assets=THREE)
            said = run(d, wait="1", **openrouter)  # also under --wait: at once
            assert len(srv.calls) == 1 and want in said and "STOPPED" in said, said
            assert ("not drawn: b, c" in said and "not sent again: a." in said) if "usage" in body else "not drawn: a, b, c" in said, said
            assert "\tSTOP\t" in open(os.path.join(d, "log.tsv")).read()
        # 429: without --wait it stops, with it it waits and goes on
        n = []
        srv.answer, srv.calls[:] = (lambda call: n.append(1) or ((429, {"error": {"message": "Rate limit"}}) if len(n) < 3 else picture())), []
        d = sprites(assets=THREE)
        said = run(d, **openrouter)
        assert "run again later, or with --wait" in said and len(srv.calls) == 1, said
        said = run(d, wait="1", **openrouter)
        assert said.count("waiting 1s, 3 left") == 1 and "finished" in said and len(srv.calls) == 5, said
        # an entry added during the wait was never checked against the model: it is for the next run
        d, n = sprites(assets=THREE[:1]), []
        os.makedirs(os.path.join(d, "out"))
        open(prax.out_png(d, "c"), "wb").write(png_bytes())  # drawn before, and rejected by a person during the wait
        json.dump(THREE[:1] + THREE[2:], open(os.path.join(d, "assets.json"), "w"))
        more = lambda: os.remove(prax.out_png(d, "c")) or json.dump(THREE[:1] + [{**BASE_AND_COPY[1], "refs": []}],
                                 open(os.path.join(d, "assets.json"), "w"))
        srv.answer, srv.calls[:] = (lambda call: n.append(1) or ((more(), (429, {}))[1] if len(n) < 2 else picture())), []
        said = run(d, wait="1", **openrouter)
        assert "finished" in said and len(srv.calls) == 2 and not os.path.exists(prax.out_png(d, "b")), said
        # drawn, then rejected during the wait: not paid for a second time by the same run
        d, n = sprites(assets=THREE[:2]), []
        srv.answer, srv.calls[:] = (lambda call: n.append(1) or ((os.remove(prax.out_png(d, "a")), (429, {}))[1] if len(n) == 2 else picture())), []
        assert "finished" in run(d, wait="1", **openrouter) and len(srv.calls) == 3 and not os.path.exists(prax.out_png(d, "a"))
        # moderation that is down is not a refusal
        srv.answer = (500, {"error": {"message": "Moderation service unavailable"}})
        assert "BLOCKED" not in run(sprites(assets=THREE[:1]), **openrouter)
        # moderation: logged BLOCKED, never asked again
        srv.answer = lambda call: (403, {"error": {"code": 403, "message": "Your input was flagged", "metadata": {"flagged_input": "x"}}}) \
            if len(srv.calls) == 1 else picture()
        srv.calls[:] = []
        d = sprites(assets=THREE)
        said = run(d, **openrouter) + run(d, **openrouter)
        assert "a\tBLOCKED" in said and len(srv.calls) == 3 and "finished" in said, said
        assert prax.os.path.exists(prax.out_png(d, "c")) and not prax.os.path.exists(prax.out_png(d, "a"))
        # a plain failure is tried twice, and is no usage limit: --wait does not wait it out
        srv.answer, srv.calls[:] = (502, {"error": {"message": "boom"}}), []
        said = run(sprites(assets=THREE[:1]), wait="60", **openrouter)
        assert len(srv.calls) == 2 and "only failures, the last one: HTTP 502: boom" in said, said
        # two tries over the whole run, not two after every limit; being turned away is not a try
        for codes, count, sent in (([502, 502, 429, 200], 2, 4), ([429, 429, 502, 429, 502, 502], 1, 5), ([429, 502, 200], 1, 3)):
            left = list(codes)
            srv.answer, srv.calls[:] = (lambda call: picture() if left[0] == 200 else (left.pop(0), {"error": {"message": "no"}})), []
            d = sprites(assets=THREE[:count])
            said = run(d, wait="1", **openrouter)
            assert len(srv.calls) == sent and "waiting 1s" in said, (codes, said)
            assert os.path.exists(prax.out_png(d, "ab"[count - 1])) == (200 in codes) and (count == 1 or "not drawn: a" in said), said
    with_images(f)


def test_a_request_that_may_have_been_charged_is_not_sent_again():
    import time
    openrouter = {"backend": "openrouter", "model": "g/any"}

    def f(srv, run):
        prax.API_TIMEOUT = 1
        srv.answer = lambda call: (time.sleep(2.5), picture())[1] if len(srv.calls) == 1 else picture()
        d = sprites(assets=THREE)
        said = run(d, wait="1", **openrouter)
        assert "a\tUNSURE" in said and "may have been charged" in said and "not sent again: a." in said and len(srv.calls) == 3, said
        prax.API_TIMEOUT = 30
        for answer, want in (((524, {"error": {"message": "timed out"}}), "HTTP 524"), ((200, b"<html>"), "<html>"),
                             ((200, {"data": []}), "HTTP 200"), ((500, {"error": {"message": "failed late"}, "usage": {"cost": "0.1"}}), "failed late"), (picture(png_bytes()[:30]), "cut off"),
                             (picture(b"not a picture", cost=0.5), "cannot be filed")):
            srv.answer, srv.calls[:] = answer, []
            d = sprites(assets=THREE[:1])
            said = run(d, wait="1", **openrouter)
            assert "a\tUNSURE" in said and want in said and len(srv.calls) == 1, said
        assert "cost: $0.5000" in said and [open(p, "rb").read() for p in glob.glob(os.path.join(d, "_rejected", "a.unfiled-*.bin"))] == [b"not a picture"]
        # sent again only when the docs say it is free; a gateway's 5xx may come after the picture was drawn
        own, fal = {"backend": "openai"}, {"backend": "fal", "model": "f/klein"}
        for opts, code, state in ((openrouter, 502, "FAIL"), (openrouter, 400, "FAIL"), (openrouter, 500, "UNSURE"), (openrouter, 520, "UNSURE"),
                                  (own, 500, "UNSURE"), (own, 502, "UNSURE"), (own, 520, "UNSURE"), (own, 400, "FAIL"), (own, 503, "LIMIT"), (own, 529, "LIMIT"),
                                  (fal, 500, "FAIL"), (fal, 502, "FAIL"), (fal, 400, "UNSURE"), (fal, 504, "UNSURE")):
            srv.answer, srv.calls[:] = (code, b"oh no"), []
            assert f"a\t{state}\t" in run(sprites(assets=THREE[:1]), **opts) and len(srv.calls) == (2 if state == "FAIL" else 1), (opts, code)
        srv.answer, srv.calls[:] = (200, {"error": {"code": 400, "message": "broke off"}}), []  # after the model had started
        assert "a\tUNSURE" in run(sprites(assets=THREE[:1]), **openrouter) and len(srv.calls) == 1
        for opts in (openrouter, own, fal):
            for code in (429, 500, 502, 503):
                srv.answer, srv.calls[:] = (200, {"error": {"code": code, "message": "moderation broke off"}}), []
                assert "a\tUNSURE" in run(sprites(assets=THREE[:1]), wait="1", **opts) and len(srv.calls) == 1, (opts, code)
        # no room for the next request's files: it is not sent, and the totals still come
        room, srv.answer, srv.calls[:], d = prax.Scratch, picture(cost=0.5), [], sprites(assets=THREE)

        def no_room():
            if srv.calls:
                raise OSError(28, "No space left on device")
            return room()
        prax.Scratch = no_room
        try:
            said = run(d, **openrouter)
        finally:
            prax.Scratch = room
        clean, srv.calls[:] = prax.tempfile.TemporaryDirectory.cleanup, []
        prax.tempfile.TemporaryDirectory.cleanup = lambda self: (clean(self), no_room())  # after the request: it was sent
        try:
            assert "a\tok" in run(sprites(assets=THREE[:1]), **openrouter)
        finally:
            prax.tempfile.TemporaryDirectory.cleanup = clean
        assert "a\tok" in said and "b\tSTOP" in said and "cost: $0.5000" in said and len(srv.calls) == 1, said
        assert "\tSTOP\t" in open(os.path.join(d, "log.tsv")).read()
        # three failures in a row end the run, also when a fourth request met a limit before or after them
        give_up, prax.RUN_GIVE_UP = prax.RUN_GIVE_UP, 1
        for first in ("limit", "failures"):
            def mixed(call):
                limit = "who3" in call["json"]["prompt"]
                time.sleep(0 if limit == (first == "limit") else 0.5)
                return (429, {}) if limit else (500, {"error": {"message": "boom"}})
            srv.answer, srv.calls[:] = mixed, []
            said = run(sprites(assets=[{"id": f"n{i}", "kind": "s", "subject": f"who{i}"} for i in range(6)]), wait="1", par="4", **openrouter)
            assert "STOPPED (three failures in a row" in said and "waiting" not in said and "n3\tLIMIT" in said, (first, said)
        prax.RUN_GIVE_UP = give_up
        # no log, no more paying, but the totals still come
        srv.calls[:], d = [], sprites(assets=THREE)
        srv.answer = lambda call: (os.mkdir(os.path.join(d, "log.tsv")), picture(cost=0.5))[1]
        said = run(d, **openrouter)
        assert "STOPPED (log.tsv cannot be written" in said and "cost: $0.5000" in said and len(srv.calls) == 1, said
        record, srv.answer, srv.calls[:] = prax.record, picture(cost=0.5), []
        d, full = sprites(assets=THREE), sprites(assets=THREE)
        open(os.path.join(full, "_rejected"), "w")  # nothing can be kept there either
        prax.record = lambda proj, a, *rest, **kw: (os.makedirs(os.path.join(proj, "out")), open(prax.out_png(proj, "a"), "w"),
                                                   open(prax.out_png(proj, "a")[:-4] + ".json", "w").write("{"), 1 / 0)
        try:
            said = run(d, **openrouter)
            srv.calls[:] = []
            worse = run(full, **openrouter)
        finally:
            prax.record = record
        assert "STOPPED" in worse and "what came is in a.unfiled-" in worse and "not sent again: a." in worse and not os.listdir(os.path.join(full, "out")), worse
        assert "STOPPED" in said and "not sent again: a." in said and len(srv.calls) == 1 and "cost: $0.5000" in said and not os.listdir(os.path.join(d, "out")), said
        assert open(glob.glob(os.path.join(d, "_rejected", "a.unfiled-*.png"))[0], "rb").read() == png_bytes()
        def full(*_):
            raise OSError(28, "No space left on device")
        conv, prax.converted, srv.answer, srv.calls[:] = prax.converted, full, picture(png_bytes("JPEG")), []
        try:
            said = run(sprites(assets=THREE), **openrouter)  # the temporary folder's disk
        finally:
            prax.converted = conv
        assert "a\tSTOP" in said and "not sent again: a." in said and "what came is in _rejected/" in said and len(srv.calls) == 1, said
        srv.answer, srv.calls[:] = (200, {"data": []}), []
        run(sprites(assets=[{**THREE[0], "id": f"n{i}"} for i in range(9)]), **openrouter)
        assert len(srv.calls) == 3  # three in a row: something is wrong, do not pay for the other six
    with_images(f)


def test_a_reference_is_not_sent_half_written():
    import base64, time

    def f(srv, run):
        srv.answer = picture()
        whole = png_bytes()
        record = prax.record

        def slow(proj, a, version, src, *rest, **kw):
            if a["id"] == "a":
                open(prax.out_png(proj, "a"), "wb").write(whole[:20])
                time.sleep(1)
            return record(proj, a, version, src, *rest, **kw)
        d = sprites(assets=[THREE[0], THREE[2], {**THREE[1], "refs": [{"from": "a", "role": "r"}]}])
        os.makedirs(os.path.join(d, "out"))
        prax.record = slow
        try:
            run(d, par="2", backend="openrouter", model="g/full")  # c is done first, and leaves room for b
        finally:
            prax.record = record
        sent = [c["json"]["input_references"][0]["image_url"]["url"] for c in srv.calls if "input_references" in c["json"]]
        assert [base64.b64decode(u.split(",")[1]) for u in sent] == [whole]
    with_images(f)


def test_record_notices_a_full_disk():
    import resource
    d, src = sprites(), os.path.join(tempfile.mkdtemp(), "x.png")
    open(src, "wb").write(b"x" * 100)
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, (300, hard))  # the picture fits, its json does not
    try:
        prax.record(d, BASE_AND_COPY[0], "v", src, "p" * 400)
    except OSError:
        pass
    else:
        raise AssertionError("a cut-off json passed for a whole one")
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, (soft, hard))


def test_an_api_picture_is_always_filed_as_png():
    def f(srv, run):
        srv.answer = picture(png_bytes("WEBP"))
        d = sprites(assets=BASE_AND_COPY[:1])
        assert "finished" in run(d, backend="openrouter", model="g/any")
        assert open(prax.out_png(d, "a"), "rb").read(8) == b"\x89PNG\r\n\x1a\n" and Image.open(prax.out_png(d, "a")).size == (8, 12)
    with_images(f)


def test_run_draws_through_fal():
    klein = {"backend": "fal", "model": "f/klein", "edit": "f/klein/edit"}

    def f(srv, run):
        srv.answer = (200, {"images": [{"url": srv.url + "/pic"}], "has_nsfw_concepts": [False]})
        d = sprites(klein)
        said = run(d)
        a, b = [c for c in srv.calls if c["path"] != "/pic"]
        assert (a["path"], b["path"]) == ("/run/f/klein", "/run/f/klein/edit") and a["auth"] == b["auth"] == "Key " + SECRET
        assert {k: v for k, v in a["json"].items() if k != "prompt"} == {"image_size": {"width": 832, "height": 1248}, "output_format": "png"}, a["json"]
        assert [u.split(",")[0] for u in b["json"]["image_urls"]] == ["data:image/png;base64", "data:image/jpeg;base64"]
        assert all(c["auth"] is None for c in srv.calls if c["path"] == "/pic")  # the key does not go to the file host
        assert (side(d, "a")["model"], side(d, "b")["model"], side(d, "b")["cost"]) == ("f/klein", "f/klein/edit", 0.015)
        assert [l.split("\t")[6:] for l in open(os.path.join(d, "log.tsv")).read().splitlines()] == [["fal", "f/klein", "0.015"], ["fal", "f/klein/edit", "0.015"]]
        assert "f/klein/edit: $0.01 per megapixels" in said and "cost: $0.0300" in said and "draws the background in magenta" in said, said
        # before paying: the second endpoint, its limit, what is no image model, the key
        n, d = len(srv.calls), sprites()
        for opts, want in (({"model": "f/klein"}, "f/klein takes no reference pictures; not so: b (2). Name the endpoint"),
                           ({}, "name the fal model for entries without references (a)"), ({"model": "f/nope"}, "fal has no image model 'f/nope'"),
                           ({"model": "../x"}, "no image model"),
                           ({"model": "f/one", "only": "a"}, "also needs image_url"), ({"model": "f/klein", "edit": "f/pair"}, "f/pair takes 3 to 99"),
                           ({"model": "f/bare"}, "f/bare takes no reference pictures"), ({"model": "f/video", "only": "a"}, "does not draw a picture from a prompt")):
            assert want in run(d, backend="fal", **opts), (opts, want)
        assert "only fal has a second model" in run(d, backend="openrouter", model="g/full", edit="g/full")
        more = {**BASE_AND_COPY[1], "refs": [{"from": "a", "role": "1"}, {"from": "ref.jpg", "role": "2"}, {"from": "r2.jpg", "role": "3"}]}
        d = sprites(klein, [BASE_AND_COPY[0], more])
        open(os.path.join(d, "r2.jpg"), "wb").write(png_bytes("JPEG"))
        assert "takes 1 to 2 reference pictures; not so: b (3)" in run(d)
        os.environ["FAL_KEY"] = "wrong"
        assert "fal refused the key (HTTP 401): check FAL_KEY" in run(d, only="a")
        os.environ["FAL_KEY"] = SECRET
        assert len(srv.calls) == n
        assert "finished" in run(sprites(assets=BASE_AND_COPY[:1]), backend="fal", model="f/pair")  # no refs at all is fine there
        for style, want in ((SPRITES % "", "finished"), ("## kind: s\nx\n", 'needs aspect_ratio, which run does not send for kind s (an "ar"')):
            assert want in run(project(style, BASE_AND_COPY[:1]), backend="fal", model="f/shape")
        # a model with named shapes and a real alpha channel
        d, srv.calls[:] = sprites(assets=BASE_AND_COPY[:1]), []
        assert "wants 2:3; f/banana has 3:4 at the nearest" in run(d, backend="fal", model="f/banana")
        assert {k: v for k, v in srv.calls[0]["json"].items() if k != "prompt"} == {"aspect_ratio": "3:4", "background": "transparent", "output_format": "png"}
        # its refusals
        for answer, state, want, sent in (
                ((403, {"detail": "User is locked. Reason: Exhausted balance."}), "STOP", prax.FAL_BILLING, 1),
                ((422, {"detail": [{"type": "content_policy_violation", "msg": "Your prompt was blocked", "input": "x" * 999}]}), "BLOCKED", "was blocked", 1),
                ((422, {"detail": [{"type": "missing", "msg": "Field required", "input": "moderation"}]}), "UNSURE", "missing: Field required", 1),
                ((422, {"detail": [{"type": "missing", "input": {"prompt": "a sign reading moderation"}}]}), "UNSURE", "missing", 1),
                ((200, {"images": [{"url": srv.url + "/pic"}], "has_nsfw_concepts": [True]}), "BLOCKED", "sent a black one", 1),
                ((200, {"images": [{"url": srv.url + "/gone"}]}), "UNSURE", "its link gave HTTP 404", 1),
                ((500, {"detail": "Internal"}), "FAIL", "HTTP 500", 2)):
            srv.listing, srv.answer, srv.calls[:] = (404, {}), answer, []
            d = sprites(klein, BASE_AND_COPY[:1])
            said = run(d, wait="1")
            assert f"a\t{state}\t" in said and want in said and len(srv.calls) == sent, (said, srv.calls)
            assert not os.path.exists(prax.out_png(d, "a"))
        srv.charge, prices = True, prax.FAL_API  # billed, at a price nobody knows: still not sent again
        for code in (0, 429, 500):  # the price list is also what checks the key
            prax.FAL_API, srv.listing, srv.calls[:] = srv.url + "/down" if code else "http://127.0.0.1:1", (code, {}), []
            assert "fal could not check the key just now" in run(sprites(klein, BASE_AND_COPY[:1])) and not srv.calls
        prax.FAL_API, srv.listing = srv.url + "/noprices", (404, {})
        for code in (500, 503):
            srv.answer, srv.calls[:] = (code, {"detail": "late"}), []
            said = run(sprites(klein, BASE_AND_COPY[:1]), wait="1")
            assert "price not known" in said and "not sent again: a." in said and len(srv.calls) == 1, said
        prax.FAL_API = prices
    with_images(f)


def test_which_models_a_run_uses():
    spec = {"style": {"backend": "fal", "model": "f/m", "edit": "f/e", "quality": "low"}}
    for args, want in (({}, ("fal", "f/m", "f/e", "low")), ({"edit": "f/x"}, ("fal", "f/m", "f/x", "low")), ({"model": "f/x"}, ("fal", "f/x", None, None)),
                       ({"quality": "high"}, ("fal", "f/m", "f/e", "high")), ({"model": "f/x", "quality": "high"}, ("fal", "f/x", None, "high")),
                       ({"backend": "openai"}, ("openai", None, None, None)), ({"backend": "codex"}, ("codex", None, None, None))):
        assert prax.backend_of(spec, args) == want, args


def test_run_sends_the_quality_a_project_chose():
    # 2026-12-24: OpenAI's models on OpenRouter bill by output token, and without a quality they pick it, and so the price
    def f(srv, run):
        srv.answer = picture(cost=0.01)
        sent = lambda: [c["json"].get("quality") for c in srv.calls if "json" in c]
        spec = {"backend": "openrouter", "model": "g/token", "quality": "low"}
        d = sprites(spec)
        said = run(d)
        assert sent() == ["low", "low"] and "no quality chosen" not in said and side(d, "b")["quality"] == "low", said
        log = lambda: [l.split("\t")[6:] for l in open(os.path.join(d, "log.tsv")).read().splitlines()]
        assert log() == [["openrouter", "g/token", "0.01", "low"]] * 2
        for other in ({**spec, "quality": "high"}, {**spec, "quality": None}):  # another quality makes nothing stale
            open(os.path.join(d, "style.md"), "w").write(SPRITES % f"spec: {json.dumps(other)}\n")
            assert prax.stale(d, *prax.load(d)[::2]) == {}
        d, srv.calls[:] = sprites(spec), []
        run(d, only="a", quality="high")  # for this run only
        assert sent() == ["high"] and side(d, "a")["quality"] == "high"
        d, srv.calls[:] = sprites({**spec, "quality": None}), []
        said = run(d)  # none chosen: none sent, and it says what that means, once
        assert not any("quality" in c["json"] for c in srv.calls) and len(srv.calls) == 2 and "quality" not in side(d, "a")
        assert said.count("g/token: no quality chosen") == 1 and "it takes auto, low, high (" in said and log()[0] == ["openrouter", "g/token", "0.01"], said
        # refused before anything is paid
        srv.calls[:] = []
        one = sprites(assets=BASE_AND_COPY[:1])
        for opts, want in (({"backend": "openrouter", "model": "g/token", "quality": "max"}, "g/token has no quality 'max', only auto, low, high"),
                           ({"backend": "openrouter", "model": "g/full", "quality": "low"}, "g/full has no quality setting"),
                           ({"backend": "fal", "model": "f/gpt", "quality": "max"}, "f/gpt has no quality 'max', only low, high"),
                           ({"backend": "fal", "model": "f/klein", "quality": "low"}, "f/klein has no quality setting"),
                           ({"quality": "low"}, "Codex cannot be told a quality (low)")):
            said = run(one, **opts)
            assert "EXIT run: " + want in said and not srv.calls, (opts, said)
        assert "Codex cannot be told a quality" in run(sprites({"quality": "low"}))
        assert "no quality" not in run(one, backend="openrouter", model="g/full")  # nothing to choose, nothing to say
        srv.answer = (200, {"images": [{"url": srv.url + "/pic"}]})
        srv.calls[:] = []
        assert "f/gpt: no quality chosen" in run(sprites(assets=BASE_AND_COPY[:1]), backend="fal", model="f/gpt")
        run(sprites(assets=BASE_AND_COPY[:1]), backend="fal", model="f/gpt", quality="low")
        assert sent() == [None, "low"]
        srv.answer, srv.calls[:] = picture(), []  # a server that cannot be asked gets it as it is, in both kinds of request
        run(sprites(), backend="openai", quality="hd")
        assert srv.calls[0]["json"]["quality"] == "hd" and b'name="quality"\r\n\r\nhd\r\n' in srv.calls[1]["raw"]
    with_images(f)


def test_narrow_keeps_the_backend():
    # or the new pack would quietly draw with Codex
    d = project('## style\nspec: {"backend": "openrouter", "model": "g/full", "quality": "low"}\nA game.\n\n## kind: p\nx\n\n## look: ink\nInk.\n',
                [{"id": "ink.a", "kind": "p", "look": "ink", "subject": "x"}])
    prax.narrow(d, ["ink"], os.path.join(d, "pack"))
    blocks, specs, _, _ = prax.load(os.path.join(d, "pack"))
    assert prax.backend_of(specs, {}) == ("openrouter", "g/full", None, "low") and blocks["style"] == "A game. Ink."
    assert prax.backend_of(specs, {"backend": "openai"}) == ("openai", None, None, None)  # the model goes with its own backend


def test_serve_stops_by_itself_after_minutes():
    # coldstart 3: a headless session waits for its background jobs, and a serve that never ends hangs it
    import threading, urllib.request
    d = project('## style\nA game.\n', [])
    t, answers = threading.Thread(target=prax.serve, args=(d, 8797, 0.02), daemon=True), 0
    t.start()
    for _ in range(50):
        try:
            answers += urllib.request.urlopen("http://127.0.0.1:8797/").status == 200
            break
        except OSError:
            t.join(0.05)
    assert answers == 1, "serve never answered"  # one that dies at once has stopped too
    t.join(10)
    assert not t.is_alive(), "serve --minutes did not stop"


def test_serve_takes_verdicts_only_from_its_own_page():
    # review: any web page could POST a cross-site text/plain verdict (and words the agent then acts on) into
    # review.tsv, and DNS rebinding could read the library
    import contextlib, http.client, io, re, threading
    d = project("## kind: s\nx\n", [{"id": "a", "kind": "s", "subject": "x"}])
    os.makedirs(os.path.join(d, "out"))
    Image.new("RGB", (4, 4)).save(prax.out_png(d, "a"))
    tsv, said, body = os.path.join(d, "review.tsv"), io.StringIO(), []
    with contextlib.redirect_stdout(said):  # --port 0: the system picks one, and serve prints that one
        threading.Thread(target=prax.serve, args=(d, 0, 0.1), daemon=True).start()
        for _ in range(100):
            if "http://" in said.getvalue():
                break
            threading.Event().wait(0.05)
    port = int(re.search(r"http://127.0.0.1:(\d+)/", said.getvalue()).group(1))
    assert port

    def call(method, path, **headers):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request(method, path, body=b'{"id": "a", "what": "keep", "reason": "ok"}' if method == "POST" else None,
                  headers={"Host": f"127.0.0.1:{port}", **headers})
        r = body[:] = [c.getresponse()]
        return r[0].status

    own = {"Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json"}
    assert call("GET", "/api/library") == 200
    assert call("GET", "/api/library", Host=f"evil.example:{port}") == 403  # a rebound name
    assert call("GET", "/style.md", Host=f"evil.example:{port}") == 403
    assert f"open http://127.0.0.1:{port}/" in body[0].read().decode()  # says where to go instead
    assert call("GET", "/api/library", Host="localhost:9000") == 200  # ssh -L 9000:localhost:PORT
    assert call("POST", "/api/verdict", **{**own, "Origin": "http://evil.example"}) == 403
    assert call("POST", "/api/verdict", **{**own, "Content-Type": "text/plain"}) == 403  # no preflight for text/plain
    assert call("POST", "/api/verdict", **{"Content-Type": "application/json"}) == 403  # no Origin
    assert call("POST", "/api/verdict", **{**own, "Host": f"evil.example:{port}", "Origin": f"http://evil.example:{port}"}) == 403
    assert not os.path.exists(tsv)
    assert call("POST", "/api/verdict", **{**own, "Host": f"localhost:{port}", "Origin": f"http://localhost:{port}"}) == 200
    assert call("POST", "/api/verdict", **own) == 200
    assert [l.split("\t")[1:] for l in open(tsv).read().splitlines()] == [["a", "keep", "ok"]] * 2
    for host, ok in (("localhost", True), ("[::1]:9000", True), ("127.0.0.1:1", True), ("127.0.0.1.evil.example", False),
                     ("localhost.evil.example:80", False), ("", False)):
        post = {"Host": host, "Origin": "http://" + host, "Content-Type": "application/json"}
        assert prax.ours("POST", post) == ok and prax.ours("GET", {"Host": host}) == ok, host
    assert not prax.ours("POST", {"Host": "localhost:9000", "Origin": "http://localhost:9001", "Content-Type": "application/json"})
    assert 'headers:{"Content-Type":"application/json"}' in open(os.path.join(os.path.dirname(prax.__file__), "page.html")).read()



def test_lift_uploads_nothing_from_outside_the_project():
    import contextlib, io
    d, other = project("## kind: lift\nx\n", [{"id": "chest", "kind": "lift", "subject": "x"}]), tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "out"))
    Image.new("RGBA", (8, 8)).save(os.path.join(other, "private.png"))
    Image.new("RGBA", (8, 8)).save(os.path.join(d, "own.png"))
    sent, real, key = [], prax.http, os.environ.get("FAL_KEY")
    prax.http, os.environ["FAL_KEY"] = lambda url, *a, **kw: sent.append(url) or (403, "no"), "k"

    def lift(target, **kw):
        if os.path.lexists(prax.out_png(d, "chest")):
            os.remove(prax.out_png(d, "chest"))
        os.symlink(target, prax.out_png(d, "chest"))
        sent.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                prax.lift(d, "chest", **kw)
            except SystemExit as e:
                return str(e)

    try:
        assert "outside the project" in lift(os.path.join(other, "private.png")) and sent == []
        assert "submit failed" in lift(os.path.join(d, "own.png")) and len(sent) == 1  # a link inside the project may go
        assert "status failed" in lift(os.path.join(other, "private.png"), resume="r1")  # paid for already, and uploads nothing
    finally:
        prax.http = real
        os.environ.pop("FAL_KEY") if key is None else os.environ.__setitem__("FAL_KEY", key)


def test_lift_resume_keeps_what_was_submitted():
    # review: --resume recorded the picture's sha1 and the parameters as they were at the resume, not at the submit:
    # a picture redrawn in between looked lifted, and a 512 submit was filed as 1024
    import contextlib, io
    d = project("## kind: lift\nx\n", [{"id": "chest", "kind": "lift", "subject": "x"}, {"id": "chest.pending", "kind": "lift", "subject": "x"}])
    os.makedirs(os.path.join(d, "out"))
    os.makedirs(os.path.join(d, "models"))
    for aid in ("chest.pending", "chest"):
        Image.new("RGBA", (64, 64), (200, 100, 0, 255)).save(prax.out_png(d, aid))
    old = prax.file_sha1(prax.out_png(d, "chest"))
    other = {"source": "out/chest.pending.png", "source_sha1": old}  # review: an id of its own, lifted before
    json.dump(other, open(os.path.join(d, "models", "chest.pending.json"), "w"))
    open(os.path.join(d, "models", "chest.pending.glb"), "wb").close()
    bin_, mode = os.path.join(d, "bin"), os.path.join(d, "mode")
    os.makedirs(bin_)
    open(os.path.join(bin_, "curl"), "w").write(FAKE_CURL % sys.executable)
    os.chmod(os.path.join(bin_, "curl"), 0o755)
    env = {k: os.environ.get(k) for k in ("PATH", "FAL_KEY", "FAKE_LOG", "FAKE_MODE")}
    os.environ.update(PATH=bin_ + os.pathsep + os.environ["PATH"], FAL_KEY="k", FAKE_LOG=os.path.join(d, "calls.log"), FAKE_MODE=mode)
    prax.FAL_POLL, said = 0, io.StringIO()
    try:
        open(mode, "w").write("queue")
        with contextlib.redirect_stdout(said):
            try:
                prax.lift(d, "chest", resolution=512, seed=7, timeout=0)
            except SystemExit:
                pass
        assert json.load(open(os.path.join(d, "models", "pending", "chest.json")))["request_id"] == "r1"
        Image.new("RGBA", (64, 64), (0, 100, 200, 255)).save(prax.out_png(d, "chest"))  # redrawn while it waited
        open(mode, "w").write("ok")
        with contextlib.redirect_stdout(said):
            prax.lift(d, "chest", resume="r1")
        rec = json.load(open(os.path.join(d, "models", "chest.json")))
        assert rec["source_sha1"] == old and rec["params"]["resolution"] == 512 and rec["params"]["seed"] == 7, rec
        assert rec["price_usd"] == 0.25 and not os.path.exists(os.path.join(d, "models", "pending", "chest.json"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            prax.status(d)
        assert "models/chest.glb\tmodel\tstale (out/chest.png redrawn" in out.getvalue(), out.getvalue()
        assert "models/chest.pending.glb\tmodel\tok" in out.getvalue() and json.load(open(os.path.join(d, "models", "chest.pending.json"))) == other
    finally:
        for k, v in env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def test_lift_never_pays_twice_for_what_is_still_waiting():
    # review of 0.2.0: a second lift while the first waited in fal's queue paid again and forgot the first request; a
    # models/ that could not be made lost the id of a paid one; an error page or half a download replaced a good model
    import contextlib, io, shlex, threading
    d = project("## kind: lift\nx\n", [{"id": "chest", "kind": "lift", "subject": "x"}])
    os.makedirs(os.path.join(d, "out"))
    Image.new("RGBA", (8, 8), (200, 100, 0, 255)).save(prax.out_png(d, "chest"))
    glb, pending = os.path.join(d, "models", "chest.glb"), os.path.join(d, "models", "pending", "chest.json")
    good = b"glTF" + (2).to_bytes(4, "little") + (16).to_bytes(4, "little") + b"good"
    state, submits, real, poll, key = {"queue": True, "file": good}, [], prax.http, prax.FAL_POLL, os.environ.get("FAL_KEY")

    def http(url, auth=None, body=None, out=None, **kw):
        if body:
            submits.append(url)
            return 200, json.dumps({"request_id": f"r{len(submits)}", "status_url": "u/status", "response_url": "u"})
        if out:
            open(out, "wb").write(state["file"])
            fetched.set()
            return 200, ""
        return 200, json.dumps({"status": "IN_QUEUE" if state["queue"] else "COMPLETED"} if url.endswith("status") else {"model_glb": {"url": "x"}})

    def lift(**kw):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            try:
                prax.lift(d, "chest", timeout=-1, **kw)
            except SystemExit as e:
                said.write("EXIT " + str(e))
        return said.getvalue()

    @contextlib.contextmanager
    def waiting(**kw):  # a lift that comes while another one holds the lock; what it says goes to got
        import fcntl
        held = os.open(os.path.dirname(pending), os.O_RDONLY)
        fcntl.flock(held, fcntl.LOCK_EX)
        t = threading.Thread(target=lambda: got.append(lift(**kw)))
        t.start()
        t.join(0.3)
        try:
            assert t.is_alive()
            yield
        finally:
            os.close(held)
            t.join()
    got, fetched, parts = [], threading.Event(), lambda: glob.glob(os.path.join(d, "models", "*.part"))
    prax.http, prax.FAL_POLL, os.environ["FAL_KEY"] = http, 0, "k"
    try:
        open(os.path.join(d, "models"), "w").close()  # a file where the folder should be
        assert "nothing was submitted" in lift() and not submits
        os.remove(os.path.join(d, "models"))
        first = lift(resolution=512)
        cmd = f"lift {shlex.quote(d)} chest --model fal-ai/trellis-2 --resolution 512 --resume r1"
        assert len(submits) == 1 and cmd in first, first
        again = lift()
        assert len(submits) == 1 and cmd in again and "--force 1" in again, again
        os.remove(prax.out_png(d, "chest"))  # rejected meanwhile: what was paid for is fetched all the same
        assert cmd in lift(), "said only: draw it first"
        whole = open(pending).read()
        open(pending, "w").write(whole[:40])
        assert "cannot be read" in lift() and len(submits) == 1  # cut off while it was written: still no second payment
        open(pending, "w").write(whole.replace("fal-ai/trellis-2", "x; touch owned"))
        assert "--model 'x; touch owned'" in lift()
        open(pending, "w").write(whole)
        state["queue"] = False
        open(glb, "wb").write(b"an earlier model")
        for bad in (b"<html>busy</html>", good[:-1], good[:8], b"", b"glTF" + (1).to_bytes(4, "little") + good[8:]):
            state["file"] = bad
            said = lift(resume="r1")
            assert "not a whole GLB" in said and cmd in said, said
            assert open(glb, "rb").read() == b"an earlier model" and os.path.exists(pending) and not parts()
        state["file"] = good
        said = lift(resume="r1")
        assert "EXIT" not in said and open(glb, "rb").read() == good and not os.path.exists(pending), said
        assert json.load(open(os.path.join(d, "models", "chest.json")))["params"]["resolution"] == 512
        assert "draw it first" in lift(resume="r9")  # no record of it: the picture has to say what it was
        state["queue"] = True
        Image.new("RGBA", (8, 8)).save(prax.out_png(d, "chest"))
        lift()
        said = lift(force=True)
        assert said.count("--resume r2") == 1 and len(submits) == 3, said  # paid again only when asked to; the old id is said
        os.remove(pending)

        class Gone(io.StringIO):  # whoever read the output has gone
            def flush(self):
                raise BrokenPipeError
        with contextlib.redirect_stdout(Gone()):
            try:
                prax.lift(d, "chest", timeout=-1)
            except SystemExit:
                pass
        assert json.load(open(pending))["request_id"] == f"r{len(submits)}"  # paid for, so noted all the same
        submits.pop()
        os.remove(pending)
        if os.name != "nt":  # two at once: the second waits until the first is noted
            with waiting():
                assert len(submits) == 3
                open(pending, "w").write(whole)
            assert cmd in got[0] and len(submits) == 3, got
            os.remove(pending)
            with waiting():  # and when the first has finished by then, it is not paid again
                json.dump({"source_sha1": prax.file_sha1(prax.out_png(d, "chest"))}, open(os.path.join(d, "models", "chest.json"), "w"))
            assert "already from this picture" in got[1] and len(submits) == 3, got
            state["queue"] = False
            open(pending, "wb").write(whole[:40].encode() + b"\xff")  # cut off, and not even text
            assert '"r1"' in whole[:40]
            assert "EXIT" not in lift(resume="r3") and os.path.exists(pending)  # another one's record, cut off: it stays
            lift(resume="r1")  # its own: fetched, nothing waits any more
            assert not os.path.exists(pending)
            open(pending, "w").write(whole)
            open(glb, "wb").write(b"an earlier model")
            fetched.clear()
            with waiting(resume="r1"):  # it has come in while another lift notes a newer request, and a third fetches half a file
                assert fetched.wait(10) and open(glb, "rb").read() == b"an earlier model"
                state["file"] = good[:-1]
                assert "not a whole GLB" in lift(resume="r1")
                state["file"] = good
                open(pending, "w").write(whole.replace('"r1"', '"r3"'))
            assert "EXIT" not in got[2] and open(glb, "rb").read() == good and '"r3"' in open(pending).read() and not parts(), got
            os.remove(pending)
            state["queue"] = True
            os.remove(glb)
        os.chmod(os.path.dirname(pending), 0o555)  # it cannot be written: the id was printed before that was tried
        if not os.access(os.path.dirname(pending), os.W_OK):  # root can
            said = lift()
            assert "request r4" in said and "could not be noted" in said and "--resume r4" in said and len(submits) == 4, said
    finally:
        prax.http, prax.FAL_POLL = real, poll
        if os.path.isdir(os.path.dirname(pending)):
            os.chmod(os.path.dirname(pending), 0o755)
        os.environ.pop("FAL_KEY") if key is None else os.environ.__setitem__("FAL_KEY", key)


def test_a_verdict_counts_only_for_the_picture_it_was_given_to():
    # review of 0.2.0: review.tsv had no year, so a verdict of December made a picture drawn in January look reviewed
    from datetime import datetime
    now = datetime(2027, 3, 1, 12)
    old = ["12-20 10:00:00\ta\tkeep\t", "02-29 08:00:00\ta\tkeep\t", "12-20 10:00:00\ta\tkeep\t", "01-02 09:00:00\tb\tkeep\t", "03-02 09:00:00\tc\tkeep\t"]
    assert [r[0][:10] for r in prax.dated(old, now)] == ["2023-12-20", "2024-02-29", "2026-12-20", "2027-01-02", "2027-03-02"]
    mixed = ["12-31 23:00:00\ta\tkeep\t", "2026-01-01 08:00:00\ta\treject\tno", "", "not a line"]
    assert [r[0] for r in prax.dated(mixed, now)] == ["2025-12-31 23:00:00", "2026-01-01 08:00:00", "", "not a line"]
    late = ["01-02 10:00:00\ta\tkeep\t", "2025-12-31 10:00:00\tb\tkeep\t"]  # a later verdict does not move an old one on
    assert prax.dated(late, now)[0][0] == "2025-01-02 10:00:00"
    d = project("## kind: s\nx\n", [{"id": "a", "kind": "s", "subject": "x"}])
    pic = os.path.join(d, "p.png")
    Image.new("RGB", (4, 4)).save(pic)
    prax.take(d, "a", pic)
    prax.verdict(d, "a", "keep")
    item = prax.library(d)["items"][0]
    assert item["review"][0][0] >= item["drawn"] and len(item["review"][0][0]) == len(item["drawn"]) == 19, item  # what page.html compares
    path = os.path.join(d, "review.tsv")  # an old file is as old as it is: its verdicts do not move on with today's date
    open(path, "w").write("01-02 10:00:00\ta\tkeep\t\n")
    os.utime(path, (datetime(2025, 1, 2, 10).timestamp(),) * 2)
    assert prax.library(d)["items"][0]["review"][0][0] == "2025-01-02 10:00:00"
    assert "r[0] >= it.drawn)" in open(os.path.join(os.path.dirname(prax.__file__), "page.html")).read()


def quiet(f, *a, **kw):
    """(what f printed or exited with)"""
    import contextlib, io
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        try:
            f(*a, **kw)
        except SystemExit as e:
            said.write("EXIT " + str(e))
    return said.getvalue()


def test_a_changed_bake_line_bakes_again_and_everything_knows():
    # review of 0.2.0: after bake: {"h": 32} became {"h": 64}, bake said "baked 0" and export shipped the old size
    entry = lambda aid, **kw: {"id": aid, "kind": "s", "subject": "x", **kw}
    d = project('## kind: s\nbake: {"h": 32, "align": false}\nx\n', [entry("a"), entry("w1", seq="w"), entry("w2", seq="w")])
    os.makedirs(os.path.join(d, "out"))
    for aid, colour in (("a", "red"), ("w1", "blue"), ("w2", "green")):
        Image.new("RGBA", (128, 128), colour).save(prax.out_png(d, aid))
    baked, style = lambda f: os.path.join(d, "baked", f), os.path.join(d, "style.md")

    def line(h):
        text = open(style).read()
        open(style, "w").write(text[:text.index("bake:")] + 'bake: {"h": %d, "align": false}\nx\n' % h)
    high = lambda f: Image.open(baked(f)).height
    assert quiet(prax.bake, d, {}) == "baked 3\n" and quiet(prax.bake, d, {}) == "baked 0\n"
    line(64)
    said = quiet(prax.export, d)
    assert said.count("STALE BAKE: bake: line changed") == 3, said
    lib = prax.library(d)
    assert [i["baked"] for i in lib["items"]] == [None] * 3 and "line changed" in lib["items"][0]["unbaked"] and "gif" not in lib["seqs"][0], lib
    assert "a (bake: line changed since the bake)" in quiet(prax.scene, d, os.path.join(d, "s.png"), "64x64", None, ["a:32:64:64"])
    assert quiet(prax.bake, d, {"only": "a"}) == "baked 1\n" and quiet(prax.bake, d, {}) == "baked 2\n"
    assert high("a.png") == high("w1.png") == high("w.sheet.png") == 64 and "STALE" not in quiet(prax.export, d)
    assert prax.library(d)["seqs"][0]["gif"] == "baked/w.gif"
    os.remove(baked("w.sheet.png"))  # reported as baked, and export crashed
    assert "w\tNOT BAKED" in quiet(prax.export, d) and quiet(prax.bake, d, {}) == "baked 2\n" and os.path.exists(baked("w.sheet.png"))
    open(baked("w.sheet.json"), "w").write('{"image"')  # cut off while it was written: baked again, not a traceback
    assert quiet(prax.bake, d, {}) == "baked 2\n" and prax.library(d)["seqs"][0]["gif"]
    # a script of the project's own worked on baked/, and there are no notes yet (0.2.0): never baked over unasked
    os.remove(baked("bake.json"))
    Image.new("RGBA", (5, 5)).save(baked("a.png"))
    line(16)
    assert "STALE" not in quiet(prax.export, d) and quiet(prax.bake, d, {}).startswith("3 baked before their settings were noted") and high("a.png") == 5
    assert quiet(prax.bake, d, {}) == "baked 0\n"
    line(8)  # from now on a change is seen there too
    assert quiet(prax.bake, d, {}) == "baked 3\n" and high("a.png") == 8
    if os.name != "nt":  # two at once: the second waits, and does not write over what the first noted
        import fcntl, threading
        held = os.open(baked(""), os.O_RDONLY)
        fcntl.flock(held, fcntl.LOCK_EX)
        t = threading.Thread(target=prax.bake, args=(d, {"only": "a", "force": "1"}))
        t.start()
        t.join(0.3)
        try:
            assert t.is_alive()
            notes = json.load(open(baked("bake.json")))
            json.dump({**notes, "other": {"h": 1}}, open(baked("bake.json"), "w"))
        finally:
            os.close(held)
            t.join()
        assert json.load(open(baked("bake.json"))) == {**notes, "other": {"h": 1}}
    text = open(style).read()
    open(style, "w").write(text[:text.index("bake:")] + "x\n")
    assert "a\tSTALE BAKE: its kind has no bake: line any more" in quiet(prax.export, d)


def test_motion_neither_uses_nor_ships_a_rejected_drawing():
    # review of 0.2.0: a rejected frame came back through motion, which read its old bake, and export shipped it;
    # the page went on showing the old bake and gif
    entry = lambda aid, **kw: {"id": aid, "kind": "s", "subject": "x", "seq": "w", **kw}
    d = project('## kind: s\nbake: {"h": 8, "align": false, "crop": false}\nx\n', [entry("w1", ms=80), entry("w2", ms=200)])
    pic = os.path.join(d, "p.png")

    def draw(aid, colour):
        Image.new("RGBA", (16, 16), colour).save(pic)
        quiet(prax.take, d, aid, pic)
    draw("w1", "red")
    draw("w2", "blue")
    assert "2 frames" in quiet(prax.motion, d, "w", "raw", swap="ff0000:00ff00")  # nothing baked yet: from the drawings
    quiet(prax.bake, d, {})
    meta = lambda n: json.load(open(os.path.join(d, "baked", n + ".sheet.json")))
    assert "neither an id nor a sequence" in quiet(prax.motion, d, "baked/w1.png", "path", bob=0.1)  # it would skip every check
    quiet(prax.motion, d, "w", "w.red", swap="0000ff:ff0000")
    assert [f["ms"] for f in meta("w.red")["frames"]] == [80, 200]  # a recolour kept 125 for all
    quiet(prax.motion, d, "w", "w.fast", swap="0000ff:ff0000", ms=50)
    quiet(prax.motion, d, "w", "w.bob", bob=0.1)
    assert [f["ms"] for f in meta("w.fast")["frames"]] == [50, 50] and [f["ms"] for f in meta("w.bob")["frames"]] == [125] * 4
    old = {k: v for k, v in meta("w.fast").items() if not k.startswith("made_from")}  # as 0.2.0 wrote it
    json.dump(old, open(os.path.join(d, "baked", "w.fast.sheet.json"), "w"))
    anims = lambda: set(json.load(open(os.path.join(d, "export", "atlas.json")))["animations"])
    gifs = lambda: {s["name"] for s in prax.library(d)["seqs"] if s.get("gif")}
    quiet(prax.motion, d, "w1", "w1.red", swap="ff0000:00ff00")
    assert meta("w1.red")["made_from"]["w1"][2] == 80 and meta("w1.red")["made_from"]["w2"][2] is None
    os.remove(os.path.join(d, "baked", "w1.red.sheet.json"))
    quiet(prax.motion, d, "w2", "w2.bob", bob=0.1)  # one frame, but baked: it may hold pixels of frame 0
    quiet(prax.export, d)
    assert anims() == gifs() == {"w", "raw", "w.red", "w.fast", "w.bob", "w2.bob"}
    path = os.path.join(d, "assets.json")
    text = open(path).read()
    open(path, "w").write(text.replace('"ms": 80', '"ms": 90'))  # what kept the source's times is outdated, not a bob or an --ms
    quiet(prax.bake, d, {})
    said = quiet(prax.export, d)
    assert "w.red\tOUTDATED: w1, which it was made from, has another ms now" in said and anims() == {"w", "w.fast", "w.bob", "w2.bob"}, said
    json.dump(json.loads(text)[::-1], open(path, "w"))
    assert "w.red\tOUTDATED: w, which it was made from, has other frames now" in quiet(prax.export, d)
    open(path, "w").write(text)
    quiet(prax.bake, d, {})
    whole = open(os.path.join(d, "baked", "raw.sheet.json")).read()
    open(os.path.join(d, "baked", "raw.sheet.json"), "w").write(whole[:9])  # cut off: the page goes on without it
    assert "raw" not in gifs() and "w" in gifs()
    open(os.path.join(d, "baked", "raw.sheet.json"), "w").write(whole)
    os.rename(os.path.join(d, "baked", "raw.sheet.png"), pic)
    assert "raw\tOUTDATED: its .sheet.png is gone" in quiet(prax.export, d) and "raw" not in gifs()
    os.rename(pic, os.path.join(d, "baked", "raw.sheet.png"))
    Image.open(prax.out_png(d, "w1")).save(pic)
    quiet(prax.verdict, d, "w1", "reject", "bad")
    quiet(prax.export, d)
    assert anims() == {"w.fast"}  # w2.bob too, though it was made from w2
    os.makedirs(os.path.join(d, "out"), exist_ok=True)
    for ext in (".png", ".json"):
        os.rename(os.path.join(d, "_rejected", "w1.bad" + ext), os.path.join(d, "out", "w1" + ext))
    quiet(prax.verdict, d, "w2", "reject", "bad")
    assert "EXIT motion: no drawing of w2" in quiet(prax.motion, d, "w", "again", swap="0000ff:ff0000")
    said = quiet(prax.export, d)
    assert anims() == gifs() == {"w.fast"} and "w.red\tOUTDATED: w2, which it was made from, was rejected" in said, said
    draw("w2", "yellow")
    os.utime(prax.out_png(d, "w2"), (4e9, 4e9))  # newer than its bake, however fast this test is
    assert "EXIT motion: run bake first; w1: bake older than its sequence; w2: bake older than the drawing" in quiet(prax.motion, d, "w", "again", swap="ffff00:ff0000")
    os.utime(prax.out_png(d, "w2"))
    quiet(prax.bake, d, {"force": True})
    said = quiet(prax.export, d)
    assert anims() == {"w", "w.fast"} and "w.red\tOUTDATED: w2, which it was made from, was redrawn" in said, said
    quiet(prax.motion, d, "w", "w.red", swap="ffff00:ff0000")
    quiet(prax.export, d)
    assert "w.red" in anims()
    quiet(prax.bake, d, {"force": "1"})  # the same picture again: nothing is outdated
    quiet(prax.export, d)
    assert "w.red" in anims()
    before = meta("w.red")
    im = Image.open(prax.baked_png(d, "w2")).convert("RGBA")
    im.putpixel((0, 0), (1, 2, 3, 255))
    im.save(prax.baked_png(d, "w2"))  # a script of the project's own
    assert "w.red\tOUTDATED: w2, which it was made from, has another baked picture now" in quiet(prax.export, d) and "w.red" not in gifs()
    quiet(prax.motion, d, "w", "w.red", swap="ffff00:ff0000")
    quiet(prax.export, d)
    assert "w.red" in anims()
    quiet(prax.bake, d, {"force": "1"})  # and this undoes what the script did
    assert "w.red\tOUTDATED: w2, which it was made from, has another baked picture now" in quiet(prax.export, d)
    before["made_from"] = {k: v[:3] for k, v in before["made_from"].items()}  # as written before the baked picture was noted
    json.dump(before, open(os.path.join(d, "baked", "w.red.sheet.json"), "w"))
    quiet(prax.export, d)
    assert "w.red" in anims() and "w.red" in gifs()
    text = open(os.path.join(d, "style.md")).read()
    open(os.path.join(d, "style.md"), "w").write(text.replace('"h": 8', '"h": 4'))
    quiet(prax.bake, d, {})
    assert "w.red\tOUTDATED: w1, which it was made from, has another bake: line now" in quiet(prax.export, d)


def test_bob_keeps_the_feet_on_one_row_at_any_height():
    # review of 0.2.0: at 25 pixels high the feet went 25, 25, 24, 25: the size and the place were rounded apart
    d = project("## kind: s\nx\n", [{"id": "m", "kind": "s", "subject": "x"}])
    os.makedirs(os.path.join(d, "out"))
    for soft in (False, True):
        for h in range(20, 34):
            for under in (0, 3):  # empty rows below the feet
                im = Image.new("RGBA", (24, h + under))
                ImageDraw.Draw(im).rectangle((6, 0, 17, h - 1), fill=(200, 0, 0, 255))
                if soft:
                    im.putpixel((2, 2), (200, 0, 0, 90))  # not pixel art: scaled smoothly
                im.save(prax.out_png(d, "m"))
                quiet(prax.motion, d, "m", "i", bob=0.1, frames=6)
                meta, sheet = json.load(open(os.path.join(d, "baked", "i.sheet.json"))), Image.open(os.path.join(d, "baked", "i.sheet.png"))
                rows = {sheet.crop((f["x"], 0, f["x"] + f["w"], f["h"])).getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()[3] for f in meta["frames"]}
                assert rows == {h}, (soft, h, under, rows)


def test_a_manifest_that_cannot_be_used_is_told_in_plain_words():
    # review of 0.2.0: duplicate ids and an entry without kind gave a traceback; a ref without "from" passed lint and
    # broke run; {setting} with no '## setting', as in SKILL.md's own example, went to the model as it stood
    import re, subprocess
    ok = {"id": "a", "kind": "s", "subject": "x"}
    for assets, words in (([ok, ok], "a: two entries have this id"), ([ok, {"id": "b", "subject": "x"}], 'b: no "kind"'), ([{"kind": "s"}], 'entry 1 has no "id"'),
                          ([{**ok, "refs": [{"from": "p.png"}, {"role": "my anchor"}]}], 'a: ref 2 has no "from"'), ([{**ok, "refs": [{"from": ""}]}], 'ref 1 has no "from"'),
                          ({"a": ok}, "not a list"), ([{**ok, "refs": {"from": "b"}}], 'a: "refs" is not a list')):
        d = project("## kind: s\nx\n", assets)
        for cmd in ("lint", "status", "run"):
            p = subprocess.run([sys.executable, prax.__file__, cmd, d], capture_output=True, text=True)
            assert p.returncode == 1 and words in p.stderr and "Traceback" not in p.stderr, (cmd, p)
    d = project("## kind: s\nA {setting} thing, {mood}, {mood}.\n\n## mood\ngrim\n", [{**ok, "refs": [{"from": "anchors"}]}])
    os.makedirs(os.path.join(d, "anchors"))
    blocks, specs, assets, _ = prax.load(d)
    err, warn = prax.lint(d, blocks, assets, specs)
    assert err == ["a: ref 'anchors' is neither an id nor a file in the project"], err  # a folder is no picture
    assert warn == ["kind s: {setting} goes to the model as it stands: style.md has no '## setting'"], warn
    skill = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(prax.__file__))), "SKILL.md")
    if os.path.exists(skill):  # its minimum example passes its own lint
        style, assets = re.search(r"```markdown\n(.*?)```.*?```json\n(.*?)```", open(skill).read(), re.S).groups()
        d = project(style, json.loads(assets))
        os.makedirs(os.path.join(d, "anchors"))
        open(os.path.join(d, "anchors", "doomergirl.png"), "wb").write(png_bytes())
        blocks, specs, assets, _ = prax.load(d)
        assert prax.lint(d, blocks, assets, specs) == ([], []), prax.lint(d, blocks, assets, specs)


def test_check_goes_on_without_the_base_of_a_silhouette():
    # review of 0.2.0: with the base rejected, check ended in a traceback at its variant
    ref = {"from": "g", "keep": "all", "role": "r", "same": "silhouette"}
    d = project("## kind: s\nx\n", [{"id": "g", "kind": "s", "subject": "x"}, {"id": "g.cry", "kind": "s", "subject": "x", "refs": [ref]},
                                    {"id": "h", "kind": "s", "subject": "x"}])
    os.makedirs(os.path.join(d, "out"))
    for aid in ("g.cry", "h"):
        Image.new("RGBA", (8, 8)).save(prax.out_png(d, aid))
    said = quiet(prax.check, d, [])
    assert "g.cry\tWARN silhouette not compared: g has no picture" in said and "h\tOK" in said, said


def test_explore_starts_from_a_style_alone():
    # review of 0.2.0: flows.md says to write style.md and run explore, which then missed assets.json
    d = project("## kind: probe\nx\n", [])
    os.remove(os.path.join(d, "assets.json"))
    assert "no '## look: NAME'" in quiet(prax.explore, d, ["hero=a hero"], "probe") and not os.path.exists(os.path.join(d, "assets.json"))
    open(os.path.join(d, "style.md"), "a").write("\n## look: ink\nInk.\n")
    quiet(prax.explore, d, ["hero=a hero"], "probe")
    assert list(prax.load(d)[2]) == ["ink.hero"]


def folds(d):
    """Whether this disk takes style.md and STYLE.MD for one file (macOS and Windows, unless formatted otherwise)."""
    return os.path.exists(os.path.join(d, "STYLE.MD"))


def test_two_names_for_one_file_are_told_and_overwrite_nothing():
    # review of 0.2.0: Crow and crow passed lint, both were paid for, and on macOS one picture was left
    entry = lambda aid, **kw: {"id": aid, "kind": "s", "subject": "x", **kw}
    d = project("## kind: s\nx\n", [entry("Crow"), entry("crow"), entry("caf\u00e9"), entry("cafe\u0301"), entry("w1", seq="Walk"), entry("w2", seq="walk")])
    blocks, specs, assets, _ = prax.load(d)
    err, warn = prax.lint(d, blocks, assets, specs)
    said = err if folds(d) else err + warn  # where they are two files the project works: a warning, for the others who get it
    assert sorted(e.split(" is the same")[0] for e in said) == ["cafe\u0301: the id", "crow: the id", "walk: the seq"], (err, warn)
    pic = os.path.join(d, "p.png")
    for aid, colour in (("Crow", "red"), ("crow", "blue")):
        Image.new("RGB", (4, 4), colour).save(pic)
        said = quiet(prax.take, d, aid, pic)
        assert ("EXIT take: Crow and crow" in said) == folds(d), said
    assert os.path.exists(os.path.join(d, "out")) != folds(d)
    d = project("## kind: s\nx\n", [entry("M.s")])
    Image.new("RGB", (4, 4), "red").save(pic)
    quiet(prax.take, d, "M.s", pic)
    os.makedirs(os.path.join(d, "models"))
    open(os.path.join(d, "models", "m.glb"), "wb").write(b"glb")
    os.environ["BLENDER"] = fake_blender(d, 2)
    try:
        said = quiet(prax.turn, d, "models/m.glb", "m", "s", views=1)
        assert ("already in assets.json" in said) == folds(d), said
        assert Image.open(prax.out_png(d, "M.s")).size == (4, 4)
        assert "a character file names cannot have" in quiet(prax.turn, d, "models/m.glb", "../m", "s", views=1)
    finally:
        del os.environ["BLENDER"]


def test_names_are_compared_as_the_disk_of_the_pictures_does():
    # review: only the project's own disk was asked, and out/ may be a link to another one; Walk's sheet and walk.sheet
    # are two files on Linux, and bake refused both
    d = project('## kind: s\nbake: {"h": 4}\nx\n', [{"id": "walk.sheet", "kind": "s", "subject": "x"}, {"id": "w0", "kind": "s", "subject": "x", "seq": "Walk"}, {"id": "W0", "kind": "s", "subject": "x"}])
    blocks, specs, assets, _ = prax.load(d)
    os.makedirs(os.path.join(d, "out"))
    real, platform = prax.folding, sys.platform
    try:
        prax.folding = lambda folder: False
        sys.platform = "linux"
        err, warn = prax.lint(d, blocks, assets, specs)
        assert err == [] and len(warn) == 2 and prax.under_sheet(d, assets, "Walk") == set(), (err, warn)
        prax.folding = lambda folder: os.path.basename(folder) == "out"
        err, warn = prax.lint(d, blocks, assets, specs)
        assert len(err) == 2 and warn == [] and prax.under_sheet(d, assets, "Walk") == {"walk.sheet"}, (err, warn)
    finally:
        prax.folding, sys.platform = real, platform
    assert real(d) == folds(d) and real(os.path.join(d, "out")) is None
    scandir = prax.os.scandir
    prax.os.scandir = lambda *a: (_ for _ in ()).throw(PermissionError("no"))  # review: a folder that may not be listed stopped lint
    try:
        assert prax.lint(d, blocks, {"w0": assets["w0"]}, specs) == ([], [])
        assert len(prax.lint(d, blocks, assets, specs)[0]) == 2  # and what cannot be known is not risked
    finally:
        prax.os.scandir = scandir


def test_a_name_that_leaves_its_folder_stops_every_command():
    # review of 0.2.0: lint refused "../assets", but take did not look, and its json replaced the manifest
    for bad in ({"id": "../assets"}, {"id": "a", "seq": "../w"}):
        d = project("## kind: s\nbake: {\"h\": 4}\nx\n", [{"kind": "s", "subject": "x", **bad}])
        os.makedirs(os.path.join(d, "out"))
        pic, before = os.path.join(d, "p.png"), open(os.path.join(d, "assets.json")).read()
        Image.new("RGB", (4, 4)).save(pic)
        for f in (lambda: prax.take(d, bad["id"], pic), lambda: prax.bake(d, {}), lambda: prax.verdict(d, bad["id"], "reject"), lambda: prax.run(d, {})):
            assert "would lie outside its folder" in quiet(f), bad
        assert open(os.path.join(d, "assets.json")).read() == before and sorted(os.listdir(d)) == ["assets.json", "out", "p.png", "style.md"]

    def test(d, say, calls):  # and a manifest edited while run waits for the limit
        os.environ["FAKE_FAILS"] = "2"
        real = prax.time.sleep
        prax.time.sleep = lambda s: json.dump([{"id": "../assets", "kind": "s", "subject": "x"}], open(os.path.join(d, "assets.json"), "w"))
        try:
            prax.run(d, {"wait": "1"})
            assert False
        except SystemExit as e:
            assert "would lie outside its folder" in str(e) and calls() == 2
        finally:
            prax.time.sleep = real
    fake_codex(test)
    import ntpath
    real, prax.os.path.splitdrive = prax.os.path.splitdrive, ntpath.splitdrive  # as on Windows, where C:hero.png is on another disk
    try:
        assert [("a drive in the " + w) in e for w, e in zip(("id", "seq"), prax.shape([{"id": "C:hero", "kind": "s"}, {"id": "b", "seq": "C:w", "kind": "s"}]))] == [True] * 2
    finally:
        prax.os.path.splitdrive = real


def test_a_sequence_and_a_picture_never_share_a_file():
    # review of 0.2.0: an entry "w.sheet" was baked over the sheet of the sequence "w"
    entry = lambda aid, **kw: {"id": aid, "kind": "s", "subject": "x", **kw}
    entries = [entry("w1", seq="w"), entry("w.sheet"), entry("i"), entry("i.onion")]
    d = project('## kind: s\nbake: {"h": 4}\nx\n', entries)
    blocks, specs, assets, _ = prax.load(d)
    assert ["w.sheet: baked/w.sheet.png" in e for e in prax.lint(d, blocks, assets, specs)[0]] == [True], prax.lint(d, blocks, assets, specs)
    os.makedirs(os.path.join(d, "out"))
    Image.new("RGB", (4, 4)).save(prax.out_png(d, "i"))
    assert "baked/i.onion.png" in quiet(prax.motion, d, "i", "i", bob=0.1) and "a character" in quiet(prax.motion, d, "i", "../i", bob=0.1)
    assert not os.path.exists(os.path.join(d, "baked")) and not os.path.exists(os.path.join(d, "i.sheet.png"))
    for aid in ("w1", "w.sheet"):
        Image.new("RGB", (4, 4), "red" if aid == "w1" else "blue").save(prax.out_png(d, aid))
    for only in ({}, {"only": "w"}):  # bake does not go through lint
        assert "EXIT bake: nothing baked. w.sheet: baked/w.sheet.png is also" in quiet(prax.bake, d, only) and os.listdir(os.path.join(d, "out")) and not os.path.exists(os.path.join(d, "baked"))
    d = project('## kind: s\nbake: {"h": 4}\nx\n\n## kind: plain\nx\n', [entry("w1", seq="w"), {**entry("w.sheet"), "kind": "plain"}])
    blocks, specs, assets, _ = prax.load(d)  # not a baked kind: the sequence works, and its sheet is not taken for the entry's picture
    err, warn = prax.lint(d, blocks, assets, specs)
    assert not err and "w.sheet: baked/w.sheet.png is also" in warn[0], (err, warn)
    os.makedirs(os.path.join(d, "out"))
    for aid in assets:
        Image.new("RGB", (4, 4), "red" if aid == "w1" else "blue").save(prax.out_png(d, aid))
    assert quiet(prax.bake, d, {}) == "baked 1\n" and "w.sheet\tNOT BAKED" in quiet(prax.export, d)
    assert list(json.load(open(os.path.join(d, "export", "atlas.json")))["frames"]) == ["w1"]
    assert "4 frames" in quiet(prax.motion, d, "w.sheet", "idle", bob=0.1)  # review: from its drawing, as before the sequence was baked


def test_narrow_and_export_overwrite_nothing_of_another_kind():
    # review of 0.2.0: narrow replaced an assets.json that had no style.md beside it; export --out deleted every
    # atlas-named file in the folder it was given, also the drawing of an entry called atlas
    d, dest = explored(), tempfile.mkdtemp()
    mine = os.path.join(dest, "assets.json")
    open(mine, "w").write("[1]")
    assert "already has assets.json" in quiet(prax.narrow, d, ["pix"], dest) and open(mine).read() == "[1]" and os.listdir(dest) == ["assets.json"]
    os.remove(mine)
    open(os.path.join(dest, ".DS_Store"), "w").close()  # what macOS leaves in a folder one has looked into
    assert "check entries" in quiet(prax.narrow, d, ["pix"], dest)

    d = project('## kind: s\nbake: {"h": 4}\nx\n', [{"id": "atlas", "kind": "s", "subject": "x"}])
    pic = os.path.join(d, "p.png")
    Image.new("RGB", (4, 4), "red").save(pic)
    quiet(prax.take, d, "atlas", pic)
    quiet(prax.bake, d, {})
    for own in ("out", "baked", "OUT" if folds(d) else "out", "out/../out"):
        before = {f: open(os.path.join(d, own, f), "rb").read() for f in sorted(os.listdir(os.path.join(d, own))) if os.path.isfile(os.path.join(d, own, f))}
        assert "EXIT export: --out" in quiet(prax.export, d, os.path.join(d, own)), own
        assert before == {f: open(os.path.join(d, own, f), "rb").read() for f in before} and before
    game = tempfile.mkdtemp()
    write = lambda f, text: open(os.path.join(game, f), "w").write(text)
    write("atlas-4.json", '{"frames": {}, "meta": {"app": "https://www.codeandweb.com/texturepacker"}}')
    write("atlas-4.png", "theirs")
    write("atlas-7.json", '["not", "an atlas"]')
    quiet(prax.export, d, game)
    assert sorted(os.listdir(game)) == ["atlas-4.json", "atlas-4.png", "atlas-7.json", "atlas.json", "atlas.png"]
    os.rename(os.path.join(game, "atlas.json"), os.path.join(game, "atlas-1.json"))  # an earlier export of ours had more pages
    os.rename(os.path.join(game, "atlas.png"), os.path.join(game, "atlas-1.png"))
    quiet(prax.export, d, game)
    assert "atlas-1.png" not in os.listdir(game) and "atlas-1.json" not in os.listdir(game) and "atlas-4.png" in os.listdir(game)
    write("atlas.json", '{"frames": {}, "meta": {"app": "another"}}')
    os.remove(os.path.join(game, "atlas.png"))
    said = quiet(prax.export, d, game)
    assert "EXIT export:" in said and "atlas.json" in said and "another" in open(os.path.join(game, "atlas.json")).read(), said
    if folds(d):  # review: Atlas.png is the file atlas.png would be written to
        other = tempfile.mkdtemp()
        open(os.path.join(other, "Atlas.png"), "w").write("theirs")
        assert "EXIT export: atlas.png" in quiet(prax.export, d, other) and open(os.path.join(other, "Atlas.png")).read() == "theirs"
    d, game = project('## kind: s\nbake: {"h": 4}\nx\n', [{"id": "a", "kind": "s", "subject": "x"}]), tempfile.mkdtemp()
    quiet(prax.take, d, "a", pic)
    quiet(prax.bake, d, {})
    open(os.path.join(game, "atlas.tres"), "w").write("mine")  # review: a page of stills gets no .tres, so nothing is in the way
    assert "1 frames" in quiet(prax.export, d, game, godot=True) and open(os.path.join(game, "atlas.tres")).read() == "mine"
    d, game = two_frame_seq(), tempfile.mkdtemp()
    quiet(prax.bake, d, {})
    quiet(prax.export, d, game)
    tres = os.path.join(game, "atlas.tres")
    open(tres, "w").write("mine")  # review: not from export, though the atlas.json beside it is
    quiet(prax.export, d, game)
    assert open(tres).read() == "mine" and "EXIT export: atlas.tres" in quiet(prax.export, d, game, godot=True) and open(tres).read() == "mine"
    os.remove(tres)
    quiet(prax.export, d, game, godot=True)
    quiet(prax.export, d, game, godot=True)
    page = '\n[ext_resource type="Texture2D" path="atlas-4.png" id="1"]\n'
    for text, beside in ((page, True), ('[gd_resource type="SpriteFrames" format=3]\n' + page, False)):  # review: of another type, or beside no atlas of ours
        open(os.path.join(game, "atlas-4.tres"), "w").write(text)
        open(os.path.join(game, "atlas-4.json"), "w").write('{"meta": {"app": "praxinoscope"}}' if beside else "{}")
        quiet(prax.export, d, game)
        assert open(os.path.join(game, "atlas-4.tres")).read() == text, text
        os.remove(os.path.join(game, "atlas-4.tres"))
    quiet(prax.export, d, game, godot=True)
    assert "SpriteFrames" in open(tres).read()
    quiet(prax.export, d, game)
    assert not os.path.exists(tres)


def test_nothing_is_written_through_a_link():
    # review of 0.2.0: out/a.json as a link to style.md, in a project from someone else, had run replace the style pack
    other = tempfile.mkdtemp()
    mine = os.path.join(other, "mine")

    def linked(d, *names):
        for f in names:
            os.makedirs(os.path.dirname(os.path.join(d, f)), exist_ok=True)
            if os.path.lexists(os.path.join(d, f)):
                os.remove(os.path.join(d, f))
            os.symlink(mine, os.path.join(d, f))

    def kept(d, *names):
        assert open(mine).read() == "mine" and not any(os.path.islink(os.path.join(d, f)) for f in names), names

    def f(srv, run):
        srv.answer = picture()
        d = sprites(assets=BASE_AND_COPY[:1])
        open(mine, "w").write("mine")
        linked(d, "out/a.json")
        run(d, backend="openrouter", model="g/full")
        kept(d, "out/a.json")
        os.remove(prax.out_png(d, "a"))
        os.symlink(os.path.join(other, "new.png"), prax.out_png(d, "a"))  # leads nowhere yet: not drawn, so run draws it
        run(d, backend="openrouter", model="g/full")
        assert os.listdir(other) == ["mine"] and side(d, "a") and not os.path.islink(prax.out_png(d, "a"))
        linked(d, "log.tsv")
        srv.calls[:] = []
        os.remove(prax.out_png(d, "a"))
        assert "EXIT log.tsv is a link to a file outside the project" in run(d, backend="openrouter", model="g/full") and not srv.calls
        kept(d)
    with_images(f)
    d = two_frame_seq()
    files = ("baked/w0.png", "baked/w.sheet.png", "baked/w.sheet.json", "baked/w.gif", "baked/w.onion.png", "baked/bake.json")
    linked(d, *files[:-1])
    quiet(prax.bake, d, {"force": True})
    kept(d, *files)
    os.rename(os.path.join(d, "baked"), os.path.join(other, "baked"))  # a linked folder is followed, but lint says so
    os.symlink(os.path.join(other, "baked"), os.path.join(d, "baked"))
    blocks, specs, assets, _ = prax.load(d)
    assert ["baked/ is a link to a folder outside" in w for w in prax.lint(d, blocks, assets, specs)[1]] == [True] and quiet(prax.bake, d, {}) == "baked 0\n"
    os.rename(os.path.join(d, "assets.json"), os.path.join(other, "assets.json"))  # review: another project's, which could not be written before
    os.symlink(os.path.join(other, "assets.json"), os.path.join(d, "assets.json"))
    open(os.path.join(d, "style.md"), "a").write("\n## look: ink\nInk.\n")
    before = open(os.path.join(other, "assets.json")).read()
    assert "assets.json is a link" in quiet(prax.explore, d, ["crow=a crow"], "c") and open(os.path.join(other, "assets.json")).read() == before
    linked(d, "review.tsv")
    json.dump({}, open(os.path.join(d, "out", "w0.json"), "w"))
    assert "review.tsv is a link" in quiet(prax.verdict, d, "w0", "reject", "x; rm") and os.path.exists(prax.out_png(d, "w0"))
    kept(d)


def test_a_full_disk_costs_no_file_that_was_there():
    # review of 0.2.0: explore, turn, "accept" and lift cut the old file off before they wrote the new one
    d = explored()
    path, real = os.path.join(d, "assets.json"), prax.json.dump
    before, rec = open(path).read(), open(os.path.join(d, "out", "pix.coin.json")).read()
    os.makedirs(os.path.join(d, "models"))
    open(os.path.join(d, "models", "m.glb"), "wb").write(b"glb")
    os.environ["BLENDER"] = fake_blender(d, 2)
    full = lambda o, f, **kw: real(o, f, **kw) if "job.json" in str(getattr(f, "name", "")) else f.write("[") and (_ for _ in ()).throw(OSError("disk full"))
    prax.json.dump = full
    try:
        for f in (lambda: prax.explore(d, ["bell=a bell"], "probe"), lambda: prax.turn(d, "models/m.glb", "m", "probe", views=1),
                  lambda: prax.verdict(d, "pix.coin", "accept")):
            try:
                assert "disk full" in quiet(f)
            except OSError:
                pass
            assert open(path).read() == before and open(os.path.join(d, "out", "pix.coin.json")).read() == rec
    finally:
        prax.json.dump = real
        del os.environ["BLENDER"]
    assert not glob.glob(os.path.join(d, "**", "*.part"), recursive=True)


def test_a_paid_picture_is_kept_somewhere():
    # review of 0.2.0: the picture was filed, its json was not, _rejected/ could not be written: the only copy was deleted
    def f(srv, run):
        srv.answer, d = picture(cost=0.5), sprites(assets=THREE)
        open(os.path.join(d, "_rejected"), "w").close()
        os.makedirs(os.path.join(d, "out", "a.json"))
        said = run(d, backend="openrouter", model="g/full")
        there = glob.glob(os.path.join(d, "a.unfiled-*.png"))
        assert "a\tSTOP" in said and "not sent again: a." in said and len(srv.calls) == 1 and not os.path.exists(prax.out_png(d, "a")), said
        assert len(there) == 1 and open(there[0], "rb").read() == png_bytes() and f"what came is in {os.path.basename(there[0])}" in said, said
    with_images(f)


def test_codex_cut_off_half_way_through_the_copy():
    # review of 0.2.0: twelve bytes of out.png were filed as ok while the whole picture lay in Codex's own folder
    def test(d, say, calls):
        exe = os.path.join(d, "bin", "codex")
        text = open(exe).read().replace('.save("out.png")', '.save("out.png"); open("out.png", "r+b").truncate(int(os.environ["FAKE_BYTES"]))')
        open(exe, "w").write(text)
        os.environ["FAKE_BYTES"] = "12"
        try:
            prax.run(d, {})
            assert "a\tFAIL" in say() and not os.path.exists(prax.out_png(d, "a")) and "out.png is not a whole picture" in open(os.path.join(d, "log.tsv")).read()
            store = os.path.join(prax.GENERATED, "t1")
            os.makedirs(store)
            open(os.path.join(store, "one.png"), "wb").write(png_bytes())
            open(os.path.join(store, "two.png"), "wb").write(png_bytes()[:20])  # newer, and cut off too
            open(os.path.join(store, "three.png"), "wb").write(b"\xff\xd8\xff")  # review: the first bytes of a JPEG
            open(os.path.join(store, "four.png"), "wb").write(png_bytes("WEBP")[:-1])
            os.utime(os.path.join(store, "one.png"), (1, 1))
            prax.run(d, {})
            assert open(prax.out_png(d, "a"), "rb").read() == png_bytes()
            for kind in ("JPEG", "WEBP"):  # whole, they are taken as they always were
                open(os.path.join(d, "pic"), "wb").write(png_bytes(kind))
                assert not prax.cut_off(os.path.join(d, "pic"))
        finally:
            del os.environ["FAKE_BYTES"]
    fake_codex(test)


def test_turn_keeps_what_was_edited_meanwhile_and_clears_away_what_it_no_longer_renders():
    # review of 0.2.0: turn wrote back the manifest it had read before Blender ran; after a turn with fewer views the
    # pictures of the others stayed in out/, where a new entry of that name looked drawn
    d = project("## kind: k\nA render.\n", [])
    os.makedirs(os.path.join(d, "models"))
    open(os.path.join(d, "models", "m.glb"), "wb").write(b"glb")
    path, read = os.path.join(d, "assets.json"), lambda: json.load(open(os.path.join(d, "assets.json")))
    os.environ["BLENDER"] = fake_blender(d, 2)
    spawn = prax.subprocess.run
    try:
        quiet(prax.turn, d, "models/m.glb", "m", "k", views=4)
        json.dump([{**a, "bake": {"h": 9}} if a["id"] == "m.s" else a for a in read()], open(path, "w"))
        quiet(prax.turn, d, "models/m.glb", "m", "k", views=4)
        assert [a.get("bake") for a in read()] == [{"h": 9} if a["id"] == "m.s" else None for a in read()], read()  # a person's, not the render's
        json.dump(read() + [{"id": "copy", "kind": "k", "subject": "x", "refs": [{"from": "m.w"}]}], open(path, "w"))
        before = read()
        assert "copy uses m.w" in quiet(prax.turn, d, "models/m.glb", "m", "k", views=2) and read() == before and os.path.exists(prax.out_png(d, "m.w"))
        json.dump(before[:-1], open(path, "w"))

        def edited(*a, **kw):
            json.dump(read() + [{"id": "new", "kind": "k", "subject": "x"}], open(path, "w"))
            return spawn(*a, **kw)
        old = {f: open(os.path.join(d, "out", f), "rb").read() for f in os.listdir(os.path.join(d, "out"))}
        whole = lambda: {f: open(os.path.join(d, "out", f), "rb").read() for f in os.listdir(os.path.join(d, "out"))} == old and read() == before[:-1]
        open(os.path.join(d, "_rejected"), "w").close()  # review: the others were dropped from the manifest, and their pictures stayed
        assert "turn: nothing written, cannot move pictures" in quiet(prax.turn, d, "models/m.glb", "m", "k", views=2, angle=50) and whole()
        os.remove(os.path.join(d, "_rejected"))
        dump = prax.json.dump

        def full(o, f, **kw):  # review: a render of the new angle beside the json of the old one passed for current
            if isinstance(o, dict) and o.get("id") == "m.w":
                raise OSError("disk full")
            return dump(o, f, **kw)
        prax.json.dump = full
        try:
            assert "EXIT turn: the renders could not all be filed (disk full)" in quiet(prax.turn, d, "models/m.glb", "m", "k", views=4, angle=50) and whole()
        finally:
            prax.json.dump = dump
        real = prax.os.replace

        def held(src, dst):  # review: one of them is open in another program
            if dst.endswith("m.n.png"):
                raise PermissionError("in use")
            real(src, dst)
        prax.os.replace = held
        try:
            assert "EXIT turn: the renders could not all be filed (in use)" in quiet(prax.turn, d, "models/m.glb", "m", "k", views=4, angle=50)
        finally:
            prax.os.replace = real
        assert "m.n" in prax.stale(d, *prax.load(d)[::2]) and not glob.glob(os.path.join(d, "**", "*.part"), recursive=True)
        quiet(prax.turn, d, "models/m.glb", "m", "k", views=4)
        assert prax.stale(d, *prax.load(d)[::2]) == {}
        prax.subprocess.run = edited
        said = quiet(prax.turn, d, "models/m.glb", "m", "k", views=2)
        assert [a["id"] for a in read()] == ["new", "m.s", "m.n"], read()
        assert sorted(os.listdir(os.path.join(d, "out"))) == ["m.n.json", "m.n.png", "m.s.json", "m.s.png"]
        assert sorted(os.listdir(os.path.join(d, "_rejected"))) == [f"m.{v}.dropped.{e}" for v in "ew" for e in ("json", "png")] and "m.w, m.e" in said, said
        prax.subprocess.run = spawn
        os.environ["BLENDER"] = os.path.join(d, "gone")
        assert "BLENDER=" in quiet(prax.turn, d, "models/m.glb", "m", "k", views=2)
    finally:
        prax.subprocess.run = spawn
        del os.environ["BLENDER"]


def test_a_sheet_cut_off_half_way_is_baked_again():
    # review of 0.2.0: frames newer than their drawings beside an old sheet passed for a finished bake
    d = two_frame_seq()
    im = Image.new("RGBA", (64, 64), (0, 0, 250, 255))
    im.save(prax.out_png(d, "w1"))
    os.utime(prax.out_png(d, "w1"), (2e9, 2e9))
    _, specs, assets, _ = prax.load(d)
    real, put = Image.Image.save, prax.os.replace
    files = lambda: {f: open(os.path.join(d, "baked", f), "rb").read() for f in os.listdir(os.path.join(d, "baked")) if f != "bake.json"}
    before = files()
    for where in ("w1.png", ".onion.png", ".gif"):  # review: a sheet of motion's was gone when its new one could not be written
        def stops(self, f, *a, **kw):
            if where in str(f):
                raise OSError("disk full")
            return real(self, f, *a, **kw)
        Image.Image.save = stops
        try:
            prax.bake(d, {})
            assert False
        except OSError:
            assert files() == before and any(prax.bake_old(d, specs, assets).values()), where
        finally:
            Image.Image.save = real

    def half(part, path):
        if str(path).endswith("w0.png"):
            raise OSError("disk full")
        put(part, path)
    prax.os.replace = half  # review: also between two frames, when the crop of both has changed
    try:
        prax.bake(d, {})
        assert False
    except OSError:
        now = files()
        assert now["w0.png"] == before["w0.png"] and now["w1.png"] != before["w1.png"] and "w.sheet.json" not in now
        os.utime(prax.out_png(d, "w1"), (1e9, 1e9))
        assert all(prax.bake_old(d, specs, assets).values())
    finally:
        prax.os.replace = put
    assert "w\tNOT BAKED" in quiet(prax.export, d) and quiet(prax.bake, d, {}) == "baked 2\n"
    old, gone = open(prax.baked_png(d, "w0"), "rb").read(), prax.os.remove

    def kept(path):
        if str(path).endswith(".sheet.json"):
            raise PermissionError("read-only")
        gone(path)
    Image.new("RGBA", (64, 64), (9, 9, 9, 255)).save(prax.out_png(d, "w0"))
    prax.os.remove = kept  # review: a sheet that cannot be taken away first must not end up beside new frames
    try:
        prax.bake(d, {"force": True})
        assert False
    except PermissionError:
        assert open(prax.baked_png(d, "w0"), "rb").read() == old
    finally:
        prax.os.remove = gone
    sheet = Image.open(os.path.join(d, "baked", "w.sheet.png"))
    assert sheet.getpixel((sheet.width - 1, sheet.height // 2)) == (0, 0, 250, 255)


def test_a_charge_is_read_however_it_is_written():
    # review of 0.2.0: a cost of "2E-2" was dropped, so the failure looked free and was sent again; "1e400" tokens threw
    # the paid picture away before it was filed
    openrouter = {"backend": "openrouter", "model": "g/full"}

    def f(srv, run):
        for cost, told in (("2E-2", "cost: $0.0200"), ("+0.02", "cost: $0.0200"), ("two cents", ""), ({"usd": 1}, ""), ("1e400", "")):
            for code in (429, 403):  # review: 403 stops the batch by itself, and there nothing said that it may have been charged
                srv.answer, srv.calls[:] = (code, {"error": {"message": "limited"}, "usage": {"cost": cost}}), []
                said = run(sprites(assets=THREE), wait="1", **openrouter)
                assert len(srv.calls) == 1 and "a\tSTOP" in said and "not sent again: a." in said and told in said, (code, cost, said)
        srv.answer, srv.calls[:], real = (429, {}), [], prax.http  # review: the same for fal's own way to say it
        prax.http = lambda url, *a, heads=None, **kw: (real(url, *a, heads=heads, **kw), heads is not None and heads.update({"x-fal-billable-units": "1e400"}))[0]
        try:
            said = run(sprites(assets=THREE), wait="1", backend="fal", model="f/klein")
        finally:
            prax.http = real
        assert len(srv.calls) == 1 and "not sent again: a." in said, said
        for cost in (None, 0, "0"):  # said to be free
            srv.answer, srv.calls[:] = (502, {"error": {"message": "boom"}, "usage": {"cost": cost}}), []
            assert "a\tFAIL" in run(sprites(assets=THREE[:1]), **openrouter) and len(srv.calls) == 2, cost
        for usage in ({"total_tokens": "1e400"}, {"total_tokens": [1]}, {"cost": "nan", "input_tokens": "-3"}, {"output_tokens": True}):
            d, srv.answer = sprites(assets=THREE[:1]), picture(**usage)
            assert "a\tok" in run(d, **openrouter) and open(prax.out_png(d, "a"), "rb").read() == png_bytes(), usage
            assert side(d, "a")["usage"] == {}, side(d, "a")
        srv.answer, srv.calls[:] = (429, {"error": {"message": "Key limit exceeded", "metadata": {"limit_source": "openrouter_key_limit"}}}), []
        said = run(sprites(assets=THREE), wait="1", **openrouter)
        assert "spending limit" in said and "STOPPED" in said and len(srv.calls) == 1, said
    with_images(f)


def test_a_fal_account_that_cannot_pay_stops_before_anything_moves():
    # review of 0.2.0: 402 from fal's price list passed for "price not known", and --stale moved the pictures
    def f(srv, run):
        d = sprites(assets=THREE[:1])
        prax.record(d, THREE[0], "v", os.path.join(d, "ref.jpg"), "an older prompt")
        real = prax.http
        escaped = SECRET.replace("key", "\\u006bey")
        for code, body in ((402, "{}"), (403, '{"detail": "User is locked. Reason: Exhausted balance."}'), (402, '{"detail": "locked %s"}' % escaped)):
            prax.http = lambda url, *a, **kw: (code, body) if "pricing" in url else real(url, *a, **kw)
            try:
                said = run(d, stale="1", backend="fal", model="f/klein")
            finally:
                prax.http = real
            assert "fal.ai/dashboard/billing" in said and "refused the key" not in said and escaped not in said and not srv.calls and os.path.exists(prax.out_png(d, "a")), said
    with_images(f)


def test_lift_shows_no_key_however_it_is_written():
    # review of 0.2.0: an error that repeats the key as "a\\/b" under "error" was shown as it came
    key = os.environ.get("FAL_KEY")
    os.environ["FAL_KEY"] = "test/key"
    try:
        for text in ('{"error": "bad key test\\/key"}', '{"error": "bad key test\\u002fkey"}', '["test\\/key"]', '{"detail": "test/key"}', "<p>test/key"):
            said = quiet(prax.fal_fail, "submit", 500, text)
            assert "***" in said and "key" not in said.replace("bad key", ""), said
    finally:
        os.environ.pop("FAL_KEY") if key is None else os.environ.__setitem__("FAL_KEY", key)


def test_narrow_takes_no_picture_from_outside():
    # review of 0.2.0: a drawing that is a link to a private picture became an anchor of the new pack, which run uploads
    d, other, dest = explored(), tempfile.mkdtemp(), os.path.join(tempfile.mkdtemp(), "new")
    Image.new("RGB", (8, 8)).save(os.path.join(other, "private.png"))
    os.remove(prax.out_png(d, "pix.coin"))
    os.symlink(os.path.join(other, "private.png"), prax.out_png(d, "pix.coin"))
    assert "outside the project" in quiet(prax.narrow, d, ["pix"], dest) and not os.path.exists(dest)


def test_serve_gives_a_strangers_page_no_way_to_act():
    # review of 0.2.0: an .html of the project ran as the library's own page and could file verdicts; so did HTML in "seconds"
    import contextlib, http.client, io, re, threading
    d = project("## kind: s\nx\n", [{"id": "a", "kind": "s", "subject": "x"}])
    os.makedirs(os.path.join(d, "out"))
    Image.new("RGB", (4, 4)).save(prax.out_png(d, "a"))
    for name in ("x.html", "x.svg", "x.xhtml", "out/fake.png.html"):
        open(os.path.join(d, name), "w").write("<script>1</script>")
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        threading.Thread(target=prax.serve, args=(d, 0, 0.05), daemon=True).start()
        for _ in range(100):
            if "http://" in said.getvalue():
                break
            threading.Event().wait(0.05)
    port = int(re.search(r":(\d+)/", said.getvalue()).group(1))

    def get(path):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("GET", path)
        r = c.getresponse()
        return r.status, r.getheader("Content-Type"), r.getheader("Content-Disposition"), r.getheader("X-Content-Type-Options")
    assert get("/out/a.png") == (200, "image/png", None, "nosniff")
    for name in ("x.html", "x.svg", "x.xhtml", "out/fake.png.html", "style.md"):
        assert get("/" + name) == (200, "application/octet-stream", "attachment", "nosniff"), name
    page = open(os.path.join(os.path.dirname(prax.__file__), "page.html")).read()
    assert "it.seconds + " not in page and "esc(it.seconds)" in page
    # and an id is not a piece of an address (hero#2), nor a name every object already has (constructor.x)
    assert re.findall(r'src="/\$\{(\w+)\(', page) and set(re.findall(r'src="/\$\{(\w+)\(', page)) == {"url"} and "Object.create(null)" in page


def test_no_record_says_where_your_files_lie_or_what_signs_an_address():
    # review of 0.2.0: log.tsv, describe.txt and a narrowed style.md had whole paths with the user's name in them, and
    # refs/sources.tsv, the errors and ps the signature of a link
    d, other = explored(), tempfile.mkdtemp()
    pic = os.path.join(other, "drawn.png")
    Image.new("RGB", (8, 8)).save(pic)
    quiet(prax.take, d, "pix.coin", pic)
    os.rename(pic, os.path.join(d, "mine.png"))
    quiet(prax.take, d, "pix.coin", os.path.join(d, "mine.png"))
    log = open(os.path.join(d, "log.tsv")).read()
    assert "taken from drawn.png" in log and "taken from mine.png" in log and d not in log and other not in log, log
    quiet(prax.narrow, d, ["pix"], os.path.join(other, "new"))
    assert d not in open(os.path.join(other, "new", "style.md")).read()
    bin_, path = os.path.join(d, "bin"), os.environ["PATH"]
    os.makedirs(bin_)
    open(os.path.join(bin_, "codex"), "w").write(f"#!{sys.executable}\nimport sys\nprint(sys.argv[-1])\n")
    os.chmod(os.path.join(bin_, "codex"), 0o755)
    os.environ["PATH"] = bin_ + os.pathsep + path
    try:
        quiet(prax.describe, d, ["mine.png", os.path.join(d, "mine.png")], "what is it?")
    finally:
        os.environ["PATH"] = path
    told = open(os.path.join(d, "describe.txt")).read()
    assert "ref1 = mine.png, ref2 = mine.png" in told and d not in told, told

    def f(srv, run):
        spawn, seen = prax.subprocess.run, []
        prax.subprocess.run = lambda cmd, **kw: seen.append(" ".join(cmd)) or spawn(cmd, **kw)
        address = srv.url.replace("http://", "http://me:PASS@") + "/pic?id=7&X-Amz-Signature=SIGNED&token=SIGNED&sign=SIGNED&passcode=SIGNED&HM=SIGNED&w=2&design=7&author=me&keyword=crow" + "".join(
            f"&{k}=SIGNED" for k in ("apiKey", "apikey", "API_KEY", "accessToken", "X%2DAmz%2DDate", "sig", "se", "Expires", "Key-Pair-Id"))
        try:
            said = quiet(prax.ref, d, address, "crow") + quiet(prax.ref, d, srv.url.replace("127", "me:PASS@127") + "/v1?sig=SIGNED", "page")
        finally:
            prax.subprocess.run = spawn
        tsv = open(os.path.join(d, "refs", "sources.tsv")).read()
        assert srv.url + "/pic?id=7&w=2&design=7&author=me&keyword=crow\t" in tsv and tsv.count("\n") == 1 and os.path.exists(os.path.join(d, "refs", "crow.png")), (tsv, said)
        real, prax.os.path.commonpath = prax.os.path.commonpath, lambda paths: (_ for _ in ()).throw(ValueError("Paths don't have the same drive"))
        try:
            assert prax.called(d, os.path.join(other, "pic.png")) == "pic.png"  # review: Windows, the picture on D:
        finally:
            prax.os.path.commonpath = real
        assert "is not a picture" in said and not any(w in tsv + said + " ".join(seen) for w in ("SIGNED", "PASS")), (tsv, said, seen)
    with_images(f)


def test_opaque_frames_are_cropped_to_what_is_drawn():
    # review of 0.2.0: aligning left see-through borders on an opaque frame, and then its whole background counted as the
    # drawing; a yellow part on white was cut away, too light for a threshold meant for alpha
    def bake(boxes, align, extra=None):
        d = project('## kind: c\nbake: {"align": %s}\nx\n' % align, [{"id": f"w{i}", "kind": "c", "subject": "x", "seq": "w"} for i in range(len(boxes))])
        os.makedirs(os.path.join(d, "out"))
        for i, b in enumerate(boxes):
            im = Image.new("RGB", (128, 128), "white")
            ImageDraw.Draw(im).rectangle(b, fill="black")
            if extra:
                ImageDraw.Draw(im).rectangle(extra, fill="yellow")
            im.save(prax.out_png(d, f"w{i}"))
        quiet(prax.bake, d, {})
        return [Image.open(prax.baked_png(d, f"w{i}")) for i in range(len(boxes))]
    ims = bake([(30, 40, 80, 90), (38, 40, 88, 90)], "true")
    assert max(im.width for im in ims) <= 53 and ims[0].height <= 53 and ims[0].size == ims[1].size, [im.size for im in ims]
    assert all(im.getchannel("A").getextrema() == (255, 255) for im in ims)  # no holes at the edge either
    d = project('## kind: c\nbake: {"crop": false}\nx\n', [{"id": f"w{i}", "kind": "c", "subject": "x", "seq": "w"} for i in (0, 1)])
    os.makedirs(os.path.join(d, "out"))
    for colour in ("red", "yellow"):  # review: yellow on white, too little of a difference in grey, stayed where frame 0 has it
        for i, (body, hand) in enumerate(((60, 236), (92, 210))):  # review: the hand frame 0 has at the edge came back in frame 1
            im = Image.new("RGB", (256, 256), "white")
            ImageDraw.Draw(im).rectangle((body, 60, body + 80, 200), fill="black")
            ImageDraw.Draw(im).rectangle((hand, 120, hand + 12, 132), fill=colour)
            im.save(prax.out_png(d, f"w{i}"))
        quiet(prax.bake, d, {"force": True})
        im = Image.open(prax.baked_png(d, "w1")).convert("RGB")
        hand = [x for x in range(256) if im.getpixel((x, 126))[0] > 150 and im.getpixel((x, 126))[2] < 100]
        assert hand and max(hand) < 200 and im.getpixel((255, 126)) == (255, 255, 255), (colour, hand)
        onion = Image.open(os.path.join(d, "baked", "w.onion.png"))  # and the onion picture shows that it moved
        assert onion.getpixel((256 + hand[len(hand) // 2], 256 + 126)) == (255, 45, 149), colour
    ims = bake([(30, 40, 80, 90)] * 2, "false", (81, 60, 100, 70))
    assert ims[0].size == (71, 51), ims[0].size


def test_a_fixed_frame_keeps_its_ratio_and_a_renders_floor():
    # review of 0.2.0: "ar": "1:1" of a 4x3 picture gave 100x75; cutting a render to "ar" left its floor point where it was before
    one = prax.bake_one(Image.new("RGBA", (4, 3), "red"), {"ar": "1:1", "w": 100})
    assert one.size == (100, 100), one.size
    assert prax.bake_one(Image.new("RGBA", (1, 3), "red"), {"ar": "2:1", "h": 64}).size == (64, 64)  # review: a crop of no pixels
    d = project('## kind: r\nbake: {"ar": "2:1"}\nx\n', [{"id": "m.walk.s.00", "kind": "r", "subject": "x", "seq": "m.walk.s", "render": {"model": "m.glb"}}])
    os.makedirs(os.path.join(d, "out"))
    im = Image.new("RGBA", (100, 100))
    ImageDraw.Draw(im).rectangle((40, 30, 60, 69), fill="red")  # its feet are on the floor, at 0.7
    im.save(prax.out_png(d, "m.walk.s.00"))
    json.dump({"ground": [0.5, 0.7]}, open(os.path.join(d, "out", "m.walk.s.00.json"), "w"))
    quiet(prax.bake, d, {})
    meta = json.load(open(os.path.join(d, "baked", "m.walk.s.sheet.json")))
    assert meta["size"] == [100, 50] and meta["anchor"] == [50, 45], meta
    # and scene puts that point where it is told to, as the engine does
    quiet(prax.scene, d, os.path.join(d, "shot.png"), "100x100", puts=["m.walk.s.00:50:80:50"])
    Image.new("RGB", (7, 7), "blue").save(os.path.join(d, "dot.png"))
    quiet(prax.scene, d, os.path.join(d, "dots.png"), "20x20", puts=["dot.png:10:10:7"])  # review: what has no foot of its own stays centred
    dots = Image.open(os.path.join(d, "dots.png")).convert("RGB")
    assert [x for x in range(20) if dots.getpixel((x, 5)) == (0, 0, 255)] == list(range(7, 14))
    e = project('## kind: r\nbake: {"h": 14}\nx\n', [{"id": "n.s", "kind": "r", "subject": "x", "seq": "n", "render": {"model": "m.glb"}}])
    os.makedirs(os.path.join(e, "out"))
    Image.new("RGBA", (8, 14), "red").save(prax.out_png(e, "n.s"))
    json.dump({"ground": [0.75, 1]}, open(os.path.join(e, "out", "n.s.json"), "w"))
    quiet(prax.bake, e, {})
    quiet(prax.scene, e, os.path.join(e, "s.png"), "20x20", puts=["n.s:10:10:6"])  # review: 3 wide, by its height it went 1 px left
    s = Image.open(os.path.join(e, "s.png")).convert("RGB")
    assert [x for x in range(20) if s.getpixel((x, 7)) == (255, 0, 0)] == [8, 9, 10]
    shot = Image.open(os.path.join(d, "shot.png")).convert("RGB")
    assert shot.getpixel((50, 79)) == (255, 0, 0) and shot.getpixel((50, 80)) == (0, 0, 0), [shot.getpixel((50, y)) for y in range(70, 90)]


def test_a_frame_that_lasts_no_time_breaks_no_export():
    # review of 0.2.0: an action of one key frame, or "ms": 0, passed lint and stopped export --godot with a division by zero
    entry = lambda aid, ms: {"id": aid, "kind": "s", "subject": "x", "seq": "w", "ms": ms}
    d = project('## kind: s\nbake: {"h": 4, "align": false}\nx\n', [entry("w1", 0), entry("w2", 80), entry("w3", "fast")])
    blocks, specs, assets, _ = prax.load(d)
    assert [w.split(":")[0] for w in prax.lint(d, blocks, assets, specs)[1]] == ["w1", "w3"], prax.lint(d, blocks, assets, specs)
    json.dump([entry("w1", 0), entry("w2", 80)], open(os.path.join(d, "assets.json"), "w"))
    os.makedirs(os.path.join(d, "out"))
    for aid in ("w1", "w2"):
        Image.new("RGB", (8, 8), "red").save(prax.out_png(d, aid))
    quiet(prax.bake, d, {})
    assert "2 frames" in quiet(prax.export, d, godot=True) and '"speed": 8.0' in open(os.path.join(d, "export", "atlas.tres")).read()
    import types
    src = open(os.path.join(os.path.dirname(prax.__file__), "turn.py")).read()
    space = {"job": {"fps": 10}, "sc": types.SimpleNamespace(render=types.SimpleNamespace(fps=24), frame_start=1)}
    exec(compile(src[src.index("def span("):src.index("\ndef at(")], "turn.py", "exec"), space)
    assert space["span"](types.SimpleNamespace(frame_range=(5, 5))) == ([5], 100)
    assert "--fps is a number of frames above 0" in quiet(prax.turn, d, "m.glb", "m", "s", fps=0)
    # and a name that starts two actions is asked about, not settled by which comes first
    part = src[src.index("act = None\n"):src.index("\nuse(None)")]
    acts = [types.SimpleNamespace(name=n) for n in ("WalkFast", "WalkSlow", "Run")]

    def pick(action):
        space = {"sys": sys, "job": {"action": action}, "actions": [a.name for a in acts], "bpy": types.SimpleNamespace(data=types.SimpleNamespace(actions=acts))}
        try:
            exec(compile(part, "turn.py", "exec"), space)
        except SystemExit as e:
            return str(e)
        return space["act"].name
    assert pick("run") == "Run" and pick("walks") == "WalkSlow" and "WalkFast, WalkSlow" in pick("walk") and "it has" in pick("jump")


def test_a_name_with_a_leading_dot_and_a_folder_with_brackets_are_found():
    # review of 0.2.0: a glob skips .w.sheet.json, and takes the brackets of art[1] for a pattern
    d = os.path.join(tempfile.mkdtemp(), "art[1]")
    os.rename(project('## kind: s\nbake: {"h": 4}\nx\n', [{"id": "w1", "kind": "s", "subject": "x", "seq": ".w"}]), d)
    os.makedirs(os.path.join(d, "out"))
    Image.new("RGB", (8, 8), "red").save(prax.out_png(d, "w1"))
    quiet(prax.bake, d, {})
    os.makedirs(os.path.join(d, "models"))
    for f in ("baked/._.w.sheet.json", "models/._m.json"):  # review: macOS's own, on a disk that is not its kind
        open(os.path.join(d, f), "wb").write(b"\0\5\x16\7\xff")
    quiet(prax.export, d)
    assert json.load(open(os.path.join(d, "export", "atlas.json")))["animations"] == {".w": ["w1"]} and prax.lift_stale(d) == {}
    json.dump({"source": "out/w1.png", "source_sha1": prax.file_sha1(prax.out_png(d, "w1"))}, open(os.path.join(d, "models", ".m.json"), "w"))
    assert prax.lift_stale(d) == {"models/.m.glb": "missing (its .json is still there; lift again)"}  # it said ok without the model
    open(os.path.join(d, "models", ".m.glb"), "wb").close()
    assert prax.lift_stale(d) == {"models/.m.glb": "ok"}
    os.rename(os.path.join(d, "models", ".m.json"), os.path.join(d, "models", "._x.json"))  # review: a name of ours that only begins alike
    assert list(prax.lift_stale(d)) == ["models/._x.glb"]


def test_check_sees_the_transparency_of_a_palette_picture():
    # review of 0.2.0: a palette PNG with a see-through colour was told it has no transparent background, and its
    # silhouette was not compared; without any transparency nothing said that it could not be
    d = project('## kind: s\nspec: {"alpha": true}\nx\n\n## kind: plain\nx\n', [{"id": "a", "kind": "s", "subject": "x"}, {"id": "b", "kind": "s", "subject": "x", "refs": [{"from": "a", "keep": "all", "same": "silhouette"}]},
                {"id": "c", "kind": "plain", "subject": "x", "refs": [{"from": "a", "keep": "all", "same": "silhouette"}]}])
    os.makedirs(os.path.join(d, "out"))
    for aid, box in (("a", (20, 20, 40, 40)), ("b", (10, 10, 50, 50))):
        im = Image.new("P", (64, 64), 0)
        im.putpalette([255, 0, 255, 0, 0, 0])
        im.paste(1, box)
        im.save(prax.out_png(d, aid), transparency=0)
    Image.new("RGB", (64, 64)).save(prax.out_png(d, "c"))
    said = quiet(prax.check, d, []).splitlines()
    assert said[0] == "a\tOK" and said[1].startswith("b\tWARN silhouette moved") and said[2] == "c\tWARN silhouette not compared with a: the picture has no transparency", said


def test_check_names_a_grey_part_the_removal_of_the_background_took():
    # Neon's ink set: soft holes in the grey of three props, check said OK, and on a dark page one looked through them
    from PIL import ImageFilter

    def thing(inside, ring=(0, 0, 0, 255)):
        """A 400 px prop, grey with a black outline; inside(draw) paints on its body, whose alpha then replaces what was there."""
        im = Image.new("RGBA", (400, 400))
        ImageDraw.Draw(im).rounded_rectangle((40, 40, 359, 359), 30, (207, 207, 207, 255), ring, 8)
        return inside(im) or im

    def hole(im, box=(120, 120, 280, 280), least=0, blur=20):
        a = Image.new("L", im.size, 255)
        ImageDraw.Draw(a).rectangle(box, fill=least)
        im.putalpha(ImageChops.darker(im.getchannel("A"), a.filter(ImageFilter.GaussianBlur(blur))))

    def glass(im):  # the pane ends at its outline
        ImageDraw.Draw(im).rectangle((100, 100, 300, 199), (200, 210, 215, 90), (0, 0, 0, 255), 6)
        ImageDraw.Draw(im).rectangle((100, 200, 300, 300), (200, 210, 215, 220), (0, 0, 0, 255), 6)

    def cage(im):
        for x in range(60, 330, 30):
            ImageDraw.Draw(im).rectangle((x, 60, x + 20, 340), (0, 0, 0, 0))

    def lamp(im):  # a yellow light that fades, in a ring
        light = Image.new("RGBA", im.size, (255, 210, 60, 255))
        light.putalpha(Image.radial_gradient("L").resize(im.size).point(lambda v: 255 - v))
        im.paste(light.crop((60, 60, 340, 340)), (60, 60))

    def halo(im):  # soft all round: nothing encloses it
        im.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(9)))
    wrong = {"hole": thing(hole), "faint": thing(lambda im: hole(im, least=215)), "white": thing(lambda im: im.paste((255, 255, 255, 255), (80, 80, 320, 320)) or hole(im))}
    right = {"whole": thing(lambda im: None), "glass": thing(glass), "cage": thing(cage), "lamp": thing(lamp), "halo": thing(halo)}
    d = project('## kind: s\nspec: {"alpha": true}\nx\n\n## kind: light\nbake: {"size": 64, "glow": true}\nx\n',
                [{"id": i, "kind": "s", "subject": "x"} for i in [*wrong, *right]] + [{"id": "glow", "kind": "light", "subject": "x"}])
    os.makedirs(os.path.join(d, "out"))
    for i, im in {**wrong, **right, "glow": wrong["hole"]}.items():
        im.save(os.path.join(d, "out", i + ".png"))
    said = dict(l.split("\t") for l in quiet(prax.check, d, []).splitlines())
    assert [i for i in said if "half see-through inside" in said[i]] == list(wrong), said
    assert [said[i] for i in right] == ["OK"] * len(right), said
    # the repair is asked for, entry by entry; then check has nothing more to say
    grey = {"fill": "#cfcfcf", "crop": False}
    old, new = prax.bake_one(wrong["hole"], {"crop": False}), prax.bake_one(wrong["hole"], grey)
    assert old.getpixel((200, 200))[3] < 10 and new.getpixel((200, 200)) == (207, 207, 207, 255)
    assert new.getpixel((5, 5))[3] == 0 and new.getpixel((44, 200)) == (0, 0, 0, 255)
    assert ImageChops.difference(prax.bake_one(right["halo"], grey), prax.bake_one(right["halo"], {"crop": False})).getbbox() is None
    assets = json.load(open(os.path.join(d, "assets.json")))
    json.dump([{**a, "bake": {"fill": "cfcfcf"}} for a in assets], open(os.path.join(d, "assets.json"), "w"))
    assert "hole\tOK" in quiet(prax.check, d, ["hole"])
    # one pixel wide, from outside into the hole: check, which looks at a small copy, sees it, but no fill would stay in
    big = wrong["hole"].resize((1600, 1600))
    ImageDraw.Draw(big).line((800, 0, 800, 800), (0, 0, 0, 0))
    big.save(os.path.join(d, "out", "hole.png"))
    assert "its \"fill\" does not reach it" in quiet(prax.check, d, ["hole"])
    for fill in (False, "xx"):  # lint names it; check goes on
        json.dump([{"id": "hole", "kind": "s", "subject": "x", "bake": {"fill": fill}}], open(os.path.join(d, "assets.json"), "w"))
        assert "or give its \"bake\" a \"fill\"" in quiet(prax.check, d, [])
    for alpha in (241, 245):  # a pane that is nearly solid
        pane = thing(lambda im: ImageDraw.Draw(im).rectangle((100, 100, 300, 300), (200, 210, 215, alpha), (0, 0, 0, 255), 6) and None)
        assert prax.eaten(pane) == 0, alpha
    both = Image.new("RGBA", (400, 400), (200, 200, 200, 255))  # such a pane does not hide a hole beside it
    hole(both, (30, 30, 70, 70), 100, 4)
    ImageDraw.Draw(both).rectangle((110, 10, 390, 390), (200, 200, 200, 245), (0, 0, 0, 255), 6)
    assert prax.eaten(both) > 0
    ImageDraw.Draw(both).rectangle((10, 10, 90, 90), (200, 200, 200, 100), (0, 0, 0, 255), 4)  # two panes, neither of which fades
    assert prax.eaten(both) == 0
    gap = Image.new("RGBA", (256, 256), (200, 200, 200, 255))  # a gap with a soft edge, one pixel of it
    ImageDraw.Draw(gap).rectangle((32, 32, 223, 223), (200, 200, 200, 0), (200, 200, 200, 220))
    assert prax.eaten(gap) == 0
    for at in (300, 301):  # wherever it falls on the grid of the small copy
        im = Image.new("RGBA", (1024, 1024), (200, 200, 200, 255))
        hole(im, (at, at, at + 423, at + 423), 64, 10)
        assert 0.15 < prax.eaten(im) < 0.25, at
    json.dump([{"id": i, "kind": "s", "subject": "x", "seq": "walk"} for i in ("whole", "faint")], open(os.path.join(d, "assets.json"), "w"))
    assert "give the \"bake\" of whole a \"fill\", for all frames of walk" in quiet(prax.check, d, ["faint"])
    open(os.path.join(d, "style.md"), "w").write("## kind: s\nbake: 64\nx\n")  # lint names it; check still looks
    assert "faint\tWARN half see-through" in quiet(prax.check, d, [])


def test_words_that_look_like_settings_and_colours_with_a_hash():
    # review of 0.2.0: a note that begins with "bake:" stopped every command, and a palette of "#ff0000" a bake
    d = project('## kind: s\nbake: {"palette": ["#ff0000", "0000ff"]}\nx\n\n## notes\nbake: not before the crow is approved\n', [{"id": "a", "kind": "s", "subject": "x"}])
    blocks, specs, _, _ = prax.load(d)
    assert "not before the crow" in blocks["notes"] and "notes" not in specs
    os.makedirs(os.path.join(d, "out"))
    Image.new("RGB", (8, 8), (240, 10, 0)).save(prax.out_png(d, "a"))
    assert quiet(prax.bake, d, {}) == "baked 1\n" and Image.open(prax.baked_png(d, "a")).convert("RGB").getpixel((0, 0)) == (255, 0, 0)
    open(os.path.join(d, "style.md"), "w").write("## kind: s\nbake: {h: 4}\nx\n")
    assert "EXIT style.md, ## kind: s: bake: is not JSON" in quiet(prax.bake, d, {})


def test_accepting_one_state_does_not_approve_a_mix_of_two():
    # review of 0.2.0: drawn from A with x.png, accepted as B with y.png: B with x.png, which nobody has seen, passed for current
    d = project("## kind: s\nx\n", [])
    path = os.path.join(d, "assets.json")
    for f in ("x.png", "y.png"):
        Image.new("RGB", (4, 4)).save(os.path.join(d, f))

    def state(subject, ref):
        json.dump([{"id": "a", "kind": "s", "subject": subject, "refs": [{"from": ref}]}], open(path, "w"))
        return prax.stale(d, *prax.load(d)[::2])
    state("A", "x.png")
    quiet(prax.take, d, "a", os.path.join(d, "x.png"))
    assert state("B", "y.png") == {"a": "prompt changed"}
    prax.verdict(d, "a", "accept")
    assert state("B", "y.png") == {} and state("A", "x.png") == {}
    assert state("B", "x.png") == {"a": "refs changed"} and state("A", "y.png") == {"a": "refs changed"}
    rec = side(d, "a")  # as in test/cards: accepted by a version that did not note the refs, so with those it was drawn from
    del rec["accepted"]["refs"]
    json.dump(rec, open(os.path.join(d, "out", "a.json"), "w"))
    assert state("B", "x.png") == {} and state("B", "y.png") == {"a": "refs changed"}


def test_a_redraw_within_the_same_second_counts():
    # review of 0.2.0: a base replaced in the second its copy was drawn in left the copy current; with take that is quick
    import datetime
    d = project("## kind: s\nx\n", [{"id": "base", "kind": "s", "subject": "x"}, {"id": "copy", "kind": "s", "subject": "x", "refs": [{"from": "base", "keep": "all"}]}])
    pic = os.path.join(d, "p.png")
    Image.new("RGB", (4, 4)).save(pic)
    clock, real = [100], prax.now

    def now():
        clock[0] += 1
        return real(datetime.datetime(2026, 12, 24, 10, 0, 0, clock[0]))
    prax.now = now
    try:
        stale = lambda: prax.stale(d, *prax.load(d)[::2])
        for aid in ("base", "copy"):
            quiet(prax.take, d, aid, pic)
        assert stale() == {} and side(d, "copy")["drawn"] == "2026-12-24 10:00:00"
        quiet(prax.take, d, "base", pic)
        assert stale() == {"copy": "redrawn since: base"}
        prax.verdict(d, "copy", "accept")
        assert stale() == {}
        quiet(prax.take, d, "base", pic)
        assert stale() == {"copy": "redrawn since: base"}
    finally:
        prax.now = real
    for aid in ("base", "copy"):  # as 0.2.2 wrote them, in one second: they stay current
        rec = side(d, aid)
        json.dump({k: v for k, v in rec.items() if k not in ("drawn_us", "accepted")}, open(os.path.join(d, "out", aid + ".json"), "w"))
    assert stale() == {}


def test_what_an_agent_is_told_says_what_to_do():
    # review of 0.2.0: "run bake first" after a bake that had nothing to bake; the size of a cut before its inset; the
    # error of a describe that failed saved as its answer; undrawn subjects that a narrowed pack silently lacks
    d = project("## kind: s\nx\n", [{"id": "a", "kind": "s", "subject": "x"}, {"id": "b", "kind": "s", "subject": "x", "refs": [{"from": "./out/a.png", "keep": "all"}]}])
    pic = os.path.join(d, "p.png")
    Image.new("RGB", (192, 96)).save(pic)
    quiet(prax.take, d, "a", pic)
    blocks, specs, assets, _ = prax.load(d)
    assert prax.lint(d, blocks, assets, specs) == ([], ["b: ref './out/a.png' is the picture of a: write \"from\": \"a\", or a change of a goes unnoticed"])
    ref = assets["b"]["refs"][0]
    if os.path.exists(os.path.join(d, "out", "A.png")):  # review: on macOS and Windows that is a's picture too
        ref["from"] = "out/A.png"
        assert "is the picture of a" in str(prax.lint(d, blocks, assets, specs)[1])
    ref["from"] = "out/a.png"
    if not folds(d):  # review: where Crow and crow are two files, the last one hid the other
        assert "is the picture of a:" in str(prax.lint(d, blocks, {**assets, "A": {**assets["a"], "id": "A"}}, specs)[1])
    ref["from"] = "a\0b"  # review: a traceback
    assert "neither an id nor a file" in str(prax.lint(d, blocks, assets, specs)[0])
    ref["from"] = "out/a.png"
    del ref["keep"]  # review: a style reference is not followed by its id either, so nothing is promised
    ref["from"] = "out/a.png"
    assert prax.lint(d, blocks, assets, specs) == ([], [])
    assets["a\0b"] = {**assets["a"], "id": "a\0b"}  # review: lint ended in a traceback before it could name it
    assert any("the id" in e for e in prax.lint(d, blocks, assets, specs)[0])
    assert "no kind has a bake: line" in quiet(prax.export, d)
    said = quiet(prax.cut, d, "p.png", "2x1", inset=0.03)
    w, h = Image.open(os.path.join(d, "refs", "p-r1c1.png")).size
    assert f"({w}x{h} each)" in said and w < 96, said
    Image.new("RGB", (200, 96)).save(os.path.join(d, "q.png"))
    assert "each at least 1" in quiet(prax.cut, d, "q.png", "-2x-1")
    assert "(63x90 or 62x90 each)" in quiet(prax.cut, d, "q.png", "3x1", inset=0.03)  # review: said the last cell's size for all
    bin_, path = os.path.join(d, "bin"), os.environ["PATH"]
    os.makedirs(bin_)
    open(os.path.join(bin_, "codex"), "w").write(f"#!{sys.executable}\nimport sys\nsys.exit('error: not logged in')\n")
    os.chmod(os.path.join(bin_, "codex"), 0o755)
    os.environ["PATH"] = bin_ + os.pathsep + path
    try:
        said = quiet(prax.describe, d, ["p.png"], "what is it?")
    finally:
        os.environ["PATH"] = path
    assert "EXIT describe: Codex failed" in said and "not logged in" in said and not os.path.exists(os.path.join(d, "describe.txt")), said
    d = explored()
    for ext in ("png", "json"):
        os.remove(os.path.join(d, "out", "pix.coin." + ext))
    said = quiet(prax.narrow, d, ["pix"], os.path.join(d, "new"))
    assert "not drawn, so not in the new pack: pix.coin" in said and "hero\tno style reference" in said, said


def test_the_showcase_scripts_delete_and_count_only_what_is_theirs():
    # review of 0.2.0: a full gallery build deleted every 03-xyz.jpg before it looked for its projects; --only intro needed
    # them all; pictures of an API, or filed by take, counted as Codex drawings
    here = os.path.join(os.path.dirname(os.path.abspath(prax.__file__)), "..", "..", "..", "showcase")
    if not os.path.exists(here):
        return  # the skill alone, installed
    sys.path.insert(0, here)
    import build, reddit
    src, out, argv = tempfile.mkdtemp(), tempfile.mkdtemp(), sys.argv
    for name in ("03-sketch.jpg", "07-intro.jpg"):
        open(os.path.join(out, name), "w").write("mine")
    card, reddit.intro_card = reddit.intro_card, lambda banner: Image.new("RGB", (reddit.W, reddit.H))
    try:
        sys.argv = ["reddit.py", "--src", src, "--out", out]
        try:
            reddit.main()
            assert False, "there are no projects"
        except (OSError, SystemExit):
            assert sorted(os.listdir(out)) == ["03-sketch.jpg", "07-intro.jpg"]
        sys.argv += ["--only", "intro"]
        placing, prax.placing = prax.placing, lambda path: (_ for _ in ()).throw(OSError(28, "No space left on device"))
        try:  # review: the earlier card was gone by the time the new one could not be written
            quiet(reddit.main)
            assert False, "the disk is full"
        except OSError:
            assert sorted(os.listdir(out)) == ["03-sketch.jpg", "07-intro.jpg"]
        finally:
            prax.placing = placing
        quiet(reddit.main)
        assert sorted(os.listdir(out)) == ["01-intro.jpg", "03-sketch.jpg"]  # an earlier number of the same card goes
    finally:
        reddit.intro_card, sys.argv = card, argv
    os.makedirs(os.path.join(src, "test", "x"))
    assert "0 drawings in 0 logs" in quiet(build.numbers, src)
    line = "12-01 10:00:00\ta\tok\t%ds\t{\"input_tokens\": 100}\t%s"
    open(os.path.join(src, "test", "x", "log.tsv"), "w").write("\n".join((
        line % (60, ""), line % (70, "") + "\tcodex", line % (0, "taken from a.png") + "\tcodex", line % (2, "") + "\tfal\tf/klein\t0.01")))
    assert "2 drawings in 1 logs; median 65" in quiet(build.numbers, src), quiet(build.numbers, src)


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
