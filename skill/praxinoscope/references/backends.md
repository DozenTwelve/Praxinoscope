# Drawing with something other than Codex

`run` draws through one of four backends. The rest (manifest, references, stale, check, bake, serve, export) is the same for all.

**`openai` has been tested only against a fake local server: tell the person so, and ask them to report in a [GitHub issue](https://github.com/DozenTwelve/Praxinoscope/issues).** Tested live: `fal` with Flux 2 Klein 4B (9 pictures, about $0.007 each); `openrouter`, 4 each, with Gemini Nano Banana 3 ($0.043 each), GPT Image 2.6 Sunburst at `low` ($0.036) and Klein 4B ($0.015).

| Backend | What it is | Needs in the environment | Cost |
|---|---|---|---|
| `codex` (default) | Codex CLI's built-in image tool | `codex` logged in | the ChatGPT plan's quota |
| `openrouter` | some 70 image models (Gemini, GPT Image, Flux, Seedream, Qwen …) behind one API | `OPENROUTER_API_KEY` | per picture, from OpenRouter credit |
| `fal` | image models on fal.ai, one or two endpoints per project | `FAL_KEY` (the same as for `lift`) | per picture or megapixel, from fal credit |
| `openai` | any server with the OpenAI images API, such as a self-hosted vLLM-Omni | `PRAX_IMAGE_URL` (`http://localhost:8000/v1`), `PRAX_IMAGE_KEY` if it wants a key | the server's |

**This skill's lessons were learned on Codex only.** Models follow references very differently: with the same pictures, one person got far worse results from Flux Klein. So with a new model, once the money is agreed (below), draw one pilot batch, with at least one entry that keeps something from another picture, and show it to the person before a large run.

## Ask before the first paid picture

Drawing "a few to try" without asking is for Codex only, which uses the person's own quota. With a backend that charges per picture (OpenRouter, fal, a paid server), before the first `run` say how many pictures, which model and about what they cost together (see the model's page; say so when you cannot find it), and wait for a yes. If a budget they gave covers it, go ahead. Redraws and explorations come out of it too: keep count, and ask again before going over it.

## Choosing

A project's choice is a `spec:` line under `## style` in `style.md`, one backend and model for the whole project:

```markdown
## style
spec: {"backend": "openrouter", "model": "google/gemini-nano-banana-3"}
The style paragraph …
```

For one run only: `prax.py run PROJECT --backend openrouter --model google/gemini-nano-banana-3 --only a,b`. The next `run` without them goes back to the project's choice, or Codex: once a model is chosen, write the `spec:` line first. To compare models, copy the project once per model without `out/`, `baked/` and `log.tsv` (keep `anchors/`, `refs/` and all else a `from` points at), `run` each with `--only` a few entries, and put the results in one `sheet` (full paths work too).

Changing the backend, model or quality makes nothing stale: what is drawn stays, only new pictures and redraws come from the new model. A family drawn by two models may not look like one batch; look at a sheet. `run` never changes the backend by itself: when the chosen one is not ready, it stops and says what is missing.

Addresses and keys are read only from the environment, never from project files, so someone else's project cannot send your key anywhere. Nor can it upload your other pictures: except with Codex, `run` stops before drawing when a reference lies outside the project folder, also through a symlink. The person exports them in their shell profile; never ask for a key in the chat or write one into a file. Behind a proxy, export `HTTPS_PROXY`: `run` (except with Codex) and `lift` don't read `~/.curlrc`.

## OpenRouter

1. The person makes a key at https://openrouter.ai/settings/keys, adds credit, and exports `OPENROUTER_API_KEY`.
2. Choose a model. This prints, from the public list, those that take reference pictures, how many, and whether they draw a transparent background (`run` cuts it out for the others):

```sh
curl -s https://openrouter.ai/api/v1/images/models | python3 -c 'import json, sys
for m in json.load(sys.stdin)["data"]:
    p = m["supported_parameters"]
    if "input_references" in p: print(m["id"], p["input_references"].get("max", "?"), "transparent" if "transparent" in p.get("background", {}).get("values", []) else "-")'
```

3. `uv run --with pillow prax.py run PROJECT --only …`. Many models answer in JPEG or, like a self-hosted server, don't say; `out/` holds only PNG, so `run` wants Pillow for them.

Prompts and references go to OpenRouter and the model's provider.

## fal

The person makes a key at https://fal.ai/dashboard/keys, adds credit, and exports `FAL_KEY`. Most models there are two endpoints, one for text alone and one for reference pictures, so a project names both:

