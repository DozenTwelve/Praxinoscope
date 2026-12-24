# Drawing with something other than Codex

`run` draws through one of four backends. Everything around it (manifest, references, stale, check, bake, serve, export) is the same for all of them.

**`openrouter` and `openai` have so far been tested only against a fake local server, not with a real model: tell the person so, and ask them to report how it went in a [GitHub issue](https://github.com/DozenTwelve/Praxinoscope/issues).** `fal` was tested live on 2026-12-17: 5 pictures with `fal-ai/flux-2/klein/4b` and its `/edit`, $0.04; and on 2026-12-21: 4 cut-out ones, $0.025.

| Backend | What it is | Needs in the environment | Cost |
|---|---|---|---|
| `codex` (default) | Codex CLI's built-in image tool | `codex` logged in | the ChatGPT plan's quota |
| `openrouter` | some 70 image models (Gemini, GPT Image, Flux, Seedream, Qwen …) behind one API | `OPENROUTER_API_KEY` | per picture, from OpenRouter credit |
| `fal` | image models on fal.ai, one or two endpoints per project | `FAL_KEY` (the same as for `lift`) | per picture or megapixel, from fal credit |
| `openai` | any server with the OpenAI images API, such as a self-hosted vLLM-Omni | `PRAX_IMAGE_URL` (`http://localhost:8000/v1`), `PRAX_IMAGE_KEY` if it wants a key | the server's |

**This skill's lessons were learned on Codex only.** Models differ a lot in how well they follow references: one person gave Flux Klein the same pictures and got far worse results. So with a new model, once the money is agreed (below), draw one pilot batch, with at least one entry that keeps something from another picture, and show it to the person before a large run.

## Ask before the first paid picture

Drawing "a few to try" without asking is for Codex only, which uses the person's own quota. With a backend that charges per picture (OpenRouter, fal, a paid server), before the first `run` say how many pictures, which model and about what they cost together (the model's page has the price; say so when you cannot find it), and wait for a yes. If the person already gave a budget that covers it, go ahead. Redraws and explorations come out of the same budget: keep count, and ask again before going over it.

## Choosing

A project's choice is a `spec:` line under `## style` in `style.md`, one backend and model for the whole project:

```markdown
## style
spec: {"backend": "openrouter", "model": "google/gemini-nano-banana-3"}
The style paragraph …
```

For one run only: `prax.py run PROJECT --backend openrouter --model google/gemini-nano-banana-3 --only a,b`. The next `run` without them goes back to the project's choice, or Codex: once a model is chosen, write the `spec:` line first. To compare models, copy the project into a new folder per model without `out/`, `baked/` and `log.tsv` (keep `anchors/`, `refs/` and whatever else a `from` points at), `run` each with `--only` a few entries, and put the results in one `sheet` (it takes full paths to pictures too).

Changing the backend or the model makes nothing stale: what is drawn stays, only new pictures and redraws come from the new model. A family drawn by two models may not look like one batch; look at a sheet. `run` never changes to another backend by itself: when the chosen one is not ready, it stops and says what is missing.

Addresses and keys are read only from the environment, never from project files, so a project from someone else cannot send your key anywhere. Nor can it have your other pictures uploaded: with any backend but Codex, `run` stops before drawing when a reference lies outside the project folder, also through a symlink. The person exports them in their shell profile; never ask for a key in the chat or write one into a file. Behind a proxy, export `HTTPS_PROXY`: `run` (except with Codex) and `lift` don't read `~/.curlrc`.

## OpenRouter

1. The person makes a key at https://openrouter.ai/settings/keys, adds credit, and exports `OPENROUTER_API_KEY`.
2. Choose a model. The list is public; this prints the models that take reference pictures, how many, and whether they draw a transparent background themselves (`run` cuts it out for the others):

```sh
curl -s https://openrouter.ai/api/v1/images/models | python3 -c 'import json, sys
for m in json.load(sys.stdin)["data"]:
    p = m["supported_parameters"]
    if "input_references" in p: print(m["id"], p["input_references"].get("max", "?"), "transparent" if "transparent" in p.get("background", {}).get("values", []) else "-")'
```

3. `uv run --with pillow prax.py run PROJECT --only …`. Many models answer in JPEG or don't say, and `out/` holds only PNG, so `run` wants Pillow for them (a self-hosted server doesn't say either).

Prompts and reference pictures go to OpenRouter and the model's provider.

## fal

