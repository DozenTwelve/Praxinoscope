# Rules from testing

Codex's habits and prompt-writing tricks that hold for any game. All of it was learned with Codex drawing; another model may have other habits. A rule about one game's taste belongs in that game's `style.md`, not here. The keep/change rules (restate what must stay; a `role` per reference) are in SKILL.md; frame-sequence and pixel-art rules in [bake-sequences-motion.md](bake-sequences-motion.md); a reversed description that is wrong in [flows.md](flows.md); lift pictures in [3d.md](3d.md).

## Words

- Imagery gets imagery: "a stone of enlightenment" came out as a sun; write "a … stone".
- Don't write "solid black" for things that must show in a dark game.
- Adjectives swing: "muted" gave flat portraits, "bold, clashing, saturated" gave splashed paint. Give the degree by pointing at a reference ("as bold as ref2, no bolder") instead of piling up adjectives.
- Blocked by moderation (`BLOCKED` in the log): drop body parts and self-harm wording, rephrase, add a new entry.

## Framing, size, viewpoint

- Wide subjects get a landscape canvas; for bosses, say "the head is 1/N of the height".
- A platform or ledge is its own wide kind, not a square one, and the kind's words say so: `"ar": "3:1"` and "Landscape format 3:1, three times as wide as tall: one long, flat platform piece". Asked for at 1:1, half of Tock's six came out 3:1 or 3:2, which suited them better. A piece as tall as it is wide (a gear to stand on) stays in a square kind.
- Fix the viewpoint in words: for a top-down game write "like a floor plan, only the top surface visible", or tall things (arcade cabinets, fridges) come out in 3/4 view and mix with the rest.
- People strictly from above need the parts named: "seen from above" gave belts, boots and shoes; "only the round top of the hood, the shoulders and both arms are visible" gave five heroes truly from above (Neon).
- A character in two layers (legs that turn with the walk, a body that turns with the aim) needs "no legs, no shoes" in the kind of the body; otherwise the shoes are drawn and must be cut off in code (Neon).
- A background that other things stand on (a map, a board, a room) must say where the empty space is and how much ("wide open grass on both sides of the path for towers"); otherwise the model fills every corner (cold-start test: towers had nowhere to stand).
- Give line width as a share of the picture, by how small the thing is on screen: "thin pen lines" drew the same hairline on a sofa and on a boombox a third its size, and at game size the sofa was a ghost on the white floor. "One clear outline, about 1/90 of the picture wide" held for furniture, 1/50 for small things (Neon's ink set); a kind of its own for the small ones keeps the words apart. Look at the pilot at its baked size before the bulk: `bake`, then a `scene` with each thing at the height its baked picture has (`sheet` scales everything to one height and hides this).
- Give sizes as ratios ("the body is about 1/3 of the picture's width"), not "small and clear"; things of one kind must share a size, which only shows in a scene. Bake a kind of tall and wide things by `size` (the long side): by `h` a low, wide one comes out far bigger.

## What the model should not do

- Ask whether the model must draw it at all: breathing, recolours and symmetric patterns are better done in code (`motion`).
- The model does not reliably draw seamless tiles (3 of 6 had seams, 2 still after a rule): `check` finds seams, `bake`'s `seamless` blends them away in code (look at the result repeated in a `scene`).

## Changing things

- Exploring treatments inside a locked style pack does not work: four "treatments" of one portrait came out nearly identical, because the style paragraph and the style references outweigh a line in the subject. To explore, change the look itself (`## look:` sections and `explore`, or a separate project), not the subject.
- To change two things (a face and the framing), do it in two steps: first fix the face, then keep that picture and change only the framing.
