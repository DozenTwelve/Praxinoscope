# Export to an engine

Bake first: export reads `baked/`, not `out/`.

- `export`: packs every baked picture and sequence frame (the manifest's and motion's) into `export/atlas.png` + `atlas.json`, or `atlas-0`, `atlas-1` … when one page of `--max` pixels is not enough (a sequence stays on one page). The JSON is TexturePacker's hash format, which PixiJS (`Assets.load`, sequences under `animations`, pages linked) and Phaser (`load.atlas`) read and most engines have an importer for; sequence frames carry `duration` (ms) and a pivot (`pivot` and `anchor`, 0–1). Each picture's edge pixels are repeated once around it (`--extrude`) so filtering never bleeds a neighbour in. `--godot 1` adds a SpriteFrames `.tres` per page, holding the sequences; single pictures are regions in the JSON, or use their `baked/` PNGs. It lists what is drawn but not baked, and stale bakes; bake first.
