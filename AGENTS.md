# Praxinoscope: rules for working in this repo

## What is the product

- **The skill is the product**: `skill/praxinoscope/` (`SKILL.md`, `references/`, `scripts/`). Not a game, not the art.
- `test/` holds fixture projects the skill was tested on. They exist to test the skill; don't polish them, and don't edit their original files.
- `prax-tests/` (git-ignored, no other copy) holds the cold-start, Reddit and fal test projects; `showcase/` rebuilds its pictures from them. Run a new cold start in an empty folder outside this repo, or the agent reads this file, then move it here.
- `review/` holds cold-start records (fresh agents using only `SKILL.md`) and research notes.
- Every feature should name the test that needed it.

## Languages

- English: `SKILL.md`, `references/*.md`, `README.md`, `AGENTS.md`, `CHANGELOG.md`, code and comments.
- Chinese: `DESIGN.md` (design notes and decisions) and `REPORT.md`.

## Writing the skill

- `SKILL.md` keeps the core: entry point, the four gates, the two kinds of consistency, keep/change, the minimum style pack and manifest, the command list, what to do after each batch. Body ≤ ~3000 tokens, description ≤ 400 characters, no `: ` in the description.
- Everything else goes in `references/*.md`, each linked from the routing table at the top of `SKILL.md` with when to read it.
- What goes where: a person's "no" about one game's taste goes into that project's `style.md`, never into the skill. The skill only takes Codex's habits and prompt-writing tricks that would hold for any game.
- Agents run `prax.py`, they don't read it: every command and option must be in the usage it prints with no arguments.
- Moving text between files must not change what it says.

## Checks (none call Codex, fal or Blender)

```sh
(cd skill/praxinoscope/scripts && uv run --with pillow test_prax.py)   # self-check
python3 tools/validate_skill.py      # frontmatter, budgets, links, every prax.py command named exists and is in the usage
python3 tools/trigger_check.py       # prompts that should and should not trigger the skill
claude plugin validate .             # plugin and marketplace manifests (needs the claude CLI)
```

CI (`.github/workflows/ci.yml`) runs the first three and the install script.

## Versions

A release bumps `version` in `.claude-plugin/plugin.json`, `metadata.version` in `SKILL.md` (the validator checks they match) and adds a `CHANGELOG.md` entry.

## Never commit

- Pictures and models (`*.png`, `*.jpg`, `*.gif`, `*.webp`, `*.glb`): `.gitignore` keeps them local. Code and docs only.
- Keys: `FAL_KEY` lives only in the environment.
