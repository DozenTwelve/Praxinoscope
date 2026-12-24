# If you are Codex

Everything in SKILL.md holds when Codex itself is the agent; only drawing and the sandbox differ. Never edit `prax.py` or write a script to get around it: if a command fails, tell the person what failed.

- Install: link this folder as `~/.agents/skills/praxinoscope` (Codex also reads `$CODEX_HOME/skills`).
- When the project's `## style` names another backend ([backends.md](backends.md)), that one draws: use `run`, not `take` (in the sandbox it needs network; otherwise the person runs it in their terminal). The rest of this list is for drawing with Codex.
- Draw in your own session, one entry at a time, in manifest order (an entry waits until the entries it references are drawn):
  1. `python3 prax.py take PROJECT ID` prints the exact prompt `run` would send and which file is `ref1.png`, `ref2.png` …
  2. Look at those reference pictures, then draw from that prompt with your built-in image tool.
  3. `python3 prax.py take PROJECT ID PICTURE` files the picture (it lands in `$CODEX_HOME/generated_images/<thread>/`) as `out/ID.png` with its json, so `status`, `stale`, `check`, `bake` and `serve` treat it like any other. A redraw (rejected or stale) is the same three steps; `take` moves a picture the id still has, with its json, to `_rejected/ID.replaced.*`. To have the reason in the name, move both files there yourself first, never over an earlier one.
- In the `workspace-write` sandbox (no network, nothing written outside the project):
  - With Codex drawing, `run` fails at once: its nested `codex exec` cannot write `$CODEX_HOME`. It works only with full access; for an overnight batch, ask the person to run it in their own terminal.
  - `uv run --with pillow` cannot fetch Pillow or write uv's cache. Ask the person to start Codex with `--add-dir "$(uv cache dir)"` (enough once Pillow is cached) or to allow network.
  - `serve` cannot open a port. Give the person the command to run in their terminal, and show the sheets meanwhile.
- `describe` starts a nested `codex exec` too: look at the pictures yourself and write the description.
- At a gate, end your turn with the question; the person answers in the next turn (`codex exec resume` when non-interactive).
