# More pictures

These pictures go with the steps in the [main README](../README.md). [`build.py`](build.py) rebuilds all of them except the review-page screenshot, the banner and the social preview: `uv run --with pillow showcase/build.py`. It needs Blender and the test projects' pictures, which are not committed. [`reddit.py`](reddit.py) builds the Reddit gallery cards from the same folders (output is not committed).

## Explore and narrow

In the third cold start the person picked "the layered paper-cut, with ink-wash colours". Top: the explore row, used as reference. Bottom: the four subjects redrawn with the narrowed pack.

![narrow: the chosen row on top, the new style pack's redraw below](img/narrow-octopus.webp)

## Keep and change

This is the manifest entry behind each expression in the main README:

```json
{
  "id": "hero.sad",
  "kind": "sprite",
  "subject": "the same character as ref1.png, sad: brows tilted up, eyes looking down, mouth turned down.",
  "refs": [{
    "from": "hero",
    "role": "the sprite to copy",
    "keep": "the whole sprite line for line: the same person, pose, clothes, size and place on the canvas",
    "change": "only the face: sad: brows tilted up, eyes looking down, mouth turned down",
    "same": "silhouette"
  }]
}
```

Backgrounds work the same way. The night version keeps "the whole composition: every building and object, its shape and place, the camera" and changes "only the time of day and the light".

![day and night variants of three backgrounds](img/doomer-daynight.webp)

## Rejects and staleness

Neon floor tiles, left to right:

- `seam`: the edges did not join. Pack v2 added a rule, and `check` caught the failures.
- `loud`: the person saw the test room and called the floor visual noise. Pack v4 made the floor "dark, low contrast, small pattern".
- the tile now in the game.

![floor tiles: seam, loud, final](img/rejected-neon-tiles.webp)

The madam in this concert CG was redrawn for not fitting the meme family (`not-wojak`), which left the CG stale. `run --stale 1` redrew it.

![the concert CG: stale, then redrawn](img/stale-concert.webp)

## Sets and game-ready

A hand of the card game's cards at the size they have on screen:

![a hand of card-game cards](img/cards-hand.webp)

Neon's sprites in a test room at 480×270, shown 3× (made small by that project's own `post.py`, not by `bake`):

![a test room built from baked sprites](img/neon-room.webp)

The second cold start's robot. The walk is on the left. The onion skin on the right puts each frame over frame 0, with what moved in magenta. The atlas from `export --godot 1` is below.

![the robot's walk, its onion skin and the exported atlas](img/robot-frames.webp)

The teacup was "too big, like a boss; it's only a minion". The agent treated this as a size problem, not a drawing problem, and made a new `minion` kind that bakes by its longest side.

![the teacup before and after](img/robot-teacup.webp)

## Codex as the agent

In form B, Codex itself ran the skill. The person said two "no"s: the hero should be an adult in her thirties, and the print grain should be much stronger. Codex turned both into rules in pack v0.3. Later it swapped the modern key for an old long-shanked one. Before on the left, after on the right.

![form B: before and after](img/formb-before-after.webp)

## A walk from a rigged model

`turn --action Walk` renders all 8 directions at one scale, with one ground point.

![a fox walking in 8 directions](img/fox-walk.webp)

The Fox model comes from the [Khronos glTF Sample Assets](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/Fox):

- model © 2014 PixelMannen, CC0 1.0;
- rigging and animation © 2014 tomkranis, CC BY 4.0;
- glTF conversion © 2017 @AsoboStudio and @scurest, CC BY 4.0.

The render is a derivative under CC BY 4.0.

## The two games

Dark Pattern's pilot sheet for act 1, made with the image model through OpenRouter. The new monsters stand next to the old ones at in-game size, each with three poses on one canvas so they swap in place. The labels are in Chinese.

![Dark Pattern act 1 pilot sheet](img/game-darkpattern-act1.webp)

Road's End's ground textures and props, drawn by Codex on magenta and keyed out:

![Road's End ground textures and props](img/game-roads-end-art.webp)
