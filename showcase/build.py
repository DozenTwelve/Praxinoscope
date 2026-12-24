"""Rebuild showcase/img/ from the experiment folders.

    uv run --with pillow showcase/build.py [--src CHECKOUT] [--games DIR] [--fox Fox.glb] [--covers DIR]

--src is a checkout whose test/, review/ and prax-tests/ still hold the (git-ignored) pictures; default: this repo.
--games is the folder holding the two games made with the skill; default: --src's parent.
--covers holds darkpattern.webp and roads-end.webp, the two games' covers; default: --games's Self/site/img.
The two games' own pictures are read from --games's DarkPattern/main and ResidentEvil (art folders only).
The 3D section needs Blender (prax.py turn); it downloads the Khronos Fox sample unless --fox gives it.
The serve screenshot (img/serve.webp), the banner (img/banner.webp) and the social preview (img/social-preview.png)
are made by hand and are kept as they are, not rebuilt here.
"""
import argparse, glob, json, os, re, shutil, statistics, subprocess, sys, tempfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "skill", "praxinoscope", "scripts")
sys.path.insert(0, SCRIPTS)
import prax  # noqa: E402
from PIL import Image  # noqa: E402

IMG = os.path.join(HERE, "img")
MAX = 1600  # longest side of any picture in the repo
FOX_URL = "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/Fox/glTF-Binary/Fox.glb"
COMPASS = ["s", "sw", "w", "nw", "n", "ne", "e", "se"]  # turn's view order, so a loop over it turns the model


def fit(im, pixel=False):
    """Longest side down to MAX. Pixel art shrinks by a whole factor with no smoothing, so pixels stay square."""
    if max(im.size) <= MAX:
        return im
    if pixel:
        k = -(-max(im.size) // MAX)
        return im.resize((im.width // k, im.height // k), Image.NEAREST)
    k = MAX / max(im.size)
    return im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)


def save(im, name, pixel=False):
    im = fit(im, pixel)
    im.save(os.path.join(IMG, name), lossless=pixel, quality=80, method=6)
    print(f"{name}\t{im.width}x{im.height}")


def save_anim(frames, name, ms, pixel=False):
    frames = [fit(f.convert("RGBA"), pixel) for f in frames]
    frames[0].save(os.path.join(IMG, name), save_all=True, append_images=frames[1:], duration=ms, loop=0,
                   lossless=pixel, quality=80, method=6)
    print(f"{name}\t{frames[0].width}x{frames[0].height}, {len(frames)} frames")


def copy(src, name, pixel=False):
    save(Image.open(src).convert("RGB"), name, pixel)


def sheet(proj, name, items, h=300, pixel=False):
    """prax.py sheet (the skill's own contact sheet) into the showcase."""
    with tempfile.TemporaryDirectory() as tmp:
        prax.sheet(proj, os.path.join(tmp, "s.png"), items, h=h)
        copy(os.path.join(tmp, "s.png"), name, pixel)


def upscale(src, k):
    im = Image.open(src).convert("RGBA")
    return im.resize((im.width * k, im.height * k), Image.NEAREST)


def numbers(src):
    """Seconds and input tokens per Codex drawing, from every project's log.tsv: not what an API drew, nor what take filed."""
    secs, toks = [], []
    logs = glob.glob(os.path.join(src, "test", "*", "log.tsv")) + glob.glob(os.path.join(src, "prax-tests", "prax-*", "art", "*", "log.tsv"))
    for path in logs:
        for line in open(path, encoding="utf-8"):
            f = line.rstrip("\n").split("\t")
            by_codex = f[6:7] in ([], ["codex"]) and not (len(f) > 5 and f[5].startswith("taken from "))  # old logs name no backend
            if by_codex and len(f) > 4 and f[2] == "ok" and f[3].endswith("s") and f[3][:-1].isdigit():
                secs.append(int(f[3][:-1]))
                try:
                    toks.append(json.loads(f[4])["input_tokens"])
                except (ValueError, KeyError):
                    pass
    if not secs or not toks:
        return print(f"numbers\t{len(secs)} drawings in {len(logs)} logs, {len(toks)} with tokens: no medians")
    print(f"numbers\t{len(secs)} drawings in {len(logs)} logs; median {statistics.median(secs)} s, "
          f"median {statistics.median(toks):,.0f} input tokens ({len(toks)} with tokens)")


def turntable(proj, model, name, kind, *extra):
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "prax.py"), "turn", proj, model, name, "--kind", kind, *extra],
                   check=True, stdout=subprocess.DEVNULL)


