# Bake, frame sequences, pixel art, motion

The `bake:` options of a kind are in [files.md](files.md); this is how the command behaves.

- `bake`: redoes a picture only when the original is newer, and a sequence's sheet also when its frames, their order or their `ms` changed in the manifest. `scene` uses these pictures for ids, so run it after `bake`. A sequence is baked as one: each frame is aligned to frame 0 by scale and shift (by where the drawing overlaps most, not by its outer box, which a stepping foot moves), parts that barely differ from frame 0 take frame 0's pixels (no redraw jitter), then all frames share one crop box and one scale. It writes `baked/<seq>.sheet.png` (one row) and `.sheet.json` (each frame's rectangle, order, ms, and the anchor: bottom centre of frame 0's drawing, the same point in every frame), a `.gif`, and an `.onion.png` with the frames and, under each, what differs from frame 0 in pink. `serve` plays sequences at the top of the page.
- `motion`: no Codex. From a still (an id) or a sequence (its name), baked pictures where there are any: `--bob` squashes by that share of the height and back, feet fixed; `--swap` maps exact colours (use it on baked palette pictures). A sequence's anchor carries over (a render's floor point): a recolour keeps it, bob squashes about it. Writes the same `baked/<name>.*` files.

## Frame sequences

- A frame sequence needs visible differences: from above the legs are hidden and "steps with the left leg" gives four identical frames; write "the left shoe tip sticks out past the shoulders".
- The model redraws every line of every frame, and sometimes the whole figure at another size. `bake` aligns and pins what it can; a frame it reports as "little stays as in frame 0" was redrawn, not moved: look at the onion picture and redraw that frame with "keep" saying again what must not change. Bake again and read its line: the warning must be gone (cold-start test: the redraw still pinned 3%, and the walk shook). A part that never moves (the body of a walk seen from above) can be made still in code: a project script run after `bake` copies frame 0's still rows into every frame (bake, script, export).

## Pixel art

- Pixel art: the model draws enlarged "pixel art" off the grid; `bake` with `"resample": "box"` at display size, a fixed palette and `alpha` makes it real. Margins vary per picture, so it crops before scaling.
- Say the target grid in the kind's text ("drawn on a 24 by 24 pixel grid, every part at least 2 grid pixels wide"). Without it the model puts detail on a grid of 60 or more that bakes into mush at display size, and redrawn frames differ everywhere, so bake pins little (cold-start test: 2–42% of each walk frame pinned; 85% with the grid). Judge it in a `scene` at display size.
- Take the fixed palette from the pilot (a few colours from each picture, merged, plus neutral greys), not from words: a hand-written one missed the model's mint and cream, and the baked hero went grey.

When `bake` isn't enough (e.g. scaling by the thickness of one part), write a small project script that reads `out/` and writes elsewhere.
