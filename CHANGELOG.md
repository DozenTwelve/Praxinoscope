# Changelog

## [0.2.5] - 2026-12-24

Five gaps that drawing Neon's second art set (ink) showed. Existing projects bake and export byte for byte as before.

- **Changed:** `run` ends with exit status 1 when a picture it was asked for is still missing (a limit, a failure, blocked), and names those it will not try again. It was 0, so `run && bake` went on with half a set. A script that relied on 0 has to allow for it.
- `check` names a picture with a soft hole in it: light grey or white parts inside the drawing that Codex's image tool took away with the background. Three of ink's 65 pictures had one and `check` said OK. On the 546 pictures of the test projects and the two demo sets it names those three and no other. `"fill": "cfcfcf"` in an entry's `"bake"` puts a colour behind them.
- `run` prints Codex's own words once when it starts to wait or stops, `Codex says: Your workspace is out of credits. Add credits to continue.`; until now it only guessed "usage limit?" and the sentence stood in `log.tsv`. What looks like a key is masked. When it waits, retries and stops is unchanged.
- `"bake": {"crop": "prop.bar"}`: an entry can be cropped like another one, so a smashed bar that lost its stools stays where the whole one stood instead of being cropped to what is left. When the other is redrawn, rejected or cropped another way, this bake is out of date and says so. `lint` names an id that is not there, a circle and sizes that do not match.
- A lesson: line width as a share of the picture, thicker for what is small on screen, judged at the baked size before the bulk run.
- `export --colors 256` reduces each atlas page to a palette with transparency: ink's atlas goes from 4.7 MB to 0.5 MB. For flat line art and pixel art; a soft glow comes out in rings, and `export.md` says so.

## [0.2.4] - 2026-12-24

Three gaps that building Neon showed, a playable game seen from above. Existing projects bake and export byte for byte as before; an export of several pages gets one more file.

- An entry in `assets.json` can have bake settings of its own, `"bake": {"size": 162}`, laid over its kind's `bake:` line key by key; until now a car and a boombox of one kind were fitted into the same box. An entry's `size`, `w` or `h` takes the place of all three, its `palette` or `colors` of both. A change bakes that entry again and nothing else. A sequence goes by its frame 0. `turn` run again keeps an entry's `"bake"`. `lint` warns of keys `bake` does not know and values it cannot use, in kinds too.
- `"anchor": [0.5, 0.4]` in the bake settings: the point a thing stands on or turns about, as shares of the whole drawing. The crop no longer moves it: the sheet's `anchor`, the atlas's `pivot` (now for single pictures too), `scene` and `motion` use it. Without the key everything stays as it was.
- An export of several pages loads in Phaser: `atlas.json` beside the pages lists them for `load.multiatlas`, with the sequences. Before, the loader ended with 0 frames and no error, and `export.md` said Phaser reads it. Tested in a headless browser with Phaser 3.90 and 4.3; PixiJS (8.24) loads the pages as before.
- Two lessons: the words that give people truly from above, and "no legs, no shoes" for the body of a character in two layers.

Also new:

- A project can choose the quality its model draws with: `"quality": "low"` in the `spec:` line, or `run --quality low` for one run. OpenAI's image models on OpenRouter bill by output token, so the price depends on it; until now the model picked it. `run` stops before anything is paid when the model does not take that quality (OpenRouter and fal say which ones it takes; a self-hosted server gets it as it is), and Codex cannot be told one. When none is set, nothing is sent, as before, and `run` says so with the values the model takes. `out/<id>.json` and `log.tsv` record what was sent; changing it makes nothing stale. Tested live on 2026-12-24 with `openai/gpt-image-2.6-sunburst` at `low`: four pictures of a black-ink set for $0.14, all usable at game size; a reference picture adds about $0.015 to each.

## [0.2.3] - 2026-12-24

The OpenRouter backend is now tested with real models: on 2026-12-24 `google/gemini-nano-banana-3`, which draws transparency itself, and `black-forest-labs/flux.2-klein-4b`, whose background `run` cuts out, drew the same four pictures (a character, the same one waving, a wire birdcage, a potion). All eight came at the first try and passed `check`, for $0.23 as reported. Nano Banana 3 kept the character's face, clothes and hands; Klein gave her a third hand and the birdcage's bars kept a little magenta, which `check` cannot see. The self-hosted backend is still tested only against a fake server.