```markdown
spec: {"backend": "fal", "model": "fal-ai/flux-2/klein/4b", "edit": "fal-ai/flux-2/klein/4b/edit"}
```

`model` draws the entries without references, `edit` those with them (for one run: `--model … --edit …`). Leave one out when there are no such entries, or when `model` takes references itself. Endpoints: https://fal.ai/models; `https://fal.ai/models/<endpoint>/llms.txt` gives fields and price. `run` prints the price before drawing when fal gives one, and works out each picture's cost from the units fal billed; if either is missing, no cost is recorded: look at fal's billing page.

In that test Klein 4B, small and cheap, changed only the pose in two copies of a character (face, coat, boots, proportions and place stayed almost line for line) and took a lantern over from a second reference. But it raised the left arm, not the right as asked, drew a third hand, and a style reference without `keep` leaked (the lantern's round orange glass on a teapot, with a second spout instead of a handle). Five pictures prove the pipeline, not the model.

Prompts and references go to fal, and the drawn picture gets a public, hard-to-guess link there.

## A self-hosted server

Start the server, export `PRAX_IMAGE_URL` with the `/v1`, write `spec: {"backend": "openai"}` under `## style` (with `"model"` when the server has several), then `run`. An entry with references goes to `/images/edits`, one without to `/images/generations`; a model that only edits or only generates fails on the other kind. Made for servers like vLLM-Omni, which take any size and repeated `image` fields; OpenAI's own API is untested (its models are on OpenRouter). One GPU draws one picture at a time: use `--par 1`; a request gets 20 minutes, waiting in line included.

## What differs between models

- **References**: some take none, some need one, some take only a few. OpenRouter and fal say so, and `run` first checks every entry it will draw; a pilot says nothing about the others. A self-hosted server does not say.
- **Transparency**: for a kind with `"alpha": true`, `run` asks for a transparent background when the model has one. Most have none: they draw a flat key colour behind the subject, and `run` cuts it out (needs Pillow). How, what it does badly, and `key` to cut again for free: [files.md](files.md#a-background-cut-out). A self-hosted server does not say: it is asked for transparency, unless the kind's `spec` names a `"key"` colour.
- **Quality**: some models take one, and where output tokens are billed (OpenAI's) the price depends on it. Start with `low`, look, and go up only when the pictures need it: `"quality": "low"` in the `spec:` line (goes only with the project's own backend and model), or `--quality low` for one run. Without it none is sent, and `run` lists the values. One the model does not take stops `run` before paying; a self-hosted server gets it unchecked; Codex takes none.
- **Format**: `ar` is sent as the model's nearest aspect ratio (or a size of about one megapixel, to a self-hosted server and the fal models that take one), with a warning when the nearest is too far off for `check`. State the format in the kind's words all the same. If you change `ar` or `alpha` later, change the kind's words too: that marks the old pictures stale.
- **The prompt**: the same text, without the sentences meant for Codex.

## Costs and failures

`out/<id>.json` and `log.tsv` record backend, model, the quality sent and, when the server reports it, the cost; `run` ends with the total (none: no cost was reported, not that it was free). Read the pilot's cost, check that the last line counts every picture (an unreported cost is not in it), multiply, and tell the person before the bulk run.

In `log.tsv`, besides `ok`, `FAIL` (not charged; tried twice in all) and `BLOCKED` (moderation, not retried):

- `LIMIT`: too many requests, or the server is busy. The batch stops; with `--wait` it waits and goes on, up to 6 hours with nothing drawn. Edits to `style.md` and `assets.json` meanwhile count from the next `run`; don't change reference pictures during a batch.
- `STOP`: the key was refused, or the credit or the key's limit is used up. The batch stops at once, also under `--wait`, and says what to do. It may have been charged too (a refusal with a cost, a picture that could not be filed).
- `UNSURE`: the request timed out or was cut off, the server failed in a way its documentation does not call free (for a self-hosted server any 5xx but 503 and 529), or what came back could not be filed (it is then kept in `_rejected/`, if the disk lets it). This run does not send it again, but the next `run` would.

**An entry that `run` names under "may have been charged", `UNSURE` or `STOP`, is sent again only when the person says so.** Look for its picture in `_rejected/` first (`<id>.unfiled-…`); the account's activity page or the server's log shows any charge. Until they answer, run the others with `--only`.

Three failures (`FAIL` or `UNSURE`) in a row stop the batch: find out why in `log.tsv` before running again.

## Without Codex

`describe` needs Codex. An agent that sees pictures writes the description from the references itself. `take` is only for Codex drawing in its own session.
