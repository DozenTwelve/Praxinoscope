---
name: praxinoscope
description: Draw a game's art in bulk with Codex's built-in image tool and keep it consistent — style packs, a manifest of what stays fixed and what changes, overnight batches, contact sheets, in-game previews, a browser page to review and reject, and baking to game size. Use when the user wants game art (characters, expressions, backgrounds, props, tiles, CGs, effects) generated, wants to find a style, wants to fill a game with content in an existing style, or asks how their art should be generated, kept consistent or managed.
---

# Praxinoscope

Codex as an image generator: a game's art drawn in bulk, in one consistent style. The agent writes the style pack and the manifest, runs the batches and looks at the results; the person decides at a few gates. Talk to the person in their language.

The core in one line: **in a set of assets, what stays fixed and what changes.** Every reference picture means "take these things from that picture, change the rest". The manifest writes both down; prompts, checks and fixes all come from there.

## First, see where the project is

Read the project: the art folders, how many pictures and what sizes, whether there is a `style.md` / `assets.json`, what the design docs say about art. Then confirm with the person in one sentence: "I think you are at this step." In the same message ask what you can't read from the project: the display size (screen resolution, and how big a character, a prop, an icon is on screen). Write the answer into `style.md` and as `bake:` lines straight away. If you must assume it, say so and bake to the assumption.

| The project | Start at |
|---|---|
| No art, no idea of the style | Explore |
| A few pictures or references they like | Explore, narrowing from those |
| Only a name: "like game X" | Gather references, then reverse a style pack |
| A body of art, but the style is not written down | Reverse the style pack, then fill |
| A style pack already | Fill |
| Only a pose, expression, frame or one change | Write the variants directly |

## Gathering references

When the person names a game, an artist or a look ("like X's portraits") instead of handing over pictures, find the references yourself:

1. Search the web for the look; prefer sources that serve image files directly (a game wiki's file pages and API, museum and public-domain collections, press kits). Wikimedia Commons serves thumbnails only at standard widths (e.g. 1280px).
2. `prax ref PROJECT URL NAME --note "what it is"` downloads one picture into `refs/NAME.png` and records the source in `refs/sources.tsv`. It is an honest client: when a site refuses (403, hotlink protection), take no for an answer and use another source, or ask the person for pictures. Never disguise the client to get past a refusal.
3. Pictures that are grids (a contact sheet, a screenshot of a card grid): `prax cut PROJECT IMAGE --grid 6x4 --box x0,y0,x1,y1 --inset 0.03` cuts them into single references. Crop away interface, labels and numbers; text in a reference leaks into the drawings.
4. `sheet` the references and let the person confirm which ones are the look (gate 2).
5. `prax describe PROJECT refs/a.png refs/b.png … --ask "Write a style guide …"` has Codex write the style description (it draws nothing); cut it down into `## style`.

References are for learning a hand, not for copying: new subjects, names and world, nothing lifted from the source's characters or interface. Use them as style references (no `keep`).

## Four gates

The agent cannot tell whether something "belongs to this family" (doomer test: the drummer was drawn correctly, and the person saw at once it was "not this series"). At a gate, stop: start `serve` and let the person decide on the page (or show contact sheets and preview shots).

1. **Entry point**: the table above, confirmed by the person.
2. **Style**: when exploring, the person picks; when reversing, the person confirms the anchors and the style pack.
3. **Pilot**: 2–5 of each kind first; the person sees sheets and previews before the bulk run.
4. **Spot check**: after the bulk run, a sheet per family.

When the person asks straight away for a trial batch ("draw a few to try"), don't stop to ask first. Before the first `run`, in one message, state the entry point, the references (none: say the look is the model's first picture, and offer to explore at gate 3), the assumed display size and the viewpoint you chose; then draw the pilot. At gate 3 put the references sheet next to the pilot and the baked pictures, and let the person confirm or overturn every assumption there.