The third and last part of the two Codex reviews of 0.2.0: each finding was checked against the code first, and each fix has a test that fails without it. No picture of an existing project becomes stale, moves or is redrawn because of these changes.

**Nothing is overwritten or deleted by accident**

- Ids and sequence names that differ only in upper and lower case, or in how an accent is written, name one file on macOS and Windows. `lint` stops there and warns on other systems, also when a sequence and an id want the same file; `turn` checks the names it is about to write. Before, `Crow` replaced `crow` and nothing said so.
- `narrow` stops when the new folder already has a style pack, a manifest or an anchor picture it would write; before, only `style.md` was looked at and an `assets.json` was lost. It names the subjects it leaves out because they are not drawn, and entries left without a style reference.
- `export --out DIR` replaces and deletes only atlas files an earlier export wrote, stops when another `atlas*` file is in the way, and refuses the project's own picture folders; before, it deleted by name.
- `assets.json`, sidecars, sheets and baked pictures are written beside their place and then put there, so a full disk or a crash leaves the old file whole. `turn` has every picture ready before it puts the first in place, and a view it no longer renders moves to `_rejected/` instead of being deleted.
- A paid picture that cannot be filed in `out/` is kept in the first place that takes it: `_rejected/`, the project folder, the temporary folder; the message says where, or that none did. A charge reported with a refusal or an error, or one that cannot be read, is recorded and named. An account that is locked or out of credit (on fal) stops the run before anything is moved or drawn.
- `showcase/reddit.py` builds every card before it touches the output folder, deletes only earlier numbers of its own cards, and with `--only` needs only that game's project.

**A project from someone else**

- Nothing is written or appended through a file that is a link to outside the project, and `narrow` takes in no picture from outside. A project folder (`out/`, `baked/` …) that is a link still works; `lint` now names one that leads outside.
- Text from a sidecar is escaped on the `serve` page, and `serve` shows only pictures; every other project file is offered as a download, so a project's HTML cannot act on the page.
- Signed links are cut out of what is noted in `refs/sources.tsv`, and a file inside the project is noted by its path in the project, not on this computer.

**What the pictures show**

- Opaque frames of a sequence are aligned by what differs from their background, and the strip a shift leaves free gets the background's colour. A fixed `ar` keeps a render's floor point in place, and `scene` puts a sequence's frame down by its anchor.
- `turn --action` starts every action from the still pose, so a part it does not move no longer keeps the pose of the last action; an action of one key frame is one frame; the beginning of a name that fits two actions stops and lists them. It says when Blender is missing.
- `check` compares silhouettes of palette pictures too, and says when it cannot compare one because it has no transparency.
- `export --godot 1` survives a frame of 0 ms, and `lint` warns of an `ms` that is no time.
- Sequence names with brackets or a leading dot are found by `export`, `lift` and the page.

**Stale**

- A picture goes stale when its prompt and its references together are none that were drawn or accepted; before, an accepted prompt with other references could pass. A redraw within the same second is noticed. Pictures and verdicts of earlier versions read as before.
- `lint` warns of a reference that is written as a path to another entry's picture (`out/hero.png` for `hero`): redraws of it are not noticed.
- `status` says when a lifted model's file is gone.

**Messages and texts**

- Broken JSON in a `spec:` or `bake:` line, a failed `describe`, `export` without any `bake:` line and a `cut` cell's real size are said in plain words. A line that starts with `spec:` in notes outside `## style` and `## kind:` no longer stops loading.
- The references and the README were checked against the code: what `explore`, `describe`, `serve`, `lift` and `turn` really do, `seamless` and `palette`, painted-over anchors, what is missing from a cost total, and the numbers (316 drawings by `run`, median 65 s; the 325 before counted nine that `take` filed).

## [0.2.2] - 2026-12-21

