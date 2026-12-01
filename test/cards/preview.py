#!/usr/bin/env python3
"""A hand of cards on the table at 1280x720, to see the card art at the size the game shows it (240 wide).

    uv run --with pillow preview.py OUT.png ID [ID ...]
"""
import json, os, sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, CW = 1280, 720, 200
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"
names = {a["id"]: a.get("name", a["id"]) for a in json.load(open(os.path.join(HERE, "assets.json")))}


def card(aid):
    art = Image.open(os.path.join(HERE, "baked", aid + ".png")).convert("RGB")
    ch = round((CW - 20) * art.height / art.width) + 50  # card height follows the art's frame
    c = Image.new("RGB", (CW, ch), (38, 30, 26))
    d = ImageDraw.Draw(c)
    d.rectangle((3, 3, CW - 4, ch - 4), outline=(176, 140, 72), width=3)
    aw = CW - 20
    art = art.resize((aw, round(art.height * aw / art.width)), Image.LANCZOS)
    c.paste(art, (10, 10))
    f = ImageFont.truetype(FONT, 18)
    name = names[aid]
    tw = d.textlength(name, font=f)
    d.text(((CW - tw) / 2, 10 + art.height + 8), name, fill=(236, 214, 170), font=f)
    return c


def main(out, ids):
    table = Image.new("RGB", (W, H), (24, 44, 36))
    n = len(ids)
    gap = (W - 80 - n * CW) / max(1, n - 1)
    for i, aid in enumerate(ids):
        c = card(aid).rotate((i - (n - 1) / 2) * -3, expand=True, fillcolor=(24, 44, 36))
        table.paste(c, (40 + round(i * (CW + gap)), H - c.height - 40 + abs(round((i - (n - 1) / 2) * 12))))
    table.save(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
