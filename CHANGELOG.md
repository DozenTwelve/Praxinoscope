# Changelog

## [0.1.0] - 2026-12-01

First version.

- Drawing: `run` makes one `codex exec` per picture; parallel, resumes, waits out the usage limit overnight, never retries a blocked picture, picks up pictures from a cut-off Codex.
- Style pack (`style.md`: `## style`, `## kind:` with `spec:` and `bake:`, `## look:`) and manifest (`assets.json`: refs with keep/change/role/same, `seq`, `look`).
- Checks: `lint` (manifest mistakes), `check` (aspect, transparency, edges, tile seams, silhouette drift), `status` and `run --stale 1` (pictures whose prompt or copied reference changed).
- Looking: `sheet` contact sheets, `scene` game-resolution previews, `serve` the asset library page with keep / reject with a reason / accept, written to `review.tsv`.
- References and style: `ref` (honest download, source recorded), `cut` (grids into single references), `describe` (Codex writes a style guide).
- Exploring: `explore` (every look × subject), `matrix` (labelled comparison grid), `narrow` (a picked look becomes a new style pack).
- Game-ready: `bake` (size, palette, alpha cut, seamless tiles, colour bled under transparency, glow), frame sequences (aligned by ink overlap, still parts pinned; sprite sheet, gif, onion skin), `motion` (bob and recolour in code), `export` (TexturePacker JSON atlas for PixiJS and Phaser, Godot `.tres`).
- 3D: `turn` renders a glb with Blender into 4 or 8 directions and walk cycles in one camera and light (`--light soft|studio|flat`, `--exposure`); `lift` turns a drawn picture into a glb on fal.ai.
- Codex as the agent: `take` prints the prompt and files a picture drawn in Codex's own session.
- Skill layout after [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills) (MIT): `SKILL.md` cut to the core with `references/`, `tools/validate_skill.py`, `tools/trigger_check.py`, Claude Code plugin and marketplace manifests, `install/install.sh`, CI.
