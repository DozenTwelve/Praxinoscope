# Contributing

Praxinoscope is an agent skill: [`skill/praxinoscope/SKILL.md`](skill/praxinoscope/SKILL.md), its `references/` and `scripts/prax.py`. Most of what improves it comes from people using it on their own games and telling us where it went wrong. The rules for working in this repo are in [AGENTS.md](AGENTS.md); read it before a pull request. This page only says how to take part.

## Reporting

Open an issue and pick a form:

- **Bug**: `prax.py` crashed, printed something wrong, or the skill told the agent to do something that cannot work. Include the command, its output and your OS.
- **Art result**: the skill drew or managed something badly. Say what game, what was asked, what came out, and at which gate it went wrong; attach a contact sheet (`prax.py sheet`). These reports are the main way the skill gets better.
- **Feature request**: what you tried to do and could not.

Security problems go through [SECURITY.md](SECURITY.md), not issues.

## Proposing a change

1. Open an issue first for anything bigger than a typo, so we can agree on where the change belongs.
2. Every feature names the test that needed it: a fixture project in `test/`, a cold start in `review/`, or the game and request in your issue. A change nobody needed yet is left out.
3. A person's taste about one game goes into that game's `style.md`, not into the skill. The skill only takes what would hold for any game.
4. Keep `SKILL.md` within its budget; details go in `references/*.md`, linked from the routing table at the top of `SKILL.md`.
5. Run the checks (none call Codex, fal or Blender):

   ```sh
   (cd skill/praxinoscope/scripts && uv run --with pillow test_prax.py)
   python3 tools/validate_skill.py
   python3 tools/trigger_check.py
   claude plugin validate .
   ```

6. Add a line under `## [Unreleased]` in [CHANGELOG.md](CHANGELOG.md).

## What never goes in a commit

- Pictures and models (`*.png`, `*.jpg`, `*.gif`, `*.webp`, `*.glb`); `.gitignore` keeps them out. The only exception is `showcase/img/`.
- Keys. `FAL_KEY` lives only in your environment.

## Languages

English for `SKILL.md`, `references/`, `README.md`, code and comments. `DESIGN.md` and `REPORT.md` are working notes in Chinese. Issues and pull requests can be in English or Chinese.

## Conduct

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).
