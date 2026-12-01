# Running batches and reviewing

- `run`: one `codex exec` per picture in an empty temp folder (reasoning effort low), references passed as `--image=refN.png`. Drawn pictures are skipped, so it resumes; entries wait for their references. Three failures in a row almost always mean the 5-hour usage limit: with `--wait` it sleeps that many seconds and goes on, so it can run overnight. Blocked pictures are not retried. It does not start while `lint` reports errors. When Codex is cut off, the picture is often already in `$CODEX_HOME/generated_images/<thread>/` (`~/.codex` by default); the script picks it up.
- `status` and `run --stale 1`: what counts as stale is in [files.md](files.md).
- `serve`: the asset library and the gates in one page. All pictures grouped by family, filterable (unreviewed, stale, not drawn, blocked); click one for the large picture, the baked game-size picture, its references, earlier rejects and the full prompt. "Reject" needs a reason: the picture moves to `_rejected/<id>.<reason>.png` and the next `run` redraws it. "Accept" makes a stale picture current. Every verdict is a line in `review.tsv`. **After a review, read the new lines in `review.tsv`: for each reject, decide whether it is about that picture (change its `subject`) or the whole kind (a rule in `style.md`, version bumped), then `run`.**
- `sheet`: everything at one height on grey (grey shows through transparency), `/` starts a row; **put the anchor first**. Judge "is this one batch" only from a sheet.
- `scene`: one frame at game resolution (background covers the frame, sprites or props placed as `id:x:foot-y:height`, optional dialogue box, `--pixel 4` for a nearest-neighbour pixel game). `--tile 1` repeats the fill unscaled instead (a baked floor tile). A picture that looks good alone does not count; look at it in the game. The scene is a quick check, not a level to polish.

## Known Codex details

- 1–3 minutes a picture; square is 1254, portrait 2:3 is 1024×1536, landscape 16:9 is 1672×941. A call takes 100–170k input tokens (mostly Codex's own imagegen skill, cached).
- The built-in tool gives real transparency (RGBA); no magenta-key cutting needed.
- Parallel: eight streams (four projects × 2) drew 148 pictures in about 30 minutes without hitting the usage limit.

Pixel art details: [bake-sequences-motion.md](bake-sequences-motion.md).