Between gates the agent runs on its own: draw, `check`, compare against the style pack, redraw what is plainly broken. If the person says "it's all yours", gates can be skipped, but note which ones and have them looked at afterwards.

**Every "no" from the person becomes a rule in that project's style pack**: write it into `style.md` with a reason, bump the version, redraw, and show old and new side by side. A rule about one game's taste stays in that game's `style.md`; it does not belong in this skill.

## Three flows

**Explore** (they don't know what they want): ask the genre, games they like, what matters most on screen, the display size. Then:

1. In an exploration project, write `## style` (the game, its world, "no readable text"; nothing about the look), one `## kind:` for the test pictures (format and "the subject alone"), and 6–8 very different looks as `## look: NAME` sections, one paragraph each (medium, line, palette, era).
2. `prax explore PROJECT --kind probe --subject hero="…" --subject monster="…" …` writes `<look>.<subject>` for every look × subject (3–4 subjects: hero, a monster, a place, a prop). The look's paragraph is added to the prompt after the subject, never copied into the manifest, so editing one look makes only its row stale. A new `## look:` later: `prax explore PROJECT` adds its row.
3. `run`, then `prax matrix PROJECT matrix.png`: a row per look, a column per subject, names on the edges; a missing or blocked picture is an empty cell that says so. `serve` shows the same grid. This is gate 2: the person picks one or two rows, or a mix ("A's line with B's colour").
4. A second round inside the chosen direction is more looks, not new subjects: write variations as new `## look:` sections (thinner line, fewer colours, more exaggerated) and `explore` again. Varying a "treatment" in the subject does nothing (see the rule on treatments inside a locked style pack below); change the look itself.
5. `prax narrow PROJECT LOOK[,LOOK] NEWDIR` starts the real style pack in a new folder; the exploration stays as it is. `## style` is the exploration's style plus the picked looks' paragraphs (for a mix, cut them into one paragraph that says what comes from which), the kinds are copied, the row's pictures become `anchors/` and the manifest redraws the row's subjects with the new pack, each with another subject's anchor as a style reference. Write the display size and the game's real kinds into it.
6. `run` the new folder and `sheet` the anchors above the redraws: if the paragraph alone (with style references) gives the look, the person confirms the style pack (gate 2 done). Iterate on single pictures with "change one thing". Then stress-test it with 5–10 things of different kinds (people, monsters, props, backgrounds, icons) at display size.

**Reverse a style pack** (art exists): pick 3–6 anchors (the agent picks, the person confirms); measure the hard specs (canvas, background, margins, display size); have Codex describe the anchors (`prax describe`) and cut it down; decide which kind of consistency it is (next section); redraw 2–3 existing pictures with the new pack next to the originals. It is locked when you can't tell them apart.

**Fill** (style is set): write the manifest, `run`, `check`, `sheet`, `scene`, `serve`, record the lessons.

## Two kinds of consistency, opposite use of references

- **Same hand**: one artist, the same line and colour, every subject different (woodcut monsters, card art, props). The reference is a style reference: `{"from": "anchor"}` with no `keep`; the prompt says "draw it the same way, but draw nothing that is in it". Pick references unlike the subject (a four-legged reference for a four-legged beast leaks its content).
- **Same template**: every character is a variant of one base face or body (the Wojak family, dress-up dolls). The reference is a template: `keep` the construction of the base face, `change` hair, accessories, expression, clothes. Used only as a style reference it draws a new face.

When reversing, decide which one it is and say so at the top of `style.md`.

## What stays, what changes

| Relation | keep | change |
|---|---|---|
| Style reference | (nothing: the way it is drawn) | the subject |
| Face template | the base face's construction | hair, accessories, expression, clothes |
| Pose | face, clothes, proportions, details | the pose; the silhouette clearly different |
| Expression | everything but the face, incl. place and size | the face; add `"same": "silhouette"` |
| Change one thing | everything but X | X; restate the whole subject in the prompt |
| Time of day | composition, where everything is | light and sky |
| Frame sequence | the still parts, line for line | the moving parts, one sentence per frame |
| CG | each character's identity, the place's look | composition, action |

Rules from testing:

- If something meant to stay changed (a pose lost what was behind the figure, an expression moved the body), add it to `keep` and **say again what it is**; "as before" is not enough.
- With two or more references, give each a `role` saying what it is for ("only for how big the face is").
- Imagery gets imagery: "a stone of enlightenment" came out as a sun; write "a … stone".
- Don't write "solid black" for things that must show in a dark game.
- Wide subjects get a landscape canvas; for bosses, say "the head is 1/N of the height".
- Blocked by moderation (`BLOCKED` in the log): drop body parts and self-harm wording, rephrase, add a new entry.
- Ask whether the model must draw it at all: breathing, recolours and symmetric patterns are better done in code (`motion`).
- The model does not reliably draw seamless tiles (3 of 6 had seams, 2 still after a rule): `check` finds seams, `bake`'s `seamless` fixes them in code.
- Fix the viewpoint in words: for a top-down game write "like a floor plan, only the top surface visible", or tall things (arcade cabinets, fridges) come out in 3/4 view and mix with the rest.
- A background that other things stand on (a map, a board, a room) must say where the empty space is and how much ("wide open grass on both sides of the path for towers"); otherwise the model fills every corner (cold-start test: towers had nowhere to stand).
- Give sizes as ratios ("the body is about 1/3 of the picture's width"), not "small and clear"; things of one kind must share a size, which only shows in a scene. Bake a kind of tall and wide things by `size` (the long side): by `h` a low, wide one comes out far bigger.
- A frame sequence needs visible differences: from above the legs are hidden and "steps with the left leg" gives four identical frames; write "the left shoe tip sticks out past the shoulders".
- The model redraws every line of every frame, and sometimes the whole figure at another size. `bake` aligns and pins what it can; a frame it reports as "little stays as in frame 0" was redrawn, not moved: look at the onion picture and redraw that frame with "keep" saying again what must not change. Bake again and read its line: the warning must be gone (cold-start test: the redraw still pinned 3%, and the walk shook). A part that never moves (the body of a walk seen from above) can be made still in code: a project script run after `bake` copies frame 0's still rows into every frame (bake, script, export).
- A reversed description can be wrong in a way you won't notice (cards test: Codex called the portraits' palette "sallow ochre, grey olive"; the references are far bolder, and the person saw it at once). Before locking, draw 2–3 new subjects and show them next to the references.
- Adjectives swing: "muted" gave flat portraits, "bold, clashing, saturated" gave splashed paint. Give the degree by pointing at a reference ("as bold as ref2, no bolder") instead of piling up adjectives.
- Exploring treatments inside a locked style pack does not work: four "treatments" of one portrait came out nearly identical, because the style paragraph and the style references outweigh a line in the subject. To explore, change the look itself (`## look:` sections and `explore`, or a separate project), not the subject.
- To change two things (a face and the framing), do it in two steps: first fix the face, then keep that picture and change only the framing.

