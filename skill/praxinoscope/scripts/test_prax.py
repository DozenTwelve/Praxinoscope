#!/usr/bin/env python3
"""Self-check for prax.py's local parts (no Codex calls):  uv run --with pillow test_prax.py"""
import json, os, sys, tempfile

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


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