- Kinds with `"alpha": true` work with models that cannot draw a transparent background (Flux Klein on fal, 56 of the 69 image models on OpenRouter); before, `check` failed each of their pictures. `run` asks such a model for one flat colour behind the subject, magenta or the `"key"` in the kind's `spec`, and cuts it out when it files the picture: soft edges, no rim of the key's colour, gaps between arm and body open. References that are cut out already are laid on the same colour before they are sent. A picture without a flat key colour is filed as it came, and `check` says why. The picture as it came stays in `out/raw/`, and the new command `key` cuts again from it without paying. Codex, and models that can draw transparency, are asked as before. Tested live on 2026-12-21 with Flux Klein 4B on fal: 4 pictures, $0.025. Its magenta was cb3e70 and a94c77 beside a muted palette, so the cut goes by the hue the model drew and not by the exact colour.
- README: how to update an installed copy.

## [0.2.1] - 2026-12-21

Found by two Codex reviews of the whole of 0.2.0, one of the code and one of the skill's texts, each checked against the code first.

- A wrong command stops before anything is paid for, moved or written, and names the slip: an unknown option or one of another command, a missing or empty value, a word too many, an option given twice, a switch that is not 0 or 1, an id in `--only` (or for `check`) that the manifest does not have. `0` turns every switch off. `--key=value` works like `--key value`. Before, `run --onyl a`, `run --only=a` and `run --only ""` each drew the whole project, and `run --stale 0` redrew the stale pictures. The usage lists every option (`--effort` was missing) with its real default, and a self-check compares it with what the script takes.
- A second `run` on a project that one is already drawing (or waiting in, with `--wait`) stops at once. Before, both found the same pictures missing and both paid for them. The lock is on the project folder itself: no file, and it goes when the process does, however it ends. Not on Windows.
- `lift` never pays twice for an id by itself: while a request waits in `models/pending/`, a new one stops and prints the exact `--resume` command (`--force 1` submits anyway). The folder is made before the paid call and the request id printed right after it, so a disk that cannot be written no longer loses a paid request. `--resume` of a recorded request does not need the picture any more, and a download that is not a whole GLB (an error page, half a file) replaces nothing and can be fetched again.
- `take` onto an id that has a picture moves the old picture and its json to `_rejected/<id>.replaced.png` first; before, both were overwritten. It takes only a whole PNG (before, the first eight bytes were enough), down to picture data that unpacks to its end, and when anything fails on the way the old pair is back in place. When only the line in `log.tsv` cannot be written it says that the picture is filed.
- `run --stale 1` moves aside only what it is about to redraw. A stale picture that a `BLOCKED` line keeps from being drawn, or a copy of one, stays and is named with the reason; before, it was moved to `_rejected/` and nothing replaced it. `run --only` stops, and gives the ids to add, when a selected entry copies a stale picture or needs a missing one that the run does not draw, or one that the run itself makes stale (`a` and `c` rejected, `b` between them kept); `--stale 1` redraws such a one too. Before, it paid for a copy of the outdated picture, or ended `finished` with nothing drawn.
- The texts: after a "no", redraw the named ids with `run --only`, not a bare `run`, which also draws what has not passed the pilot gate and sends again what "may have been charged" (that needs the person's word, for a charged `STOP` as for `UNSURE`). A redraw moves the picture and its json, numbered. A backend chosen with `--backend` is written into `style.md` before going on.
- "Draw a few to try" starts without asking only when Codex draws. With a backend that charges per picture the agent first says how many pictures, which model and about what cost, and waits for a yes, unless a budget covers it.
- `review.tsv` lines carry the year, and the page compares whole dates: a verdict given in December no longer makes a picture drawn in January look reviewed. Old lines without a year get theirs from their order in the file.
- `bake` bakes again when a kind's `bake:` line changed, without `--force`, and `scene`, `export` and the page know the old one is out of date; before, `bake` said `baked 0` and `export` shipped the old size. The settings are noted in `baked/bake.json`. What an earlier version baked has no note and is left alone, since a project's own script may have worked on it. A missing `.sheet.png` is baked again instead of crashing `export`.
- A rejected drawing no longer comes back through `motion`: it stops when a frame is rejected or its bake is out of date, its sheet notes what it was made from, and `export` leaves a sheet out (`OUTDATED`) when a source was rejected, redrawn or baked another way since, its baked picture was changed (by a project's script, say), or its sequence has other frames or times. It takes only an id or a sequence, as the usage says: a path like `baked/hero.png` got round all this. The page shows no outdated baked picture or gif as the one in the game. Sheets from before have no such note and ship as they did.
- `motion --swap` keeps each frame's `ms` (it set all to 125) unless `--ms` is given, and `--bob` keeps the feet on one row at any height.
- `check` says when the base of a `"same": "silhouette"` has no picture, and goes on; before, it ended in a traceback.
- `lint` catches a reference without a `from` (it passed, and `run` broke) or whose `from` is a folder, and warns of a `{name}` in a kind that no section of `style.md` fills: it went to the model as it stood, as in SKILL.md's own example, now fixed. Two entries with one id, or an entry without `kind`, are named in plain words by every command instead of a traceback.
- `explore` works in a folder that has only `style.md`, as `flows.md` says to start, and `flows.md` shows that two kinds take two calls.

## [0.2.0] - 2026-12-18

- `references/lessons.md`: a platform or ledge is its own wide kind, and the kind's words say so. Tock: platforms asked for at 1:1 came out 3:1 or 3:2, which suits them better.
- `lint` reports, as an error, an id or a `seq` name that cannot name a file on macOS, Linux and Windows or would leave its folder: `/`, `..`, `\ : * ? " < > |`, control characters, Windows device names (`con`, `aux` …), over 190 bytes. Ids with `/` never worked (nothing made the subfolder) and no project has one. `lift` does not upload an `out/<id>.png` that really lies outside the project, as `run` already does for references; `--resume` still fetches. Found while drawing Night Orchard and Tock.
- `scene` takes an id's baked picture, for `--put` and `--fill` (with `--tile 1` too), so the height in `ID:x:y:h` is the creature's own and a tile repeats at its game size. Where the bake is missing or older than the drawing it uses the drawing, as before, and says so in one line; `out/ID.png` still means the drawing. Scenes made with plain ids come out with bigger sprites than before. A transparent fill lies on black now instead of showing the colours hidden under its transparency. Night Orchard and Tock: creatures placed at 110 px came out smaller, by the empty margins of their drawings.
- `explore --drop NAME[,NAME]` takes subjects out of the matrix in every look; their pictures move to `_rejected/<id>.dropped.png`, and it refuses while another entry uses one as a reference. Night Orchard and Tock: the only way was to edit `assets.json` by hand.
- `narrow` gives each redraw a picture of one thing as its style reference, and a scene (a kind shaped like a screen and not cut out) only when the row has nothing else; it prints which reference each entry got, to change where the two are alike. Night Orchard: the crow's reference was the wide field scene, which itself holds crows and ghouls.
- `run` draws through other image models too, not only Codex: `openrouter` (key in `OPENROUTER_API_KEY`), `fal` (key in `FAL_KEY`; `edit` names the endpoint for entries with references) and `openai`, any server with the OpenAI images API such as a self-hosted vLLM-Omni (`PRAX_IMAGE_URL`, optional `PRAX_IMAGE_KEY`). A project chooses with `spec: {"backend": …, "model": …}` under `## style`, one run with `--backend`, `--model` and, for fal, `--edit`; Codex stays the default and existing pictures stay current. Before the first paid request it checks the key, the model, how many references the model takes and whether Pillow is needed; a request that may have been charged is never sent again by itself; costs are recorded and added up; a reference outside the project folder is never uploaded. Asked for in comments on the Reddit post: "I have Claude and Gemini, will this work?", and someone who got much worse results from Flux Klein with the same references. New page `references/backends.md`. The OpenRouter and self-hosted backends have so far been tested only against a fake local server, not with a real model; please report how they do in a GitHub issue. fal was tested live on 2026-12-17: five pictures with `fal-ai/flux-2/klein/4b` and its `/edit`, $0.04.
- `lift` no longer reads `~/.curlrc` (a `trace` there would write `FAL_KEY` to a file), and neither do the new backends. A proxy set only there no longer applies: export `HTTPS_PROXY` instead.
- `describe` and `run` say what to do when there is no `codex` command, instead of a Python traceback.
- `showcase/reddit.py` builds the Reddit gallery: one 1920×1080 card per game in one layout (concept, base assets, batch, in game), an intro card and a review-loop card, rebuilt from the project folders with Pillow. Two new games were drawn with the skill for it as a fresh test: a survivors-like's monsters (29 pictures) and a platformer's environment (27).
- `references/flows.md`: an exploration gives a wide scene or an edge-to-edge tile its own probe kind; under "the subject alone" a tile came out as a block lying on paper.
- MIT license (`LICENSE`; `license: MIT` in `SKILL.md` and the plugin and marketplace manifests). Community files for GitHub's checklist: `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1), `SECURITY.md`, `ACCESSIBILITY.md`, issue forms (bug, art result, feature request) and a pull request template.
- README: a banner drawn by Codex through the skill (`showcase/img/banner.webp`, an engraving of the praxinoscope whose strip goes from sketch to finished sprite; the title is set in code), a row of badges, and `showcase/img/social-preview.png` (1280×640) for the repository's social preview. `showcase/build.py` keeps both, like the `serve` screenshot.
- `serve` answers only its own page: every request needs a loopback Host (`127.0.0.1`, `localhost` or `[::1]`, any port, so `ssh -L` and `--port 0` work), and a verdict also needs that same Origin and `Content-Type: application/json`, so another web page can no longer file verdicts into `review.tsv` or read the library (DNS rebinding). A refused request says which address to open. `--port 0` prints the port it got.
- `turn` finds `models/<id>.glb` inside the project, not only in the current folder (and says which one it uses when both exist and differ), and stops before Blender when the model is missing or an id it would write belongs to another entry. Running it again for a NAME and action replaces exactly that NAME's renders, whatever model they came from: `hero` no longer deletes `hero.big`'s. `turn.py` gives the new world a node tree on Blender before 5.0 (where it crashed); tested on Blender 5.3.
- `run --wait` sees the usage limit with only one picture left (a round where every try failed counts, not only three failures in a row), and stops after 6 hours of waiting with nothing drawn instead of retrying for ever.
- `run --stale 1` numbers the old pictures it moves aside (`<id>.stale2.png`, ...) instead of overwriting the last one.
- `run` no longer stops the batch on a JSON line Codex left cut off at a timeout.
- Renders in `serve`: "accept as is" now holds for a render (its json keeps the camera and model sha1 it was accepted with), and a rejected render shows in `status` as `- (rendered: run turn again)` and in `run` as `not rendered: run turn again`, instead of silently never coming back.
- Stale: a picture whose references are other pictures than the ones it was drawn from (a `from` swapped for one already drawn, same role, keep and change) is stale (`refs changed`); before, the prompt was the same, so it stayed current. "Accept as is" on a copy made stale by its base now holds until that base (or anything it copies in turn) is redrawn or its prompt or refs change; before, the copy went straight back to stale and `run --stale 1` redrew it.
- `bake` redoes a sequence's sheet when its frames, their order or their `ms` change in the manifest; before, it skipped the sheet while `export` refused it and said to run `bake`. `export` checks the `ms` too.
- `export` leaves out a sheet whose sequence is gone from the manifest (entries deleted, or a direction a later `turn` no longer renders) and lists it as `NOT IN THE MANIFEST`; before, any sheet not in the manifest was taken for one of `motion`'s and shipped. `.sheet.json` now records its `source` (manifest, turn or motion); older sheets are told apart by their frame names.
- `motion --swap` on a sequence keeps the sequence's anchor (a render's floor point) instead of moving it to frame 0's drawing's bottom centre, so the recoloured animation no longer jumps against the original; `--bob` squashes about that anchor.
- `lift --resume` files the model with the picture's sha1 and the parameters it was submitted with (kept in `models/pending/<id>.json` from the submit), not the picture and options as they are at the resume; a picture redrawn while fal worked now shows the model stale. A resume with no such record says so.
- `turn --action` plays shape-key (morph target) actions: they live on the mesh's shape keys, which `turn.py` never switched, so every morph action rendered as the one the file opened with, and the frame was not fitted to them. Each mesh plays only its own slot of the action (another mesh's morph action leaves it alone), and whatever the chosen action does not move now stays as in the still instead of where the last sampled frame left it. Tested on Blender 5.3.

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
