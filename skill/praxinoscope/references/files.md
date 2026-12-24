# The project folder, the style pack and the manifest

## Files

One folder per project (inside the game's repo, e.g. `art/prax/`):

```
style.md        the style pack
assets.json     the manifest
anchors/        anchor pictures, references from the person
out/<id>.png    the model's picture; out/<id>.json holds its exact prompt, refs, style version, backend, model, quality sent, time and, where reported, tokens and cost
out/raw/<id>.png the picture as it came, when its key colour was cut out (below)
log.tsv         one line per call: time, id, ok/FAIL/BLOCKED (not Codex: also LIMIT/STOP/UNSURE), seconds, tokens, error tail, backend (not Codex: also model, cost and, if one was sent, quality)
review.tsv      the person's verdicts from serve: time (2026-12-21 18:00:00; lines of 0.2.0 and earlier have no year), id, keep/reject/accept, reason
baked/<id>.png  the picture as the game uses it (bake)
baked/bake.json the bake: settings each baked picture was made with (bake), so a changed line is noticed
baked/<seq>.*   a sequence: .sheet.png + .sheet.json (for the engine), .gif and .onion.png (for people)
export/atlas*   everything baked, packed for the engine (export)
models/<id>.glb a 3D model lifted from out/<id>.png (lift); models/<id>.json says how and from which picture; models/pending/<id>.json: a submit not fetched yet (lift --resume)
_rejected/      earlier pictures with their json, the reason in the name: <id>.<reason>.png, <reason>2 … (rejected; stale; dropped; replaced: by take); raw/ holds the originals of those that were cut out
```

## style.md

Sections are `## name`. The script reads only these; any other section (notes, version history) is for people:

```markdown
## style
The style paragraph every prompt carries (English; concrete: line width, palette, "never").

## setting
Optional shared paragraph, used as {setting} inside a kind section (so does any section whose name is letters, digits, `_` and spaces; `lint` warns of one that is not there).

## kind: sprite
spec: {"ar": "2:3", "alpha": true, "touch": ["bottom"]}
bake: {"h": 600}
Portrait format 2:3, taller than wide: composition, transparent background … {setting}

## look: woodblock
Only while exploring: one look's paragraph, added as "Art style: …" after the subject of entries with "look": "woodblock".
```

Start the file with: version, which kind of consistency, where it is seen (display size, background), and each change with its reason.

A `spec:` line under `## style` names the backend and model (and quality) that draw the project, when that is not Codex: [backends.md](backends.md).

**State the format in the kind's words too** ("Portrait format 3:4, taller than wide"). Codex never sees `spec`, and for the other backends only `ar` and `alpha` become settings; `lint` warns when a kind has `ar` and the text does not say it (cards test: 6 of 30 came out landscape or square).

A kind's `spec` is for `check`: `ar` aspect ratio (±5%), `alpha` must have a transparent background, `touch` edges it may touch, `tile` must tile seamlessly. `key`, with `alpha`, is for models that cannot draw a transparent background: the colour drawn behind the subject and then cut out, six hex digits, `"ff00ff"` unless said ([below](#a-background-cut-out)).

`bake` is for `bake`, which turns the model's picture into the game's, `baked/<id>.png` (`out/` keeps the original). Pictures with transparency are cropped to the subject, then scaled keeping their shape:
- `ar`: crop the middle to a fixed frame first (cards: `"5:7"`); Codex picks its own size near the one asked
- size: `size` long side, `h` height or `w` width, in pixels; `resample`: `"box"` for pixel art, `"nearest"` to take single pixels, lanczos by default
- `crop`: `false` keeps the whole picture with its margin, for a sequence too; another entry's id [crops it like that one](bake-sequences-motion.md#sizes-and-turning-points)
- colour: `palette`, a list of hex colours, `["ff2d95", "101014"]` (for pixel art), or `colors`, a count
- `alpha`: a threshold; transparency becomes all or nothing (pixel art)
- `fill`: a hex colour put behind what is see-through inside the drawing ([when](bake-sequences-motion.md#holes-in-the-drawing))
- `seamless`: for square tiles, with a `size`; blends in a copy shifted by half. A strong line in the middle can still leave a seam: look at it repeated (`scene --tile 1`)
- transparent pixels always get the colour of their opaque neighbours (else engines bleed the model's halos into the edge); visible ones are unchanged
- `glow`: for lights added in-game; the model's "black" becomes pure black and the edges fade out, or it adds a box
- `anchor`: the point it stands on or turns about, shares of the drawing: `[0.5, 0.4]`
- `align`: `false` for a sequence meant to change size or place (an explosion, growing): its frames are cropped to one box and scaled alike, not aligned or pinned

Sequences, when to set `anchor`: [bake-sequences-motion.md](bake-sequences-motion.md).

## assets.json

```json
[
 {"id": "girl", "kind": "sprite", "subject": "the heroine: short black bob, choker, black t-shirt …",
  "refs": [{"from": "anchors/doomergirl.png", "role": "the character", "keep": "her face, hair, choker", "change": "crop widened to the waist"}]},
 {"id": "girl.cry", "kind": "sprite", "subject": "the heroine, crying quietly …",
  "refs": [{"from": "girl", "role": "the sprite to copy", "keep": "the whole sprite line for line: pose, clothes, size and place", "change": "only the face", "same": "silhouette"}]}
]
```

Frames of one animation share `"seq": "girl.walk"` (frame order is manifest order, frame 0 first; optional `"ms"` per frame, above 0, default 125) and one kind; the name follows the same rule as an id (below). Every frame keeps the same picture (the still, or frame 0).

An entry's own `"bake": {"w": 82}` goes over its kind's `bake:` line ([how](bake-sequences-motion.md#sizes-and-turning-points)).

Exploration entries carry `"look": "NAME"` (a `## look: NAME` in `style.md`) and are written by `explore`, not by hand; `lint` reports one that is not there.

`from` is another entry's id (it waits until that one is drawn) or a path in the project. Ids are dotted (`girl.cry`, `bg.gate.night`) so sheets and the page group them by prefix; they name files, so `lint` refuses one with a slash or anything else a file name cannot have on macOS, Linux or Windows. Two that differ only in case, or in how an accent is written, are one file on macOS and Windows: `lint` stops there and warns elsewhere. To redraw: move `out/<id>.png` and `.json` to `_rejected/<id>.<reason>.png` and `.json` (and `out/raw/<id>.png`, if there is one, to `_rejected/raw/<id>.<reason>.png`), never over an earlier one (`<reason>2`, `<reason>3` …; reject on the page does all this), change `subject` or `style.md`, then `run --only` those ids: a bare `run` draws every entry without a picture, also those that have not passed the pilot. When the old picture should guide its redraw ("same key, older shape"), copy it into `anchors/` and point `from` there, not into `_rejected/`. After changing the style pack or the manifest, `status` lists what is stale and `run --stale 1 --only` those ids redraws it (without `--only` it also draws every entry not drawn yet).

Entries made by `turn` carry `"render"` instead of being drawn: [3d.md](3d.md).

## A background cut out

Keep writing "on a transparent background" in the kind: for a model that cannot draw one ([backends.md](backends.md)) `run` puts the key colour in those words' place, and lays references that are cut out already on the same colour. The words sent are in `out/<id>.json` under `keyed`; `prompt` stays the manifest's, so nothing goes stale.

- **The colour** is magenta. For a kind with pink, magenta or purple in it, write `"key": "00ff00"` into its `spec`: what has the very colour of the background is cut out too, and what is close to it loses some at an edge without an outline.
- **Look at the edges** of the pilot, on dark and on light (`sheet` with `--bg '#101014'`, then `'#f0f0ec'`). Outlined and plainly coloured subjects come out clean. Glass, smoke, a wide soft glow and the deep end of a narrow gap keep some of the key colour, and a model may mix a little of it into its dark outlines, a thin reddish rim on dark; a model that draws transparency itself is better for those.
- **"not cut out"** on an entry's line, and in `check`, with the reason: the picture is filed as it came. "Not magenta" or "not even": the model drew no flat colour of that hue (its own shade is fine), often because the kind or `subject` speaks of a floor, a room or a shadow; drawing it again costs again. An error of this computer (no memory, no disk): once solved, `key` (below) cuts it for free.
- **The picture as it came** stays in `out/raw/<id>.png` and moves to `_rejected/raw/` with its picture. `uv run --with pillow prax.py key PROJECT [ID ...]` cuts again from it, free: after an update of this script, or after changing `"key"` to the colour the model really drew. Copies of the picture stay current; bake it again. A `"key"` changed for the sake of new pictures says nothing about the old ones.

## Stale

Stale: the prompt the picture would get now differs from the one it got (style pack, `subject`, or a reference's keep/change changed), its references are other pictures than the ones it was drawn from (a `from` swapped, even for one with the same role), or a picture it copies (a reference with `keep`) was redrawn since; whatever copies a stale picture is stale too, unless it was accepted as it is while that picture was stale (it goes stale again when that picture, or any picture it copies in turn, is redrawn or its prompt or refs change). A style reference (no `keep`) being redrawn does not count. Times come from `out/<id>.json`, so copies and git checkouts don't matter. A file in `anchors/` or `refs/` painted over under the same name is not noticed: give the new picture a new name and point `from` at it.
