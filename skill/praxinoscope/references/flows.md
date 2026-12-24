# Three flows

Which one to start with: the entry table in SKILL.md, confirmed by the person (gate 1).

## Explore (they don't know what they want)

Ask the genre, games they like, what matters most on screen, the display size. Then:

1. In an exploration project, write `## style` (the game, its world, "no readable text"; nothing about the look), one `## kind:` for the test pictures (format and "the subject alone"), a second kind for any subject that is not a lone object (a wide scene, a tile that fills the square edge to edge) given in an `explore` of its own (step 2; under "the subject alone" a tile came out as a block lying on paper, a library as a shadow box), and 6–8 very different looks as `## look: NAME` sections, one paragraph each (medium, line, palette, era).
2. `prax.py explore PROJECT --kind probe --subject hero="…" --subject monster="…" …` writes `<look>.<subject>` for every look × subject (3–4 subjects: hero, a monster, a place, a prop). The look's paragraph is added to the prompt after the subject, never copied into the manifest, so editing one look makes only its row stale. `--kind` holds for all subjects of a call, so two kinds are two calls:

   ```sh
   python3 prax.py explore PROJECT --kind probe --subject hero="…" --subject monster="…"
   python3 prax.py explore PROJECT --kind wide --subject room="…"
   ```

   A subject keeps the kind it was first given (to change it, edit `assets.json`). A new `## look:` later: `prax.py explore PROJECT` adds its row. A subject that turns out not to help: `prax.py explore PROJECT --drop NAME[,NAME]` takes it out of every look and moves its pictures to `_rejected/<id>.dropped.png`; it refuses while another entry uses one of them as a reference.
3. `run`, then `prax.py matrix PROJECT matrix.png`: a row per look, a column per subject, names on the edges; a missing or blocked picture is an empty cell that says so. `serve` shows the same grid. This is gate 2: the person picks one or two rows, or a mix ("A's line with B's colour").
4. A clear pick (one row, or a mix the person spelled out) goes straight to step 5: the mix is cut into one paragraph there, so don't draw the mix as new looks first. A second round is only for when the person can't choose or asks for variants, and it is more looks, not new subjects: write variations as new `## look:` sections (thinner line, fewer colours, more exaggerated) and `explore` again. Varying a "treatment" in the subject does nothing (see the rule on treatments inside a locked style pack in [lessons.md](lessons.md)); change the look itself.
5. `prax.py narrow PROJECT LOOK[,LOOK] NEWDIR` starts the real style pack in a new folder; the exploration stays as it is. `## style` is the exploration's style plus the picked looks' paragraphs (for a mix, cut them into one paragraph that says what comes from which), the kinds are copied, the row's pictures become `anchors/` and the manifest redraws the row's subjects with the new pack, each with another subject's anchor as a style reference: a picture of one thing, and a scene only when the row has nothing else, since a scene may hold the very subject (Night Orchard: the crow's reference was a field full of crows). It prints which reference each entry got, and which subjects it left out because they are not drawn; it cannot tell that two subjects are alike (two monsters), so read the list and, where they are, point `from` at another anchor in `assets.json` before `run`. Write the display size and the game's real kinds into it.
6. `run` the new folder and `sheet` the anchors above the redraws: if the paragraph alone (with style references) gives the look, the person confirms the style pack (gate 2 done). Iterate on single pictures with "change one thing". Then stress-test it with 5–10 things of different kinds (people, monsters, props, backgrounds, icons) at display size.

## Reverse a style pack (art exists)

Pick 3–6 anchors (the agent picks, the person confirms); measure the hard specs (canvas, background, margins, display size); have Codex describe the anchors (`prax.py describe`; without Codex, describe them yourself) and cut it down; decide which kind of consistency it is (SKILL.md, "Two kinds of consistency"); redraw 2–3 existing pictures with the new pack next to the originals. It is locked when you can't tell them apart.

A reversed description can be wrong in a way you won't notice (cards test: Codex called the portraits' palette "sallow ochre, grey olive"; the references are far bolder, and the person saw it at once). Before locking, draw 2–3 new subjects and show them next to the references.

## Fill (style is set)

Write the manifest, `run`, `check`, `sheet`, `scene`, `serve`, record the lessons.
