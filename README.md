# Praxinoscope

An agent skill that uses Codex's built-in image tool to draw a game's art in bulk and keep it consistent. A coding agent (Claude Code, or Codex itself) reads `SKILL.md`, writes a style pack and a manifest, runs the batches, checks the results and stops at a few gates where a person decides.

The core idea fits in one line: **in a set of assets, what stays fixed and what changes.** Every reference picture says "take these things from that picture, change the rest". The manifest writes both down, and prompts, staleness, checks and redraws all come from it.

## What it does

- **Find a style.** It can search for references and download them with an honest client. `describe` reverses a style pack from them. `explore` draws every look × subject and `matrix` lays the results out as a comparison grid. `narrow` turns the chosen row into a style pack.
- **Fill a game.** `run` makes one `codex exec` per picture. It runs in parallel, resumes after an interruption, can wait out the usage limit overnight, and never retries a blocked picture. `status` lists stale pictures and `run --stale 1` redraws them.
- **Check.**
  - `lint` catches manifest mistakes.
  - `check` checks aspect, transparency and seams.
  - `sheet` makes contact sheets.
  - `scene` shows the pictures in a game-resolution preview.
  - `serve` opens the asset library in a local web page, where a person can keep, reject with a reason, or accept.
- **Make it game-ready.**
  - `bake`: game size, palette, alpha cut, seamless tiles, colour bled under transparency.
  - Frame sequences: aligned by ink overlap and pinned where still, with sprite sheet, gif and onion skin.
  - `motion`: bobbing and recolours drawn in code.
  - `export`: a TexturePacker-JSON atlas (PixiJS, Phaser, importers elsewhere), and Godot `.tres` if asked.
- **3D to 2D.** `turn` renders a glb with Blender into 4 or 8 directions with walk cycles, all in one camera and one light, and the renders feed the same bake and export.

## Requirements

- [Codex CLI](https://github.com/openai/codex), logged in. It does all the drawing.
- Python 3 and [uv](https://docs.astral.sh/uv/). Commands that touch pixels run as `uv run --with pillow prax.py …`.
- Optional: Blender (`blender` on `PATH` or `BLENDER=`) for `turn`.

## Install

Link the skill folder where your agent looks for skills:

```sh
ln -s "$PWD/skill/praxinoscope" ~/.claude/skills/praxinoscope   # Claude Code
ln -s "$PWD/skill/praxinoscope" ~/.agents/skills/praxinoscope   # Codex
```

Then ask for art in plain words, for example "I'm making a small top-down pixel survival game; draw a first batch: the hero's walk, two enemies and a floor tile, and export it for Godot." The agent picks the skill up by itself.

Inside Codex's `workspace-write` sandbox, Codex draws in its own session and files each picture with `prax take`. A nested `run` and `serve` need the person's own terminal. `SKILL.md` ("If you are Codex") explains the details.

## A project on disk

```
style.md        style pack: ## style, ## kind: X (with spec:/bake: lines), ## look: X
assets.json     manifest: id, kind, subject, refs [{from, role, keep, change, same}], seq, ms
anchors/ refs/  reference pictures (refs/sources.tsv records where each came from)
out/            what the model drew, with out/<id>.json holding its exact prompt
baked/ export/  game-size pictures, sequences and atlases
log.tsv review.tsv _rejected/   calls, verdicts, rejected pictures with the reason in the name
```

## Layout of this repo

- `skill/praxinoscope/`: the product. `SKILL.md` plus `scripts/`: `prax.py`, the `serve` page, the Blender script and `test_prax.py`.
- `test/`: fixture projects the skill was tested on. Images are not committed.
- `review/`: cold-start records, with fresh agents using only `SKILL.md`, and the 3D research.
- `DESIGN.md`, `REPORT.md`: working notes (Chinese).

Self-check, with no Codex calls:

```sh
cd skill/praxinoscope/scripts && uv run --with pillow test_prax.py
```
