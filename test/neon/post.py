#!/usr/bin/env python3
"""Neon 1987's own post step: the model's pixel art onto a real grid and one shared palette.

    uv run --with pillow post.py            # out/<id>.png -> pix/<id>.png for everything drawn
    uv run --with pillow post.py room       # pix/room.png: a 480x270 test room built from the pixels, shown 4x

The model draws "pixel art" at ~1254 px with blocks that are not on an exact grid. Each kind is boxed down to the size
the game shows it at, snapped to PALETTE, and the alpha cut to on/off. Lights keep their black ground (added in-game).
"""
import json, os, sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE = {"tile": 64, "prop": 56, "decal": 40, "light": 96, "char": 40, "wall": 8}  # long side (a wall: its thickness); a tile covers 2x2 cells of 32
PALETTE = ["0b0710", "24132f", "3d1f4d", "5e2a6e", "ff2d95", "ff7ac6", "ffd1ea", "00e5ff", "6ff3ff", "0a7f99",
           "ff8a1f", "ffb35c", "ffe14d", "fff6b0", "2fbf71", "137a4a", "a86b3c", "6b3f22", "e8e0d0", "9a92a6",
           "5a5466", "c8102e", "1d3fbf", "ffffff"]
# floors are background: only dark, close-in-brightness colours, so a floor drawn too loud is pulled back down
FLOOR = ["1a1420", "2a2033", "3a2d45", "4a3d55", "14262b", "1f3a3f", "2c4d52", "2b1d18", "45302a", "5c4436",
         "262b2e", "3a3f42", "4f5457", "1f2e22", "2f4532", "243548", "34495e", "6b5a3a"]


def snap(im, colours=PALETTE):
    pal = Image.new("P", (1, 1))
    flat = [int(h[i:i + 2], 16) for h in colours for i in (0, 2, 4)]
    pal.putpalette(flat + flat[-3:] * (256 - len(colours)))
    return im.convert("RGB").quantize(palette=pal, dither=Image.Dither.NONE).convert("RGB")


def seamless(im):
    """The model does not reliably draw tiles that wrap. Blend in a copy shifted by half: its edges are this picture's
    middle, which wraps by construction; the middle stays the original."""
    from PIL import ImageChops
    w, h = im.size
    shifted = ImageChops.offset(im, w // 2, h // 2)
    mask = Image.new("L", (w, h))
    mask.putdata([int(255 * min(1, 2.5 * min(x, w - 1 - x) / w) * min(1, 2.5 * min(y, h - 1 - y) / h))
                  for y in range(h) for x in range(w)])
    return Image.composite(im, shifted, mask)


def bake(aid, kind):
    im = Image.open(os.path.join(HERE, "out", aid + ".png")).convert("RGBA")
    n = SIZE[kind]
    if kind == "tile":
        im = seamless(im.resize((256, 256), Image.BOX))
    elif kind in ("prop", "decal", "char", "wall"):  # the size is the thing itself, not the empty margin around it
        im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 110 else 0).getbbox() or (0, 0, *im.size))
    elif kind == "light":  # the model's "black" is a little grey: added in-game it would show as a box
        im = Image.eval(im.convert("RGB"), lambda v: max(0, v - 24) * 255 // 231)
        # the glow often runs to the picture's edge; on a dark floor that edge shows as a box, so fade it out
        w, h = im.size
        fade = Image.new("L", (w, h))
        fade.putdata([int(255 * max(0.0, min(1.0, (0.5 - ((x / w - 0.5) ** 2 + (y / h - 0.5) ** 2) ** 0.5) / 0.2)))
                      for y in range(h) for x in range(w)])
        im = Image.composite(im, Image.new("RGB", (w, h)), fade).convert("RGBA")
    if kind == "wall":  # scale by the band's thickness at the left end: a door swung open sticks out past it
        band = sum(1 for y in range(im.height) if im.getpixel((2, y))[3] > 110)
    s = n / (band if kind == "wall" else max(im.size))  # keep the drawing's own shape: a sofa is wide, a pool table tall
    small = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.BOX)
    # lights are added in-game: their ground must snap to pure black, not the palette's near-black (that adds a box)
    rgb = snap(small, {"tile": FLOOR, "light": ["000000"] + PALETTE}.get(kind, PALETTE))
    if kind in ("prop", "decal", "char", "wall"):
        a = small.getchannel("A").point(lambda v: 255 if v > 110 else 0)
        rgb = rgb.convert("RGBA")
        rgb.putalpha(a)
    os.makedirs(os.path.join(HERE, "pix"), exist_ok=True)
    rgb.save(os.path.join(HERE, "pix", aid + ".png"))


def room():
    """A diner corner: checker floor, carpet strip, props, decals, lights, the hero and two thugs."""
    W, H = 480, 270
    pix = lambda i: Image.open(os.path.join(HERE, "pix", i + ".png")).convert("RGBA")
    have = lambda i: os.path.exists(os.path.join(HERE, "pix", i + ".png"))
    frame = Image.new("RGBA", (W, H), (11, 7, 16, 255))
    for tile, x0, x1 in (("tile.checker", 0, 320), ("tile.carpet", 320, 480)):
        if have(tile):
            t = pix(tile)
            for y in range(0, H, 64):
                for x in range(x0, x1, 64):
                    frame.alpha_composite(t.crop((0, 0, min(64, x1 - x), 64)), (x, y))
    place = [("decal.blood", 150, 150), ("decal.glass", 220, 90), ("decal.bullets", 90, 60), ("prop.arcade", 30, 20),
             ("prop.jukebox", 80, 20), ("prop.pooltable", 200, 30), ("prop.sofa", 360, 30), ("prop.palm", 405, 20),
             ("prop.bar", 360, 180), ("prop.tv", 400, 110), ("char.hero", 120, 190), ("char.suit", 60, 120),
             ("char.biker", 250, 205)]
    for i, x, y in place:
        if have(i):
            frame.alpha_composite(pix(i), (x, y))
    if have("wall.plain"):  # outer walls, a window on top, a divider with a door between diner and motel room
        def wall(x, y, length, vertical=False, special=None):
            seg = pix("wall.plain")
            n = max(1, round(length / seg.width))
            for k in range(n):
                s = pix(special) if special and k == n // 2 and have(special) else seg
                s = s.resize((round(length / n), s.height), Image.NEAREST)
                if vertical:
                    s = s.rotate(90, expand=True)
                frame.alpha_composite(s, (x, y + k * s.height) if vertical else (x + k * s.width, y))
        t = pix("wall.plain").height
        wall(0, 0, W, special="wall.window")
        wall(0, H - t, W)
        wall(0, 0, H, vertical=True)
        wall(W - t, 0, H, vertical=True)
        wall(318, 0, H, vertical=True, special="wall.door")
    out = frame.convert("RGB")
    for i, x, y in (("light.neonpink", 340, 0), ("light.tv", 380, 90), ("light.muzzle", 230, 120)):
        if have(i):  # additive
            from PIL import ImageChops
            layer = Image.new("RGB", (W, H))
            layer.paste(pix(i).convert("RGB"), (x, y))
            out = ImageChops.add(out, layer)
    out.resize((W * 4, H * 4), Image.NEAREST).save(os.path.join(HERE, "pix", "room.png"))


if __name__ == "__main__":
    if sys.argv[1:] == ["room"]:
        room()
    else:
        for a in json.load(open(os.path.join(HERE, "assets.json"))):
            if os.path.exists(os.path.join(HERE, "out", a["id"] + ".png")):
                bake(a["id"], a["kind"])
