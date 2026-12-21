# ![Praxinoscope: From Concept to Asset. An engraving of Reynaud's praxinoscope, its strip of a walking figure turning from pencil sketches into a finished game sprite.](showcase/img/banner.webp)

[![CI](https://github.com/DozenTwelve/Praxinoscope/actions/workflows/ci.yml/badge.svg)](https://github.com/DozenTwelve/Praxinoscope/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FDozenTwelve%2FPraxinoscope%2Fmain%2F.claude-plugin%2Fplugin.json&query=%24.version&label=version&color=blue)](CHANGELOG.md)
[![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-D97757)](#install)
[![Works with Codex](https://img.shields.io/badge/works_with-Codex-10A37F)](#install)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)](skill/praxinoscope/scripts/prax.py)
[![GitHub stars](https://img.shields.io/github/stars/DozenTwelve/Praxinoscope?style=flat&color=yellow)](https://github.com/DozenTwelve/Praxinoscope/stargazers)

An agent skill that draws a game's art in bulk and keeps it consistent and managed. Codex's built-in image tool draws by default; an image model on [OpenRouter](https://openrouter.ai), on [fal](https://fal.ai) or on your own server can draw instead.

![one cold start: seven looks explored, one style chosen, the game scene](showcase/img/hero.webp)

*A new agent with only `SKILL.md`, on "an octopus repairing books in an undersea library": seven looks for four subjects, one style chosen and narrowed, baked into the game at 1920×1080.*

## Why

Codex comes with a built-in image tool, and most people's image quota goes unused. Drawing one good picture is easy. A game needs hundreds of pictures, with the same character in every pose and one palette and camera throughout, and you need to know which pictures went stale after a change. That part is hard, and it is what this skill does.

A coding agent (Claude Code, or Codex itself) reads `SKILL.md`, writes a style pack and a manifest, runs the batches, checks the results and stops at a few gates where a person decides. The core idea fits in one line: **in a set of assets, what stays fixed and what changes.** Every reference says what to take from it and what to change. The manifest writes both down, and prompts, staleness, checks and redraws all come from it.

## Install

**Claude Code, as a plugin**

```
/plugin marketplace add DozenTwelve/Praxinoscope
/plugin install praxinoscope@praxinoscope
```

**Claude Code and Codex, from a checkout**

```sh
git clone https://github.com/DozenTwelve/Praxinoscope
./Praxinoscope/install/install.sh      # links into ~/.claude/skills and ~/.agents/skills
```

`--copy` copies instead of linking; `--uninstall` removes both. It needs something that draws (the [Codex CLI](https://github.com/openai/codex), logged in, unless you choose [another model](#which-models-can-draw)) and [uv](https://docs.astral.sh/uv/) (more under [Requirements](#requirements)).

**To update:** as a plugin, run `claude plugin marketplace update praxinoscope`, then `claude plugin update praxinoscope@praxinoscope` in a terminal, and restart Claude Code. From a checkout, `git pull` in it; with `--copy`, run `install.sh --copy` again too.

Then ask for art in plain words, for example "I'm making a small top-down pixel survival game; draw a first batch: the hero's walk, two enemies and a floor tile, and export it for Godot." The agent picks up the skill by itself.

## Which models can draw

| Backend | Set up | You pay with |
|---|---|---|
| Codex (default) | the Codex CLI, logged in | your ChatGPT plan's quota |
| OpenRouter | `OPENROUTER_API_KEY` in your environment, and a model name | OpenRouter credit, per picture |
| fal | `FAL_KEY` in your environment, and the endpoint names | fal credit, per picture or megapixel |
| Any server with the OpenAI images API, such as a self-hosted [vLLM-Omni](https://docs.vllm.ai/projects/vllm-omni/) | `PRAX_IMAGE_URL`, for example `http://localhost:8000/v1` | your own GPU |

**I have Claude and Gemini, will this work?** Yes. Claude Code is the agent that runs the skill, and a Gemini image model draws through OpenRouter. Put this under `## style` in the project's `style.md`, or just tell Claude you want it:

```
spec: {"backend": "openrouter", "model": "google/gemini-nano-banana-3"}
```

A Gemini app subscription is not used. OpenRouter is a separate account: you need a key with credit on it, and you pay for each picture.

The skill was tested, and its pictures below drawn, with Codex (exceptions are marked). Other models follow reference pictures better or worse, and many cannot draw a transparent background (`run` has them draw a key colour and cuts it out), so draw a small pilot batch before a large run. The OpenRouter and self-hosted backends have so far been tested only against a fake local server, not with a real model; if you try one, please say how it went in a [GitHub issue](https://github.com/DozenTwelve/Praxinoscope/issues). fal was tested live with `fal-ai/flux-2/klein/4b`: five pictures on 2026-12-17, and four with the background cut out on 2026-12-21. Details: [backends.md](skill/praxinoscope/references/backends.md).

## What it does

All pictures below came out of the experiments that built the skill. Codex drew them unless the text says otherwise, and the labels are the asset ids and file names the skill wrote. [More pictures](showcase/README.md).

### 1. Explore looks

`explore` draws every look in the style pack against the same few subjects, and `matrix` lays out the results as a grid. `narrow` turns the chosen row into a style pack. This grid is for a late-night subway game: 8 looks × 4 subjects in one batch.

<img src="showcase/img/explore-subway.webp" width="460" alt="8 looks × 4 subjects for a subway game">

### 2. Keep what must stay, change the rest

Each manifest entry names its reference and says what to `keep` ("the whole sprite line for line") and what to `change` ("only the face: sad"). With `"same": "silhouette"`, `check` measures that the outline did not move. Six characters, each a base sprite followed by its expressions:

![six characters and their expressions](showcase/img/doomer-cast.webp)

### 3. Every "no" becomes a rule

A rejected picture moves to `_rejected/<id>.<reason>.png`, and the reason becomes a rule in a new version of the style pack. When a reference changes, `status` lists the pictures that depended on it and `run --stale 1` redraws them. These portraits were learned from Disco Elysium's painting style; the person's reference pictures are not shown. Left to right: `too-realistic` (v1), `onehue` (v4), `stale` (v5 changed the portraits), and the one now in the game.

![portrait versions: too-realistic, onehue, stale, final](showcase/img/rejected-cards.webp)

### 4. A style from references

The agent can search for references; `prax ref` downloads them with an honest client and records where each one came from, and `describe` writes a style pack from them. Top: public-domain plates from Ernst Haeckel's *Kunstformen der Natur* (1904). Bottom: insects and towers for a tower-defence game, drawn in that style.

![Haeckel plates on top, the game's insects and towers below](showcase/img/haeckel.webp)

Plates via Wikimedia Commons / Biodiversity Heritage Library: [56](https://commons.wikimedia.org/wiki/File:Kunstformen_der_Natur_(Tafel_56)_BHL47388257.jpg), [17](https://commons.wikimedia.org/wiki/File:Kunstformen_der_Natur_(Tafel_17)_BHL47388053.jpg), [64](https://commons.wikimedia.org/wiki/File:Kunstformen_der_Natur_(Tafel_64)_BHL47388303.jpg), [85](https://commons.wikimedia.org/wiki/File:Kunstformen_der_Natur_(Tafel_85)_BHL47388417.jpg).

### 5. Fill a set

`run` makes one `codex exec` (or one API request) per picture. It runs in parallel, resumes after an interruption, waits out the usage limit overnight and never retries a blocked picture. Two approved pilots became the style reference for these 36 Shan Hai Jing cards, and all 36 came out right on the first try.

![36 Shan Hai Jing cards](showcase/img/shanhai-all.webp)

### 6. Make it game-ready

`bake` crops each picture to its subject, scales it to game size, presses it to the pack's palette, cuts alpha and makes tiles seamless. Frame sequences are aligned by ink overlap and pinned where still, with a sprite sheet, gif and onion skin. `motion` draws bobbing and recolours in code. `export` writes a TexturePacker-JSON atlas (PixiJS, Phaser, importers elsewhere), plus Godot `.tres` if asked. In each pair, the drawing is on the left and the baked sprite on the right:

![drawings and their baked sprites](showcase/img/neon-bake.webp)

### 7. 3D to 2D

`lift` sends a drawing to fal.ai and gets a glb back (about $0.30 each). `turn` renders it with Blender in 8 directions, with walk cycles, one camera and one light. Top: a drawing made for lifting, with flat light and no shadows. Bottom: the counter-example. The attendant's painted shadows were baked into the texture as colour.

![drawings and their models turning](showcase/img/lift.webp)

### 8. Review in the browser

`serve` opens the asset library in a local page, grouped by kind, with stale and unreviewed filters, the picture at game size, and lint warnings at the top. A person keeps a picture or rejects it with a reason, and the reason feeds step 3. From the command line, `lint` catches manifest mistakes, `check` checks aspect, transparency and seams, `sheet` makes contact sheets and `scene` shows a game-resolution preview.

![the serve page on the neon project](showcase/img/serve.webp)

### 9. Tested on new agents

Four times, a new session in an empty folder got one sentence about a game and nothing about the skill. All four picked up the skill on their own. The picture at the top is the third session; the [records](review/coldstart.md) list what each one did and what was fixed after it.

## Where it comes from

| | |
|---|---|
| [![Dark Pattern](showcase/img/game-darkpattern.webp)](https://darkpattern.diamonddoge.org/) | [![Road's End](showcase/img/game-roads-end.webp)](https://re.diamonddoge.org/) |
| **Dark Pattern**: poker-hand combat and loot rerolls in the browser, in a woodcut look. [Play](https://darkpattern.diamonddoge.org/) · [itch.io](https://dozentwelve.itch.io/dark-pattern) | **Road's End**: a short survival-horror demo, a snowy road at night with one flashlight. [Play](https://re.diamonddoge.org/) · [itch.io](https://dozentwelve.itch.io/roads-end) |

The skill grew out of making the art for these two games. Dark Pattern's art was drawn mostly by `gpt-image-2.5-flare` through OpenRouter, about 360 image calls at 1–2 cents each, and a few pictures came from Codex. It kept one manifest of every asset, one style text in front of every prompt, rejects with the reason, and a cost ledger. Codex drew Road's End's props, trees, cars and ground. Praxinoscope is that practice written down for Codex.

## Numbers

- 325 Codex drawings across all the test projects' logs, with a median of 64 seconds and 110k input tokens each. Most of those tokens were cached: 23.4M of 27.3M in the first overnight run.
- That night, 168 `codex exec` calls in a row all succeeded, up to 8 in parallel.
- Cold starts: 8, 18, 51 and 9 drawings, in 1, 4, 5 and 3 rounds. One of the four was Codex itself as the agent, filing its pictures with `prax take` ([record](review/formb.md)).

## Requirements

- Something that draws: the [Codex CLI](https://github.com/openai/codex), logged in (the default), an OpenRouter or fal key, or a server with the OpenAI images API ([which models can draw](#which-models-can-draw)).
- Python 3 and [uv](https://docs.astral.sh/uv/). With any other backend, also `curl`. Commands that touch pixels run as `uv run --with pillow prax.py …`.
- Optional: Blender (`blender` on `PATH` or `BLENDER=`) for `turn`, and a fal.ai key in `FAL_KEY` for `lift` (the same key draws with the `fal` backend).

Inside Codex's `workspace-write` sandbox, Codex draws in its own session and files each picture with `prax take`. A nested `run` and `serve` need the person's own terminal. `skill/praxinoscope/references/codex.md` explains the details.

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

- `skill/praxinoscope/`: the product. `SKILL.md` (the core), `references/` (details it points to), and `scripts/`: `prax.py`, the `serve` page, the Blender script and `test_prax.py`.
- `tools/`: `validate_skill.py` and `trigger_check.py`, checks on the skill itself.
- `.claude-plugin/`, `install/`: the plugin and marketplace manifests, and the install script.
- `test/`: fixture projects the skill was tested on. Images are not committed.
- `showcase/`: the pictures on this page and a few more, with `build.py`, which rebuilds them from the experiment folders. These are the only committed images.
- `review/`: cold-start records, with fresh agents using only `SKILL.md`, and the 3D research.
- `AGENTS.md`: rules for working in this repo. `CHANGELOG.md`.
- `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `ACCESSIBILITY.md`, `.github/`: how to report and propose changes, issue forms, the pull request template and CI.
- `DESIGN.md`, `REPORT.md`: working notes (Chinese).

Checks, with no Codex, fal or Blender calls (CI runs them too):

```sh
(cd skill/praxinoscope/scripts && uv run --with pillow test_prax.py)
python3 tools/validate_skill.py
python3 tools/trigger_check.py
```

The skill's layout, checks and install script follow [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills) (MIT).

## License

[MIT](LICENSE).