The person makes a key at https://fal.ai/dashboard/keys, adds credit, and exports `FAL_KEY`. On fal most models are two endpoints, one that draws from text alone and one that takes reference pictures, so a project names both:

```markdown
spec: {"backend": "fal", "model": "fal-ai/flux-2/klein/4b", "edit": "fal-ai/flux-2/klein/4b/edit"}
```

`model` draws the entries without references, `edit` those with them (for one run: `--model … --edit …`). Leave one out when the project has no such entries, or when `model` takes references itself. Endpoints: https://fal.ai/models; `https://fal.ai/models/<endpoint>/llms.txt` gives fields and price. `run` prints the price before drawing when fal gives one, and works out each picture's cost from the units fal says it billed; when either is missing, no cost is recorded, so look at fal's billing page.

How Klein 4B, a small and cheap model, followed the references in that test: in two copies of a character it kept the face, coat, boots, proportions and place almost line for line and changed only the pose, and the two-reference picture took the lantern over correctly. But it raised the left arm where the prompt said the right, gave the lantern picture a third hand, and a style reference without `keep` leaked its content (the lantern's round orange glass turned up on a teapot, which also got a second spout instead of a handle). Five pictures prove the pipeline, not the model.

Prompts and reference pictures go to fal, and the drawn picture gets a public, hard-to-guess link there.

## A self-hosted server

Start the server, export `PRAX_IMAGE_URL` with the `/v1`, write `spec: {"backend": "openai"}` under `## style` (with `"model"` when the server has several), then `run`. An entry with references goes to `/images/edits`, one without to `/images/generations`; a model that only edits or only generates fails on the other kind. Made for servers like vLLM-Omni, which take any size and repeated `image` fields; OpenAI's own API is untested (its models are on OpenRouter). With one model on the server, `model` can be left out. One GPU draws one picture at a time: use `--par 1`, since a request gets 20 minutes, waiting in line included.

## What differs between models

- **References**: some take none, some need one, some take only a few. OpenRouter and fal say so, and `run` checks every entry it is about to draw first; a pilot says nothing about the others. A self-hosted server does not say.
- **Transparency**: for a kind with `"alpha": true`, `run` asks for a transparent background when the model has one. Most have none: they draw one flat key colour behind the subject instead, and `run` cuts it out (needs Pillow). How, what it does badly, and `key` to cut again for free: [files.md](files.md#a-background-cut-out). A self-hosted server does not say: it is asked for transparency, unless the kind's `spec` names a `"key"` colour.
- **Format**: `ar` is sent as the model's nearest aspect ratio (or a size of about one megapixel, to a self-hosted server and the fal models that take one), with a warning when the nearest is too far off for `check`. State the format in the kind's words all the same. When you change `ar` or `alpha` later, change the kind's words too: that is what marks the old pictures stale.
- **The prompt**: the same text, without the sentences meant for Codex.

## Costs and failures

`out/<id>.json` and `log.tsv` record backend, model and, when the server reports it, the cost; `run` ends with the total (none: no cost was reported, not that it was free). Read the pilot's cost, check that the last line counts every picture (an unreported cost is not in the total), multiply, and tell the person before the bulk run.

In `log.tsv`, besides `ok`, `FAIL` (not charged; tried twice in all) and `BLOCKED` (moderation, not retried):

- `LIMIT`: too many requests, or the server is busy. The batch stops; with `--wait` it waits and goes on, up to 6 hours with nothing drawn. Edits to `style.md` and `assets.json` meanwhile count from the next `run`; don't change reference pictures during a batch.
- `STOP`: the key was refused, or the credit or the key's limit is used up. The batch stops at once, also under `--wait`, and says what to do. It can have been charged too (a refusal with a cost, a picture that could not be filed).
- `UNSURE`: the request timed out or was cut off, the server failed in a way its documentation does not call free (for a self-hosted server any 5xx but 503 and 529), or what came back could not be filed (it is then kept in `_rejected/`, if the disk lets it). This run does not send it again, but the next `run` would.

**An entry that `run` names under "may have been charged", `UNSURE` or `STOP`, is sent again only when the person says so.** Look for its picture in `_rejected/` first (`<id>.unfiled-…`); the account's activity page or the server's log shows whether it was charged. Until they answer, run the others with `--only`.

Three failures (`FAIL` or `UNSURE`) in a row stop the batch: find out why from `log.tsv` before running anything again.

## Without Codex

`describe` needs Codex. An agent that can see pictures looks at the references and writes the description itself. `take` is only for Codex drawing in its own session.
