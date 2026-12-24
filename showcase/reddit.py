"""Rebuild the Reddit gallery: one 1920x1080 card per game, all in one layout, plus an intro and a loop card.

    uv run --with pillow showcase/reddit.py [--src CHECKOUT] [--out DIR]

Each game card reads left to right: 1 concept (explored looks, the pick) -> 2 base assets (the anchors the style
pack fixes) -> 3 batch (the bulk set drawn to match) -> 4 in game. A stage with no material is left out.
--src is a checkout whose test/ and prax-tests/ still hold the (git-ignored) pictures; default: this repo.
--out gets 01-intro.jpg, 02-....jpg ... and contact.jpg (every card on one sheet); default: ~/Desktop/reddit-v2.
"""
import argparse, io, json, os, re, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "skill", "praxinoscope", "scripts"))
import prax  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

W, H, M = 1920, 1080, 64
PAPER, INK, SOFT, CELL = (251, 233, 205), (44, 33, 24), (120, 98, 70), (238, 219, 188)
TABLE = (30, 40, 34)
# shortcut: macOS fonts (the banner's Didot); elsewhere prax.font's fallback, upgrade if the cards are built off a Mac
DIDOT, AVENIR = "/System/Library/Fonts/Supplemental/Didot.ttc", "/System/Library/Fonts/Avenir Next.ttc"


def font(path, index, size):
    try:
        return ImageFont.truetype(path, size, index=index)
    except OSError:
        return prax.font(size)


TITLE, ITALIC = (lambda s: font(DIDOT, 0, s)), (lambda s: font(DIDOT, 1, s))
DEMI, REG = (lambda s: font(AVENIR, 2, s)), (lambda s: font(AVENIR, 7, s))


def load(p):
    return p if isinstance(p, Image.Image) else Image.open(p).convert("RGBA")


def contain(im, w, h, pixel=False):
    k = min(w / im.width, h / im.height)
    pixel = pixel and k >= 1  # pixel art grows by whole steps with square pixels; shrinking is smoothed like the rest
    if pixel:
        k = int(k)
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))),
                     Image.NEAREST if pixel else Image.LANCZOS)