def three_d(src, fox):
    with tempfile.TemporaryDirectory() as proj:
        os.makedirs(os.path.join(proj, "models"))
        shutil.copy(os.path.join(src, "test", "lift", "style.md"), proj)
        with open(os.path.join(proj, "style.md"), "a") as f:
            f.write("\n\n## kind: fox\n\nA Blender render of the Khronos Fox sample.\n")
        json.dump([], open(os.path.join(proj, "assets.json"), "w"))
        pairs = [("robot", os.path.join(src, "test", "lift", "out", "robot.png"), "models/robot.glb"),
                 ("attendant", os.path.join(src, "test", "subway", "out", "gouache.hero.png"), "models/subway-hero.glb")]
        for name, _, model in pairs:
            shutil.copy(os.path.join(src, "test", "lift", model), os.path.join(proj, "models", name + ".glb"))
            turntable(proj, f"models/{name}.glb", name, "lift", "--exposure", "1")
        # one row per model: the Codex drawing on the left, the fal model turning on the right
        frames = [Image.new("RGBA", (1040, 512 * len(pairs) + 16 * (len(pairs) - 1)), (36, 36, 40, 255)) for _ in COMPASS]
        for row, (name, drawing, _) in enumerate(pairs):
            left = Image.open(drawing).convert("RGBA")
            left.thumbnail((512, 512))
            y = row * 528
            for c, d in zip(frames, COMPASS):
                c.paste((128, 128, 128, 255), (0, y, 1040, y + 512))
                c.alpha_composite(left, ((512 - left.width) // 2, y + (512 - left.height) // 2))
                c.alpha_composite(Image.open(os.path.join(proj, "out", f"{name}.{d}.png")).convert("RGBA"), (528, y))
        save_anim(frames, "lift.webp", 300)

        if not fox:
            fox = os.path.join(proj, "models", "Fox.glb")
            req = urllib.request.Request(FOX_URL, headers={"User-Agent": "praxinoscope-showcase"})
            open(fox, "wb").write(urllib.request.urlopen(req, timeout=60).read())
        turntable(proj, fox, "fox", "fox", "--action", "Walk", "--size", "256")
        frames = []
        for k in range(8):
            c = Image.new("RGBA", (1024, 512), (128, 128, 128, 255))
            for v, d in enumerate(COMPASS):
                c.alpha_composite(Image.open(os.path.join(proj, "out", f"fox.walk.{d}.{k:02d}.png")).convert("RGBA"),
                                  (v % 4 * 256, v // 4 * 256))
            frames.append(c)
        save_anim(frames, "fox-walk.webp", 89)


def hero(cs3):
    """The whole story of one cold start in one picture: explore, narrow, the game."""
    from PIL import ImageDraw
    H, gap, top = 420, 24, 44
    matrix = Image.open(os.path.join(cs3, "..", "explore", "matrix.png")).convert("RGB")
    matrix = matrix.resize((round(matrix.width * H / matrix.height), H), Image.LANCZOS)
    pack = Image.new("RGB", (400, H), (24, 24, 28))
    for i, n in enumerate(("hero", "fish", "bell")):
        im = Image.open(os.path.join(cs3, "out", n + ".png")).convert("RGBA").resize((128, 128), Image.LANCZOS)
        pack.paste((58, 58, 64), (i * 136, 0, i * 136 + 128, 128))
        pack.paste(im, (i * 136, 0), im)
    lib = Image.open(os.path.join(cs3, "out", "library.png")).convert("RGB")
    pack.paste(lib.resize((400, round(lib.height * 400 / lib.width)), Image.LANCZOS), (0, 136))
    scene = Image.open(os.path.join(cs3, "scene.png")).convert("RGB")
    scene = scene.resize((round(scene.width * H / scene.height), H), Image.LANCZOS)
    panels = [(matrix, "1  explore 7 looks"), (pack, "2  narrow to one style"),
              (scene, "3  bake into the game")]
    c = Image.new("RGB", (sum(p.width for p, _ in panels) + gap * (len(panels) + 1), H + top + gap), (24, 24, 28))
    d, x = ImageDraw.Draw(c), gap
    for p, label in panels:
        c.paste(p, (x, top))
        d.text((x, 12), label, fill=(230, 230, 230), font=prax.font(20))
        x += p.width + gap
    save(c, "hero.webp")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(HERE, ".."))
    ap.add_argument("--games")
    ap.add_argument("--fox")
    ap.add_argument("--covers")
    a = ap.parse_args()
    src = os.path.abspath(a.src)
    games = os.path.abspath(a.games or os.path.join(src, ".."))
    test, review = os.path.join(src, "test"), os.path.join(src, "review")
    cs1, cs2, cs3, formb = (os.path.join(src, "prax-tests", p, "art", "prax") for p in
                            ("prax-coldstart", "prax-coldstart2", "prax-coldstart3", "prax-formb"))
    if not (shutil.which("blender") or os.environ.get("BLENDER")):
        sys.exit("build: the 3D pictures need Blender (blender on PATH or BLENDER=)")
    # build into a temporary folder; showcase/img is replaced only when every picture is there and checked
    global IMG
    out, IMG = IMG, tempfile.mkdtemp(prefix="showcase-img-")
    for f in ("serve.webp", "banner.webp", "social-preview.png"):  # made by hand, not rebuilt
        shutil.copy(os.path.join(out, f), IMG)

    hero(cs3)

    # 0 the two shipped games the skill came from: their public cover images, copied as they are
    for f in ("darkpattern.webp", "roads-end.webp"):
        shutil.copy(os.path.join(a.covers or os.path.join(games, "Self", "site", "img"), f), os.path.join(IMG, "game-" + f))
    # Dark Pattern's act 1 sheet (every monster model-drawn, per its doc/素材来源.md); Road's End's Codex-drawn
    # ground textures and props (its DESIGN.md: props, trees, cars, ground are Codex; characters are not used here)
    copy(os.path.join(games, "DarkPattern", "main", "doc", "第一幕试产总览.png"), "game-darkpattern-act1.webp")
    sheet(os.path.join(games, "ResidentEvil", "public", "art"), "game-roads-end-art.webp",
          ["road.png", "forest_edge.png", "iso/tree_pine.png", "iso/tree_dead.png", "/",
           "iso/car_iso.png", "iso/police_iso.png", "iso/tree_pine3.png"], h=300)

    # 1 explore
    copy(os.path.join(review, "subway-matrix.png"), "explore-subway.webp")
    copy(os.path.join(cs3, "compare.png"), "narrow-octopus.webp")

    # 2 what stays, what changes
    copy(os.path.join(review, "doomer-cast.png"), "doomer-cast.webp")
    sheet(os.path.join(test, "doomer"), "doomer-daynight.webp",
          ["bg.gate", "bg.gate.night", "/", "bg.river", "bg.river.night", "/", "bg.train", "bg.train.night"], h=280)

    # 3 every "no" becomes a rule: _rejected/<id>.<reason>.png next to what replaced it
    sheet(os.path.join(test, "neon"), "rejected-neon-tiles.webp",
          ["_rejected/tile.carpet.seam.png", "_rejected/tile.carpet.loud.png", "tile.carpet", "/",
           "_rejected/tile.grass.seam.png", "_rejected/tile.grass.loud.png", "tile.grass", "/",
           "_rejected/tile.bathroom.seam.png", "_rejected/tile.bathroom.loud.png", "tile.bathroom"], h=240)
    sheet(os.path.join(test, "cards"), "rejected-cards.webp",
          ["_rejected/char.chief.too-realistic.png", "_rejected/char.chief.onehue.png", "_rejected/char.chief.stale.png", "char.chief", "/",
           "_rejected/char.avenger.too-realistic.png", "_rejected/char.avenger.onehue.png", "_rejected/char.avenger.stale.png", "char.avenger"], h=360)
    sheet(os.path.join(test, "doomer"), "stale-concert.webp", ["_rejected/cg.concert.stale.png", "cg.concert"], h=400)

    # 4 a style from public-domain references
    sheet(cs1, "haeckel.webp", ["refs/copepoda.png", "refs/siphonophorae.png", "refs/siphoneae.png", "refs/ascidiae.png", "/",
                                "out/enemy.beetle.png", "out/enemy.hornet.png", "out/enemy.moth.png", "out/tower.bell.png",
                                "out/tower.smoker.png"], h=300)

    # 5 filling a set
    copy(os.path.join(review, "shanhai-all.png"), "shanhai-all.webp")
    copy(os.path.join(review, "cards-hand.png"), "cards-hand.webp")

    # 6 game-ready
    neon = os.path.join(test, "neon")
    sheet(neon, "neon-bake.webp", ["char.hero", "baked/char.hero.png", "prop.jukebox", "baked/prop.jukebox.png", "/",
                                   "tile.checker", "baked/tile.checker.png", "light.neonpink", "baked/light.neonpink.png"], h=256)
    room = Image.open(os.path.join(neon, "pix", "room.png")).convert("RGB")  # 480x270 shown at 4x
    save(room.resize((room.width // 4, room.height // 4), Image.NEAREST).resize((room.width // 4 * 3, room.height // 4 * 3), Image.NEAREST),
         "neon-room.webp", pixel=True)
    # the walk, its onion skin and the exported atlas in one picture; the walk moves
    gif = Image.open(os.path.join(cs2, "baked", "hero.walk.gif"))
    onion = Image.open(os.path.join(cs2, "baked", "hero.walk.onion.png")).convert("RGBA")
    atlas = upscale(os.path.join(cs2, "export", "atlas.png"), 4)
    frames = []
    for i in range(gif.n_frames):
        gif.seek(i)
        c = Image.new("RGBA", (gif.width + onion.width + 36, max(gif.height, onion.height) + atlas.height + 36), (36, 36, 40, 255))
        c.alpha_composite(gif.convert("RGBA"), (12, 12))
        c.alpha_composite(onion, (gif.width + 24, 12))
        c.alpha_composite(atlas, (12, max(gif.height, onion.height) + 24))
        frames.append(c)
    save_anim(frames, "robot-frames.webp", gif.info.get("duration", 125), pixel=True)

    # 7 3D
    three_d(src, a.fox)

    # 9 cold starts
    copy(os.path.join(cs2, "teacup_before_after.png"), "robot-teacup.webp", pixel=True)
    copy(os.path.join(formb, "before-after.png"), "formb-before-after.webp")

    numbers(src)
    sizes = {f: os.path.getsize(os.path.join(IMG, f)) for f in os.listdir(IMG)}
    for f in sizes:
        assert max(Image.open(os.path.join(IMG, f)).size) <= MAX, f
    total = sum(sizes.values())
    print(f"total\t{len(sizes)} files, {total / 1e6:.1f} MB")
    assert total < 10e6, "over the 10 MB budget"
    for md in ("../README.md", "README.md"):  # every picture the pages show was built
        for name in re.findall(r"img/([\w.-]+\.(?:webp|png))", open(os.path.join(HERE, md)).read()):
            assert name in sizes, f"{md} shows img/{name}, which this build did not make"
    shutil.rmtree(out)
    shutil.move(IMG, out)


if __name__ == "__main__":
    main()
