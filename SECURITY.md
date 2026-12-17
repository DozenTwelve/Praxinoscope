# Security

## Supported versions

Only the latest release gets fixes. Update the plugin, or `git pull` your checkout, before reporting.

## Reporting a vulnerability

Report privately through GitHub: the repository's **Security** tab, then **Report a vulnerability**. Please do not open a public issue. You should hear back within a week.

## What to look at

Praxinoscope runs on your machine and touches these things:

- **Keys and addresses**: `FAL_KEY` (`lift`, and `run` with fal), `OPENROUTER_API_KEY`, `PRAX_IMAGE_KEY` and the server address `PRAX_IMAGE_URL` are read only from the environment, never from project files, so a project cannot choose where your key goes. A key is never put on a command line, in a file, a log or an error message. A path where one would leak is a vulnerability.
- **What `run` sends where**: the prompt and the entry's reference pictures go to the backend you or the project's `style.md` chose: Codex (OpenAI), OpenRouter (and the provider behind the model), fal.ai, or your own server. `lift` sends the entry's drawn picture to fal.ai. With every backend but Codex, `run` refuses a reference that lies outside the project folder, also through a symlink; a way around that is a vulnerability. Codex runs do not check this.
- **`prax.py serve`**: a local review page. It answers only requests with a loopback Host, and a verdict also needs a matching Origin and a JSON body, so another web page cannot file verdicts or read the library (DNS rebinding). A way around these checks is a vulnerability.
- **Codex and Blender**: with the `codex` backend, `run` starts `codex exec` with prompts built from your `style.md` and `assets.json`; `turn` runs Blender on a `.glb` you give it. Treat a project or model from someone else as you would their code. A way for a manifest, prompt or file name to run something you did not ask for is a vulnerability.
- **`prax.py ref`**: downloads reference pictures from URLs you give it.
