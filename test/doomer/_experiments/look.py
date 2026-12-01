#!/usr/bin/env python3
"""Look at the art the way the game will show it (prototype of prax.py sheet).

    uv run --with pillow look.py sheet OUT.png IMG [IMG ...]        # anchors and new pictures side by side, same height
    uv run --with pillow look.py scene OUT.png BG SPRITE [SPRITE ...] [--say "NAME|LINE"]
                                                                     # a 1280x720 galgame frame: bg, sprites, text box
    uv run --with pillow look.py alpha IMG [IMG ...]                 # does it really have a transparent background?
"""
import sys

from PIL import Image, ImageDraw, ImageFont

W, H, SPRITE_H = 1280, 720, 600
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"


def font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def sheet(out, paths, h=360, pad=16):
    ims = [Image.open(p).convert("RGBA") for p in paths]
    ims = [im.resize((round(im.width * h / im.height), h)) for im in ims]
    canvas = Image.new("RGB", (sum(im.width for im in ims) + pad * (len(ims) + 1), h + pad * 2 + 24), (40, 40, 44))
    d, x = ImageDraw.Draw(canvas), pad
    for im, p in zip(ims, paths):
        canvas.paste(Image.new("RGB", im.size, (128, 128, 128)), (x, pad))  # grey shows where alpha is
        canvas.paste(im, (x, pad), im)
        d.text((x, h + pad + 4), p.split("/")[-2] + "/" + p.split("/")[-1], fill=(220, 220, 220), font=font(14))
        x += im.width + pad
    canvas.save(out)


def scene(out, bg, sprites, say=None):
    frame = Image.open(bg).convert("RGB")
    s = max(W / frame.width, H / frame.height)  # cover, centred
    frame = frame.resize((round(frame.width * s), round(frame.height * s)))
    frame = frame.crop(((frame.width - W) // 2, (frame.height - H) // 2, (frame.width - W) // 2 + W, (frame.height - H) // 2 + H))
    for i, p in enumerate(sprites):
        im = Image.open(p).convert("RGBA")
        im = im.resize((round(im.width * SPRITE_H / im.height), SPRITE_H))
        cx = W * (i + 1) // (len(sprites) + 1)
        frame.paste(im, (cx - im.width // 2, H - SPRITE_H), im)
    if say:
        name, line = say.split("|", 1)
        box = Image.new("RGBA", (W - 80, 170), (10, 10, 14, 200))
        frame.paste(box, (40, H - 190), box)
        d = ImageDraw.Draw(frame)
        d.text((70, H - 175), name, fill=(240, 200, 120), font=font(28))
        d.text((70, H - 130), line, fill=(235, 235, 235), font=font(26))
    frame.save(out)


def alpha(paths):
    for p in paths:
        im = Image.open(p)
        a = im.getchannel("A") if im.mode in ("RGBA", "LA") else None
        clear = sum(1 for v in a.getdata() if v < 16) / (im.width * im.height) if a else 0
        print(f"{p}\t{im.size[0]}x{im.size[1]}\t{im.mode}\ttransparent {clear:.0%}")


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "sheet":
        sheet(args[0], args[1:])
    elif cmd == "scene":
        say = args[args.index("--say") + 1] if "--say" in args else None
        rest = [a for a in args if a not in ("--say", say)]
        scene(rest[0], rest[1], rest[2:], say)
    elif cmd == "alpha":
        alpha(args)