## Files

One folder per project (inside the game's repo, e.g. `art/prax/`):

```
style.md        the style pack
assets.json     the manifest
anchors/        anchor pictures, references from the person
out/<id>.png    the model's picture; out/<id>.json holds its exact prompt, refs, style version, time and tokens
log.tsv         one line per call: time, id, ok/FAIL/BLOCKED, seconds, tokens, error tail
review.tsv      the person's verdicts from serve: time, id, keep/reject/accept, reason
baked/<id>.png  the picture as the game uses it (bake)
baked/<seq>.*   a sequence: .sheet.png + .sheet.json (for the engine), .gif and .onion.png (for people)
export/atlas*   everything baked, packed for the engine (export)
models/<id>.glb a 3D model lifted from out/<id>.png (lift); models/<id>.json says how and from which picture
_rejected/      rejected pictures, the reason in the name: <id>.<reason>.png
```

### style.md

Sections are `## name`. The script reads only these; any other section (notes, version history) is for people:

```markdown
## style
The style paragraph every prompt carries (English; concrete: line width, palette, "never").

## setting
Optional shared paragraph, used as {setting} inside a kind section.

## kind: sprite
spec: {"ar": "2:3", "alpha": true, "touch": ["bottom"]}
bake: {"h": 600}
The frame for this kind: aspect, composition, transparent background … {setting}

## look: woodblock
Only while exploring: one look's paragraph, added as "Art style: …" after the subject of entries with "look": "woodblock".
```

Start the file with: version, which kind of consistency, where it is seen (display size, background), and each change with its reason.

**The model reads only the text.** `spec` is never sent: state the format in the kind's words too ("Portrait format 3:4, taller than wide"); `lint` warns when a kind has `ar` and the text does not say it (cards test: 6 of 30 came out landscape or square).

`spec` is for `check`: `ar` aspect ratio (±5%), `alpha` must have a transparent background, `touch` edges it may touch, `tile` must tile seamlessly.

`bake` is for `bake`, which turns the model's picture into the game's, written to `baked/<id>.png` (`out/` always keeps the original). Pictures with transparency are first cropped to the subject, then scaled keeping their shape:
- `ar`: crop the middle to a fixed frame first (cards: `"5:7"`); Codex picks its own size near the one asked
- size: `size` long side, `h` height or `w` width, in pixels; `resample`: `"box"` for pixel art, lanczos by default
- colour: `palette`, a list of hex colours (fixed palette for pixel art), or `colors`, a count
- `alpha`: a threshold; transparency becomes all or nothing (pixel art)
- `seamless`: for tiles; blends in a copy shifted by half so it always tiles
- transparent pixels always get the colour of their opaque neighbours (the model leaves coloured halos under alpha 0, which engines bleed into the edge when they filter); visible pixels are unchanged
- `glow`: for lights added in-game; the model's "black" becomes pure black and the edges fade out, otherwise it adds a box
- `align`: `false` for a sequence that is meant to change size or place (an explosion, growing); its frames are then neither aligned nor pinned, only cropped to one box and scaled alike

### assets.json

```json
[
 {"id": "girl", "kind": "sprite", "subject": "the heroine: short black bob, choker, black t-shirt …",
  "refs": [{"from": "anchors/doomergirl.png", "role": "the character", "keep": "her face, hair, choker", "change": "crop widened to the waist"}]},
 {"id": "girl.cry", "kind": "sprite", "subject": "the heroine, crying quietly …",
  "refs": [{"from": "girl", "role": "the sprite to copy", "keep": "the whole sprite line for line: pose, clothes, size and place", "change": "only the face", "same": "silhouette"}]}
]
```

Frames of one animation share `"seq": "girl.walk"` (frame order is manifest order, frame 0 first; optional `"ms"` per frame, default 125) and one kind. Every frame keeps the same picture (the still, or frame 0).

Exploration entries carry `"look": "NAME"` (a `## look: NAME` in `style.md`) and are written by `explore`, not by hand; `lint` reports a look that is not there.

`from` is another entry's id (it waits until that one is drawn) or a path in the project. Ids are dotted (`girl.cry`, `bg.gate.night`) so sheets and the page group them by prefix. To redraw one: move it to `_rejected/<id>.<reason>.png`, change `subject` or `style.md`, `run`. When the old picture should guide its redraw ("same key, older shape"), copy it into `anchors/` and point `from` there, not into `_rejected/`. After changing the style pack or the manifest, `status` lists what is stale and `run --stale 1` redraws it.

## Commands

The script is this skill's `scripts/prax.py`.

```sh
python3 prax.py run PROJECT --par 2 --wait 1800      # draw everything not drawn yet; --only a,b for just those
python3 prax.py run PROJECT --stale 1                  # move stale pictures to _rejected/<id>.stale.png and redraw
python3 prax.py status PROJECT                         # drawn, blocked, stale, manifest mistakes
python3 prax.py serve PROJECT                          # the asset library at http://127.0.0.1:8765: keep / reject / accept
python3 prax.py take PROJECT ID [PICTURE]              # Codex drawing in its own session: the prompt, then file the picture
python3 prax.py describe PROJECT refs/a.png refs/b.png --ask "…"   # Codex looks and writes, draws nothing
uv run --with pillow prax.py ref PROJECT URL NAME --note "…"      # one reference from the web, source recorded
uv run --with pillow prax.py cut PROJECT IMAGE --grid 6x4 --box x0,y0,x1,y1 --inset 0.03
python3 prax.py lint PROJECT                           # manifest only: missing refs, duplicates, cycles, unknown kind, roles
uv run --with pillow prax.py check PROJECT             # aspect, transparency, edges, tile seams, silhouette drift
uv run --with pillow prax.py sheet PROJECT out.png anchors/a.png / girl girl.cry girl.smile --h 300
uv run --with pillow prax.py scene PROJECT shot.png --fill bg.room-night --put girl:640:720:600 --say "Her|…"
uv run --with pillow prax.py bake PROJECT              # game-size pictures per the bake: lines; --only, --force 1
uv run --with pillow prax.py motion PROJECT girl girl.idle --bob 0.03 --frames 6       # frames made in code
uv run --with pillow prax.py motion PROJECT girl.walk girl.walk.red --swap ff2d95:c8102e  # recolour, exact hex
uv run --with pillow prax.py export PROJECT --max 2048 --pad 2 --godot 1   # atlas pages + JSON for the engine
python3 prax.py explore PROJECT --kind probe --subject hero="…" --subject coin="…"   # every look x subject
uv run --with pillow prax.py matrix PROJECT matrix.png --h 240   # looks x subjects, labelled, gaps kept
python3 prax.py narrow PROJECT woodblock ../pack                  # picked look(s) -> a new style pack's start
python3 prax.py turn PROJECT models/fox.glb fox --kind fox --views 8 --angle 30 --action Walk --fps 12   # Blender, not Codex
uv run --with pillow prax.py lift PROJECT chest       # out/chest.png -> models/chest.glb on fal.ai (FAL_KEY); --resume REQUEST_ID
```

- `run`: one `codex exec` per picture in an empty temp folder (reasoning effort low), references passed as `--image=refN.png`. Drawn pictures are skipped, so it resumes; entries wait for their references. Three failures in a row almost always mean the 5-hour usage limit: with `--wait` it sleeps that many seconds and goes on, so it can run overnight. Blocked pictures are not retried. It does not start while `lint` reports errors. When Codex is cut off, the picture is often already in `$CODEX_HOME/generated_images/<thread>/` (`~/.codex` by default); the script picks it up.
- Stale: the prompt the picture would get now differs from the one it got (style pack, `subject`, or a reference's keep/change changed), or a picture it copies (a reference with `keep`) was redrawn since; whatever copies a stale picture is stale too. A style reference (no `keep`) being redrawn does not count. Times come from `out/<id>.json`, so copies and git checkouts don't matter.
- `serve`: the asset library and the gates in one page. All pictures grouped by family, filterable (unreviewed, stale, not drawn, blocked); click one for the large picture, the baked game-size picture, its references, earlier rejects and the full prompt. "Reject" needs a reason: the picture moves to `_rejected/<id>.<reason>.png` and the next `run` redraws it. "Accept" makes a stale picture current. Every verdict is a line in `review.tsv`. **After a review, read the new lines in `review.tsv`: for each reject, decide whether it is about that picture (change its `subject`) or the whole kind (a rule in `style.md`, version bumped), then `run`.**
- `sheet`: everything at one height on grey (grey shows through transparency), `/` starts a row; **put the anchor first**. Judge "is this one batch" only from a sheet.
- `bake`: redoes a picture only when the original is newer. For pixel games, give `scene` the `baked/<id>.png` paths. A sequence is baked as one: each frame is aligned to frame 0 by scale and shift (by where the drawing overlaps most, not by its outer box, which a stepping foot moves), parts that barely differ from frame 0 take frame 0's pixels (no redraw jitter), then all frames share one crop box and one scale. It writes `baked/<seq>.sheet.png` (one row) and `.sheet.json` (each frame's rectangle, order, ms, and the anchor: bottom centre of frame 0's drawing, the same point in every frame), a `.gif`, and an `.onion.png` with the frames and, under each, what differs from frame 0 in pink. `serve` plays sequences at the top of the page.
- `motion`: no Codex. From a still (an id) or a sequence (its name), baked pictures where there are any: `--bob` squashes by that share of the height and back, feet fixed; `--swap` maps exact colours (use it on baked palette pictures). Writes the same `baked/<name>.*` files.
- `export`: packs every baked picture and sequence frame (the manifest's and motion's) into `export/atlas.png` + `atlas.json`, or `atlas-0`, `atlas-1` … when one page of `--max` pixels is not enough (a sequence stays on one page). The JSON is TexturePacker's hash format, which PixiJS (`Assets.load`, sequences under `animations`, pages linked) and Phaser (`load.atlas`) read and most engines have an importer for; sequence frames carry `duration` (ms) and a pivot (`pivot` and `anchor`, 0–1). Each picture's edge pixels are repeated once around it (`--extrude`) so filtering never bleeds a neighbour in. `--godot 1` adds a SpriteFrames `.tres` per page, holding the sequences; single pictures are regions in the JSON, or use their `baked/` PNGs. It lists what is drawn but not baked, and stale bakes; bake first.
- `turn`: when one character must be seen from several sides (4 or 8 directions, a walk in each) and look the same in all of them, which Codex cannot draw reliably, render it from a 3D model (a glb) with Blender (`blender` on PATH or `BLENDER=`) instead. It writes `out/<id>.png` (`fox.sw`, or `fox.walk.sw.03` with one `seq` per direction) and entries with `"render"`: `run` never sends them to Codex, and they are stale only when the model file, the camera or the light changed (run `turn` again). One camera, light and scale for every view and action, so bake keeps the frame whole and the anchor is the floor point. `--light soft` (the default) is bright and even with some shading; `studio` is harsher and more 3D; `flat` shows the texture's own colours, unlit, for games with a flat 2D look. A model from `lift` comes out about a stop darker than its picture: add `--exposure 1`. Renders look 3D; to bring them into the style pack, use one as a `keep` reference ("same pose and framing, drawn in the style").
- `lift`: when the person wants a 3D model, or one thing seen turning (a set of views that must match), and has no model: one drawn picture becomes `models/<id>.glb` on fal.ai (`fal-ai/trellis-2` by default; `--resolution 1024`, `--faces 50000`, `--seed 1`), then `turn PROJECT models/<id>.glb NAME --kind K`. **Ask first**: the picture is uploaded to fal and the model's maker, and each call costs about $0.30; before a batch, say the total. The key comes only from `FAL_KEY` in the environment; never write it into a file or print it. `models/<id>.json` records the endpoint, parameters, request id, the picture's sha1 and the price; `status` reports the model stale when its picture is redrawn, and renders from it go stale once it is lifted again. It submits once and never retries: when fal says the account is locked or out of money (new accounts can stay locked for a while after a top-up), stop and send the person to fal's billing page or support; when it times out, `--resume REQUEST_ID` fetches the result without paying again. Draw the picture for it in its own kind:
  ```markdown
  ## kind: lift
  spec: {"ar": "1:1", "alpha": true}
  A square picture (1:1) made to be turned into a 3D model: ONE object alone, centred, whole, on a transparent background. Seen from the front, slightly from above. Flat even light from every side: no cast shadows, no dark shading side, no rim light, no glow; every surface shows its own colour. Full, solid shapes, a clear silhouette, no thin loose parts.
  ```
  Lessons from testing: shadows and dark sides are baked into the model's colours (a figure with a shaded half came back with a black face); glowing parts become plain colour; the back is the model's own guess. A flat-lit chest came back nearly perfect.
- `scene`: one frame at game resolution (background covers the frame, sprites or props placed as `id:x:foot-y:height`, optional dialogue box, `--pixel 4` for a nearest-neighbour pixel game). `--tile 1` repeats the fill unscaled instead (a baked floor tile). A picture that looks good alone does not count; look at it in the game. The scene is a quick check, not a level to polish.

## After each batch

1. `check`, a `sheet` per family, `scene` for a few typical frames.
2. Look first yourself; move the plainly broken to `_rejected/` with a reason and redraw.
3. Write "lessons from this batch" in `style.md` or the project notes: what drifted and how it was fixed.
4. Start `serve` (or show sheets and previews) and wait for the person.

## Known Codex details

- 1–3 minutes a picture; square is 1254, portrait 2:3 is 1024×1536, landscape 16:9 is 1672×941. A call takes 100–170k input tokens (mostly Codex's own imagegen skill, cached).
- The built-in tool gives real transparency (RGBA); no magenta-key cutting needed.
- Pixel art: the model draws enlarged "pixel art" off the grid; `bake` with `"resample": "box"` at display size, a fixed palette and `alpha` makes it real. Margins vary per picture, so it crops before scaling.
- Say the target grid in the kind's text ("drawn on a 24 by 24 pixel grid, every part at least 2 grid pixels wide"). Without it the model puts detail on a grid of 60 or more that bakes into mush at display size, and redrawn frames differ everywhere, so bake pins little (cold-start test: 2–42% of each walk frame pinned; 85% with the grid). Judge it in a `scene` at display size.
- Take the fixed palette from the pilot (a few colours from each picture, merged, plus neutral greys), not from words: a hand-written one missed the model's mint and cream, and the baked hero went grey.
- When `bake` isn't enough (e.g. scaling by the thickness of one part), write a small project script that reads `out/` and writes elsewhere.
- Parallel: eight streams (four projects × 2) drew 148 pictures in about 30 minutes without hitting the usage limit.

## If you are Codex

Everything above holds when Codex itself is the agent; only drawing and the sandbox differ. Never edit `prax.py` or write a script to get around it: if a command fails, tell the person what failed.

- Install: link this folder as `~/.agents/skills/praxinoscope` (Codex also reads `$CODEX_HOME/skills`).
- Draw in your own session, one entry at a time, in manifest order (an entry waits until the entries it references are drawn):
  1. `python3 prax.py take PROJECT ID` prints the exact prompt `run` would send and which file is `ref1.png`, `ref2.png` …
  2. Look at those reference pictures, then draw from that prompt with your built-in image tool.
  3. `python3 prax.py take PROJECT ID PICTURE` files the picture (it lands in `$CODEX_HOME/generated_images/<thread>/`) as `out/ID.png` with its json, so `status`, `stale`, `check`, `bake` and `serve` treat it like any other. A redraw (rejected or stale) is the same three steps; move the old picture to `_rejected/` first.
- In the `workspace-write` sandbox (no network, nothing written outside the project):
  - `run` fails at once: its nested `codex exec` cannot write `$CODEX_HOME`. It works only with full access; for an overnight batch, ask the person to run it in their own terminal.
  - `uv run --with pillow` cannot fetch Pillow or write uv's cache. Ask the person to start Codex with `--add-dir "$(uv cache dir)"` (enough once Pillow is cached) or to allow network.
  - `serve` cannot open a port. Give the person the command to run in their terminal, and show the sheets meanwhile.
- At a gate, end your turn with the question; the person answers in the next turn (`codex exec resume` when non-interactive).
