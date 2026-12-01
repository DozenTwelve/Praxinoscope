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


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