def best_cols(n, w, h, aspect, gap):
    """The column count that makes the cells biggest for n pictures of this aspect (w/h) in a w x h box."""
    def cell(c):
        r = -(-n // c)
        cw, ch = (w - gap * (c - 1)) / c, (h - gap * (r - 1)) / r
        return min(cw, ch * aspect)
    return max(range(1, n + 1), key=cell)


def grid(c, items, x, y, w, h, gap=12, pixel=False, cell_bg=CELL, label_size=0, cols=None, left=False, crop=None):
    """items: pictures or (picture, label, picked). Uniform cells, centred in the box (left: against its left edge);
    crop: keep only the top part of each picture (0.6: a bust from a full figure). Returns the grid's right edge."""
    items = [i if isinstance(i, tuple) else (i, None, False) for i in items]
    ims = [load(p) for p, _, _ in items]
    ims = [i.crop(i.getchannel("A").getbbox() or (0, 0, *i.size)) for i in ims]  # transparent margins off
    if crop:
        ims = [i.crop((0, 0, i.width, round(i.height * crop))) for i in ims]
    aspect = sorted(i.width / i.height for i in ims)[len(ims) // 2]
    lab = label_size + 8 if label_size else 0
    cols = cols or best_cols(len(ims), w, h - lab, aspect, gap)
    rows = -(-len(ims) // cols)
    cw = min((w - gap * (cols - 1)) / cols, ((h - gap * (rows - 1)) / rows - lab) * aspect)
    ch = cw / aspect
    tw, th = cols * cw + gap * (cols - 1), rows * (ch + lab) + gap * (rows - 1)
    x0, y0 = x + (0 if left else (w - tw) / 2), y + (h - th) / 2
    d = ImageDraw.Draw(c)
    for k, ((_, label, picked), im) in enumerate(zip(items, ims)):
        cx, cy = round(x0 + k % cols * (cw + gap)), round(y0 + k // cols * (ch + lab + gap))
        box = (cx, cy, cx + round(cw), cy + round(ch))
        if cell_bg:
            d.rectangle(box, fill=cell_bg)
        t = contain(im, round(cw), round(ch), pixel)
        c.paste(t, (cx + (round(cw) - t.width) // 2, cy + (round(ch) - t.height) // 2), t)
        if picked:
            d.rectangle((box[0] - 5, box[1] - 5, box[2] + 5, box[3] + 5), outline=INK, width=4)
        if label:
            f = (DEMI if picked else REG)(label_size)
            d.text(((box[0] + box[2]) / 2, box[3] + 4), label, fill=INK if picked else SOFT, font=f, anchor="ma")
    return round(x0 + tw)


def frame(c, im, x, y, w, h, say=None, pixel=False):
    """A game frame: the picture contained in the box, with a thin ink border; say: "Name|line", a dialogue box
    drawn at the card's scale so it stays readable."""
    t = contain(load(im).convert("RGB"), w, h, pixel)
    px, py = x + (w - t.width) // 2, y + (h - t.height) // 2
    c.paste(t, (px, py))
    d = ImageDraw.Draw(c, "RGBA")
    if say:
        name, line = say.split("|", 1)
        bh = 96
        d.rectangle((px + 16, py + t.height - bh - 14, px + t.width - 16, py + t.height - 14), fill=(10, 10, 14, 205))
        d.text((px + 36, py + t.height - bh + 22), name, fill=(240, 200, 120), font=DEMI(24), anchor="ls")
        fs = 28
        while REG(fs).getlength(line) > t.width - 72:
            fs -= 1
        d.text((px + 36, py + t.height - bh + 62), line, fill=(240, 236, 228), font=REG(fs), anchor="ls")
    d.rectangle((px - 1, py - 1, px + t.width, py + t.height), outline=INK, width=2)


def hand(cards, names=(), size=(1280, 720), rows=1):
    """A hand of cards fanned on a table, as a card game shows them; rows > 1 stacks that many fanned rows."""
    if rows > 1:
        c, k, rh = Image.new("RGBA", size, TABLE + (255,)), -(-len(cards) // rows), size[1] // rows
        for r in range(rows):
            c.alpha_composite(hand(cards[r * k:(r + 1) * k], names[r * k:(r + 1) * k], (size[0], rh)), (0, r * rh))
        return c
    c = Image.new("RGBA", size, TABLE + (255,))
    n, cw = len(cards), size[0] // (len(cards) + 1)
    for k, p in enumerate(cards):
        art = load(p).convert("RGB")
        art = art.resize((cw, round(art.height * cw / art.width)), Image.LANCZOS)
        nh = 44 if names else 0
        card = Image.new("RGBA", (cw + 16, art.height + 16 + nh), (226, 196, 140, 255))
        card.paste(art, (8, 8))
        if names:
            fs = 24
            while DEMI(fs).getlength(names[k]) > cw - 8:
                fs -= 1
            ImageDraw.Draw(card).text((card.width / 2, art.height + 14), names[k], fill=INK, font=DEMI(fs), anchor="ma")
        card = card.rotate((k - (n - 1) / 2) * -4, expand=True, resample=Image.BICUBIC)
        x = round(size[0] / 2 + (k - (n - 1) / 2) * cw * 1.04 - card.width / 2)
        y = round(size[1] / 2 - card.height / 2 + abs(k - (n - 1) / 2) ** 2 * 10)
        c.alpha_composite(card, (x, y))
    return c


def scene(proj, **kw):
    with tempfile.TemporaryDirectory() as tmp:
        prax.scene(proj, os.path.join(tmp, "s.png"), **{"size": "1920x1080", **kw})
        return Image.open(os.path.join(tmp, "s.png")).convert("RGB")


def stage_head(d, x, y, num, text):
    d.text((x, y), f"{num}", fill=SOFT, font=TITLE(40), anchor="ls")
    d.text((x + 34, y), text.upper(), fill=INK, font=DEMI(24), anchor="ls")


def arrow(d, x, y):
    d.line((x - 16, y, x + 12, y), fill=SOFT, width=3)
    d.polygon([(x + 18, y), (x + 8, y - 7), (x + 8, y + 7)], fill=SOFT)


def header(c, title, genre, premise, family, kicker="ONE FAMILY"):
    d = ImageDraw.Draw(c)
    d.text((M, 118), title, fill=INK, font=TITLE(92), anchor="ls")
    tw = d.textlength(title, font=TITLE(92))
    d.text((M + tw + 28, 118), genre, fill=SOFT, font=ITALIC(44), anchor="ls")
    d.text((M, 170), premise, fill=INK, font=REG(30), anchor="ls")
    d.text((W - M, 118), kicker, fill=SOFT, font=DEMI(20), anchor="rs")
    d.text((W - M, 170), family, fill=INK, font=ITALIC(36), anchor="rs")
    d.line((M, 204, W - M, 204), fill=SOFT, width=2)


def footer(c, n, total):
    d = ImageDraw.Draw(c)
    d.text((M, H - 30), "Praxinoscope · Claude Code drives Codex’s image tool", fill=SOFT, font=ITALIC(26), anchor="ls")
    d.text((W - M, H - 30), f"{n} / {total}", fill=SOFT, font=ITALIC(26), anchor="rs")


def game_card(g):
    """g: title, genre, premise, family, concept (items, may be empty), base (items), batch (items), game (1-2 frames,
    each a picture or (picture, "Name|line")); pixel, crop (for the batch); *_note: the small line under a stage head."""
    c = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(c)
    header(c, g["title"], g["genre"], g["premise"], g["family"])
    top, bot, gap, hh = 262, H - 74, 56, 52  # stage heads sit at top; pictures from top + hh to bot
    x, num, lw = M, 1, g.get("left_w", 430)
    if g.get("concept"):  # concept over base in one column
        half = (bot - top - gap) // 2 - 10
        stage_head(d, x, top, num, "Concept")
        note(d, x, top, g.get("concept_note"))
        grid(c, g["concept"], x, top + hh, lw, half - hh, label_size=20, gap=14)
        stage_head(d, x, top + half + gap, num + 1, "Base assets")
        note(d, x, top + half + gap, g.get("base_note"))
        grid(c, g["base"], x, top + half + gap + hh, lw, half - hh, pixel=g.get("pixel"))
        num += 2
    else:
        stage_head(d, x, top, num, "Base assets")
        note(d, x, top, g.get("base_note"))
        grid(c, g["base"], x, top + hh, lw, bot - top - hh, pixel=g.get("pixel"))
        num += 1
    x += lw + gap
    arrow(d, x - gap // 2, top - 10)
    stage_head(d, x, top, num, "Batch")
    note(d, x, top, g.get("batch_note"))
    right = grid(c, g["batch"], x, top + hh, W - M - x - gap - g.get("game_w", 620), bot - top - hh,
                 pixel=g.get("pixel"), gap=10, left=True, crop=g.get("crop"))
    x = max(right, x + 420) + gap
    arrow(d, x - gap // 2, top - 10)
    stage_head(d, x, top, num + 1, "In game")
    note(d, x, top, g.get("game_note"))
    fr = g["game"]
    fh = (bot - top - hh - 24 * (len(fr) - 1)) // len(fr)
    for k, f in enumerate(fr):
        im, say = f if isinstance(f, tuple) else (f, None)
        frame(c, im, x, top + hh + k * (fh + 24), W - M - x, fh, say, g.get("pixel"))
    return c


def note(d, x, y, text):
    if text:
        d.text((x, y + 30), text, fill=SOFT, font=ITALIC(24), anchor="ls")


def intro_card(banner):
    c = Image.new("RGB", (W, H), PAPER)
    art = Image.open(banner).convert("RGB")
    art = art.crop((820, 0, art.width, art.height))  # the praxinoscope drawing, without the banner's own title
    art = art.resize((round(art.width * 900 / art.height), 900), Image.LANCZOS)
    c.paste(art, (W - art.width - 30, 70))
    d = ImageDraw.Draw(c)
    d.text((M + 40, 430), "Praxinoscope", fill=INK, font=TITLE(128), anchor="ls")
    d.line((M + 44, 478, M + 600, 478), fill=SOFT, width=3)
    d.text((M + 44, 548), "From Concept to Asset", fill=SOFT, font=ITALIC(60), anchor="ls")
    lines = ["Claude Code drives Codex’s unused image quota",
             "to draw a game’s art in bulk, in one consistent style."]
    for k, t in enumerate(lines):
        d.text((M + 44, 680 + k * 50), t, fill=INK, font=REG(36), anchor="ls")
    steps = "explore · style pack · pilot · overnight batch · review · bake"  # no arrow glyph in Didot
    d.text((M + 44, 850), steps, fill=SOFT, font=ITALIC(34), anchor="ls")
    return c


def loop_card(serve, rows):
    """The review loop: the review page (cropped to the picture, keep / reject and a few thumbnails, so it reads on a
    phone), then rows of rejected or stale pictures next to their redraws."""
    c = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(c)
    header(c, "The loop", "after each batch", "Every \u201cno\u201d becomes a written rule; only what it touches is drawn again.",
           "review, rule, redraw", kicker="THE PERSON DECIDES")
    top, bot, gap, hh = 262, H - 74, 56, 52
    x, w = M, 900
    stage_head(d, x, top, "a", "Review page")
    note(d, x, top, "keep, or reject with a reason, in the browser")
    page = Image.open(serve).convert("RGB")
    frame(c, page.crop((495, 130, 1440, 810)), x, top + hh, w, bot - top - hh)
    arrow(d, x + w + gap // 2, top - 10)
    x += w + gap
    w2 = W - M - x
    stage_head(d, x, top, "b", "Rejected or stale, then redrawn")
    note(d, x, top, "the reason in its file name, a rule in the style pack")
    rh = (bot - top - hh - 24 * (len(rows) - 1)) // len(rows)
    for k, row in enumerate(rows):
        grid(c, row, x, top + hh + k * (rh + 24), w2, rh, label_size=22, gap=12, cols=len(row))
    return c


# platform pieces and props for the two Tock frames: (id, x centre, foot y, width), in 1920x1080 frame pixels
TOCK_A = [("platform.ledge", 420, 700, 420), ("platform.gear", 960, 560, 400), ("platform.bridge", 1480, 760, 460),
          ("prop.pendulum", 1250, 520, 150), ("prop.lantern", 200, 560, 120), ("prop.crate", 1700, 824, 150),
          ("hero", 380, 668, 150)]
TOCK_B = [("platform.girder", 480, 640, 460), ("platform.scale", 1050, 520, 300), ("platform.crumble", 1520, 720, 300),
          ("prop.spring", 820, 824, 120), ("prop.ladder", 220, 824, 160), ("prop.door", 1720, 824, 220),
          ("hero", 1050, 470, 150)]


def put(proj, item, x, foot, h=None, w=None):
    """A scene --put for a baked picture, sized by height or by width."""
    if w:
        im = Image.open(os.path.join(proj, "baked", item + ".png"))
        h = round(w * im.height / im.width)
    return f"baked/{item}.png:{round(x)}:{round(foot)}:{round(h)}"


def horde(proj):
    """Night Orchard in play: the stand-in hero in the middle, a ring of the batch's monsters closing in."""
    import math, random
    rnd = random.Random(7)
    common = sorted(a for a in prax.load(proj)[2] if a.startswith("enemy."))
    spots = []
    for k in range(64):
        t, r = k / 64 * 2 * math.pi + rnd.uniform(-0.06, 0.06), rnd.uniform(230, 520)
        spots.append((960 + 1.7 * r * math.cos(t), 590 + 0.95 * r * math.sin(t), common[k % len(common)], rnd.randint(100, 130)))
    spots += [(330, 420, "elite.brute", 240), (1600, 1000, "elite.mantis", 240), (1620, 330, "elite.crowmother", 250)]
    spots.append((960, 650, "hero", 190))
    spots.sort(key=lambda s: s[1])
    return scene(proj, fill="ground", puts=[put(proj, i, x, y, h) for x, y, i, h in spots])


def level(proj, far, mid, near, tile, pieces):
    """A Tock level: far layer, mid layer twice across, two rows of floor tiles, platform pieces and props, near layer."""
    puts = [put(proj, mid, 480, 1000, w=960), put(proj, mid, 1440, 1000, w=960)]
    puts += [put(proj, tile, 64 + 128 * k, 1080 - 128 * r, 128) for r in (0, 1) for k in range(15)]
    puts += [put(proj, i, x, y, w=w) for i, x, y, w in pieces]
    puts.append(put(proj, near, 960, 1080, w=1920))
    return scene(proj, fill=f"baked/{far}.png", puts=puts)


def out(proj, *ids):
    return [os.path.join(proj, "out", i + ".png") for i in ids]


def night_orchard(src):
    orch = os.path.join(src, "prax-tests", "prax-reddit", "orchard", "prax")
    monsters = sorted(a for a in prax.load(orch)[2] if a.startswith(("enemy.", "elite.", "boss.")))
    looks = ("pixel", "inkwash", "toon", "glow", "felt", "linocut")
    return dict(slug="night-orchard", title="Night Orchard", genre="survivors-like", family="the monsters",
                premise="A scarecrow with a lantern holds the last orchard through one cursed night.",
                concept=[(os.path.join(orch, "..", "explore", "out", f"{k}.ghoul.png"), k, k == "toon") for k in looks],
                concept_note="six looks, one picked",
                base=out(orch, "enemy.ghoul", "enemy.crow", "elite.brute"), base_note="the pilot, drawn with the pack",
                batch=out(orch, *[m for m in monsters if m not in ("enemy.ghoul", "enemy.crow", "elite.brute")]),
                batch_note=f"{len(monsters)} monsters in all, every one different, one hand",
                game=[arena := horde(orch), arena.crop((560, 380, 1360, 830))], game_note="the batch in a test arena, then 2×")


def tock(src):
    tock = os.path.join(src, "prax-tests", "prax-reddit", "tock", "prax")
    env = [a for a in prax.load(tock)[2] if a != "hero"]
    return dict(slug="tock", title="Tock", genre="platformer", family="the environment",
                premise="A wind-up tin mouse climbs an abandoned clocktower to restart its heart.",
                concept=[(os.path.join(tock, "..", "explore", "out", f"{k}.level.png"), k, k == "papercut")
                         for k in ("gouache", "pixel", "vector", "rubberhose", "papercut", "blueprint")],
                concept_note="six looks, one picked",
                base=out(tock, "tile.stone", "platform.ledge", "prop.pendulum", "far.clock"), base_note="the pilot, drawn with the pack",
                batch=out(tock, *[e for e in env if e not in ("tile.stone", "platform.ledge", "prop.pendulum", "far.clock")]),
                batch_note=f"{len(env)} tiles, platforms, props, parallax layers in all",
                game=[level(tock, "far.clock", "mid.gears", "near.frame", "tile.stone", TOCK_A),
                      level(tock, "far.belfry", "mid.rooftops", "near.vines", "tile.brick", TOCK_B)],
                game_note="baked pieces, stacked as parallax")


def shanhai(src):
    shan = os.path.join(src, "test", "shanhai")
    beasts = sorted(f[:-4] for f in os.listdir(os.path.join(shan, "out")) if f.endswith(".png") and
                           f[:-4] not in ("jiuweihu", "zhulong"))
    return dict(slug="shanhai", title="Shanhai", genre="card battler", family="the beasts",
                premise="Monsters from the Classic of Mountains and Seas, as Ming woodblock prints.",
                base=out(shan, "jiuweihu", "zhulong"), base_note="two pilots fix the look",
                batch=out(shan, *beasts), batch_note=f"{len(beasts)} cards, every beast different, one carver",
                game=[hand(out(shan, "jiuweihu", "xiangliu", "s-houyi", "kaiming", "s-guixu", "zhulong", "bifang", "kun", "taowu"),
                          size=(1000, 1150), rows=3)])


def exact_change(src):
    cards = os.path.join(src, "test", "cards")
    names = {a["id"]: a.get("name", a["id"]) for a in json.load(open(os.path.join(cards, "assets.json")))}
    ab = [a for a in names if a.startswith(("ab.", "ev."))]
    chars = [a for a in names if a.startswith("char.")]
    return dict(slug="exact-change", title="Exact Change", genre="card game", family="the card art",
                premise="A vigilante pays strangers’ bus fares, lectures them, and goes viral.",
                concept=[(os.path.join(cards, "out", f"x.avenger.{k}.png"), k.replace("onehue", "one hue"), k == "onehue")
                         for k in ("shards", "knife", "smear", "onehue")],
                concept_note="from the person’s references",
                base=out(cards, "char.avenger", "char.chief"), base_note="one hue per character",
                batch=out(cards, *chars[2:], *ab), batch_note=f"{len(chars) - 2 + len(ab)} cards: people, abilities, events",
                game=[hand([os.path.join(cards, "baked", i + ".png") for i in
                            ("char.avenger", "ab.retribution.walk", "char.anchor", "ab.spectacle.ratings", "char.viewer")],
                           [names[i] for i in ("char.avenger", "ab.retribution.walk", "char.anchor", "ab.spectacle.ratings", "char.viewer")])])


def neon(src):
    neon = os.path.join(src, "test", "neon")
    neon_batch = [f"prop.{p}" for p in ("jukebox", "pooltable", "sofa", "phonebooth", "fridge", "tv", "boombox", "car", "palm",
                                               "bar", "desk", "bed", "neonsign", "crate", "plantbush", "toilet")] + \
                        [f"tile.{t}" for t in ("carpet", "wood", "grass", "pool", "bathroom", "asphalt")]
    return dict(slug="neon", title="Neon 1987", genre="top-down action", family="props and floors", pixel=True,
                premise="A pixel crime spree in a made-up seaside city, 1987.",
                base=out(neon, "prop.arcade", "tile.checker"), base_note="two pilots fix the look",
                batch=out(neon, *neon_batch), batch_note=f"{len(neon_batch)} props and floor tiles",
                game=[Image.open(os.path.join(neon, "pix", "room.png"))], game_note="squeezed to 480\u00d7270, one palette")


GAMES = {"night-orchard": night_orchard, "tock": tock, "shanhai": shanhai, "exact-change": exact_change, "neon": neon}  # read only when built


def main():
    assert best_cols(6, 300, 200, 1, 0) == 3 and best_cols(4, 100, 400, 1, 0) == 1  # self-check of the grid fit
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(HERE, ".."))
    ap.add_argument("--out", default=os.path.expanduser("~/Desktop/reddit-v2"))
    ap.add_argument("--only", help="build only the cards whose slug is listed, comma-separated")
    a = ap.parse_args()
    src = os.path.abspath(a.src)
    test = os.path.join(src, "test")
    cards = [("intro", lambda: intro_card(os.path.join(HERE, "img", "banner.webp")))]
    cards += [(slug, lambda game=game: game_card(game(src))) for slug, game in GAMES.items()]
    cards.append(("loop", lambda: loop_card(
        os.path.join(HERE, "img", "serve.webp"),
        [[(os.path.join(test, "neon", "_rejected", f"tile.carpet.{r}.png"), r, False) for r in ("seam", "loud")] +
         [(os.path.join(test, "neon", "out", "tile.carpet.png"), "now", True)],
         [(os.path.join(test, "cards", "_rejected", f"char.chief.{r}.png"), label, False)
          for r, label in (("too-realistic", "too realistic"), ("onehue", "one hue"))] +
         [(os.path.join(test, "cards", "out", "char.chief.png"), "now", True)],
         [(os.path.join(test, "cards", "_rejected", "char.viewer.stale.png"), "stale", False),
          (os.path.join(test, "cards", "out", "char.viewer.png"), "redrawn", True)]])))
    built, files = [], []
    for n, (slug, make) in enumerate(cards, 1):
        if a.only and slug not in a.only.split(","):
            continue
        c = make()
        footer(c, n, len(cards))
        jpg = io.BytesIO()
        c.save(jpg, "JPEG", quality=90, optimize=True)
        files.append((f"{n:02d}-{slug}.jpg", jpg.getvalue()))
        assert len(files[-1][1]) < 2e6, f"{files[-1][0]} is {len(files[-1][1]) / 1e6:.1f} MB, over Reddit's 2 MB"
        built.append(c)
    os.makedirs(a.out, exist_ok=True)
    for name, data in files:
        with prax.placing(os.path.join(a.out, name)) as part, open(part, "wb") as f:
            f.write(data)
        print(f"{name}\t{len(data) / 1e3:.0f} KB")
    names = {name for name, _ in files}
    for f in os.listdir(a.out):  # only now that every card is there: these cards under an earlier number
        if f not in names and f[3:] in {name[3:] for name in names} and re.fullmatch(r"\d\d-[\w-]+\.jpg", f):
            os.remove(os.path.join(a.out, f))
    if not a.only:  # every card on one sheet, for approving the set at a glance
        sheet = Image.new("RGB", (W * 2 + 40, (H + 40) * -(-len(built) // 2)), (40, 40, 40))
        for k, c in enumerate(built):
            sheet.paste(c, (k % 2 * (W + 40), k // 2 * (H + 40)))
        sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS).save(os.path.join(a.out, "contact.jpg"), quality=85)


if __name__ == "__main__":
    main()
