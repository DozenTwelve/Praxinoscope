# Security

## Supported versions

Only the latest release gets fixes. Update the plugin, or `git pull` your checkout, before reporting.

## Reporting a vulnerability

Report privately through GitHub: the repository's **Security** tab, then **Report a vulnerability**. Please do not open a public issue. You should hear back within a week.

## What to look at

Praxinoscope runs on your machine and touches these things:

- **`FAL_KEY`**: `prax.py lift` reads it from the environment to call fal.ai. It is never written to a file or a log. A path where it would leak is a vulnerability.
- **`prax.py serve`**: a local review page. It answers only requests with a loopback Host, and a verdict also needs a matching Origin and a JSON body, so another web page cannot file verdicts or read the library (DNS rebinding). A way around these checks is a vulnerability.
- **Codex and Blender**: `run` starts `codex exec` with prompts built from your `style.md` and `assets.json`; `turn` runs Blender on a `.glb` you give it. Treat a project or model from someone else as you would their code. A way for a manifest, prompt or file name to run something you did not ask for is a vulnerability.
- **`prax.py ref`**: downloads reference pictures from URLs you give it.
