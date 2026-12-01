# Changelog

## [Unreleased]

- `serve` answers only its own page: every request needs a loopback Host (`127.0.0.1`, `localhost` or `[::1]`, any port, so `ssh -L` and `--port 0` work), and a verdict also needs that same Origin and `Content-Type: application/json`, so another web page can no longer file verdicts into `review.tsv` or read the library (DNS rebinding). A refused request says which address to open. `--port 0` prints the port it got.
- `turn` finds `models/<id>.glb` inside the project, not only in the current folder (and says which one it uses when both exist and differ), and stops before Blender when the model is missing or an id it would write belongs to another entry. Running it again for a NAME and action replaces exactly that NAME's renders, whatever model they came from: `hero` no longer deletes `hero.big`'s. `turn.py` gives the new world a node tree on Blender before 5.0 (where it crashed); tested on Blender 5.3.
- `run --wait` sees the usage limit with only one picture left (a round where every try failed counts, not only three failures in a row), and stops after 6 hours of waiting with nothing drawn instead of retrying for ever.
- `run --stale 1` numbers the old pictures it moves aside (`<id>.stale2.png`, ...) instead of overwriting the last one.
- `run` no longer stops the batch on a JSON line Codex left cut off at a timeout.
- Renders in `serve`: "accept as is" now holds for a render (its json keeps the camera and model sha1 it was accepted with), and a rejected render shows in `status` as `- (rendered: run turn again)` and in `run` as `not rendered: run turn again`, instead of silently never coming back.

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
