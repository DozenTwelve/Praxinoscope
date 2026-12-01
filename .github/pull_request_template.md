## What changed

<!-- One or two sentences. -->

## Which test needed it

<!-- Every feature names the test that needed it: a fixture in test/, a cold start in review/, or an issue (#123) with the game and the request. -->

## Checks run

- [ ] `(cd skill/praxinoscope/scripts && uv run --with pillow test_prax.py)`
- [ ] `python3 tools/validate_skill.py`
- [ ] `python3 tools/trigger_check.py`
- [ ] `claude plugin validate .`
- [ ] A line under `## [Unreleased]` in `CHANGELOG.md`
- [ ] No pictures, models or keys in the diff (only `showcase/img/` holds pictures)
