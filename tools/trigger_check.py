#!/usr/bin/env python3
"""Heuristic trigger check: does the skill's description win the prompts it should, and lose the rest?

Adapted from EL4CTEO/blender-skills tools/trigger_check.py (MIT). Each prompt is scored against our
description and a few decoy descriptions of skills an agent often has next to it (token overlap, IDF
weighted). A prompt that should trigger must score at least MIN and beat every decoy; one that should
not must stay under MIN or lose to a decoy. Chinese prompts go through a small glossary first. A cheap
regression guard when editing the description; real agents match far better than this.
Usage: python3 tools/trigger_check.py
"""
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MIN = 4.0
DECOYS = {
    "frontend": "Build and fix web frontends: React, Vue and Svelte components, CSS, layouts, forms, state, accessibility, responsive pages and dashboards.",
    "blender": "Run Blender and bpy for 3D work: modeling, UVs, PBR materials, rigging, animation, rendering, turntables, export of meshes to Unity, Unreal, Godot.",
    "photo": "Edit existing photos and images: crop, resize, retouch, remove backgrounds, colour-correct, convert formats, compress for the web.",
    "docs": "Create and edit documents, PDFs, spreadsheets and slide decks: reports, letters, tables, charts, forms.",
    "code-review": "Review code changes and pull requests for bugs, security issues, tests and style; debug failing builds and crashes.",
    "game-code": "Write game code and engine scripts: Godot GDScript, Unity C#, Phaser and PixiJS gameplay, physics, input, levels, save files.",
}
# should it trigger?
CASES = [
    ("帮我给游戏批量出角色立绘", True),
    ("draw 40 character portraits for my visual novel in one consistent style", True),
    ("I need game art: enemies, props and a floor tile for a top-down pixel game", True),
    ("find an art style for my card game, show me a few options", True),
    ("make expressions for the heroine sprite: crying, smiling, angry", True),
    ("generate backgrounds for every room of my game, night and day versions", True),
    ("how should I keep my game's sprites consistent when generating them with AI?", True),
    ("给我的像素游戏画一套道具和地砖，烤成游戏尺寸", True),
    ("帮我找一个画风，然后把游戏里的怪物都画出来", True),
    ("fill my game with more monsters in the style we already have", True),
    ("帮我修这个 React 组件", False),
    ("fix the CSS so the dashboard layout is responsive", False),
    ("rig my character in Blender and export it to Unity", False),
    ("resize these photos and remove their backgrounds", False),
    ("write a quarterly report as a PDF", False),
    ("review my pull request for bugs", False),
    ("the player falls through the floor in my Godot game, fix the physics", False),
    ("帮我写一份周报", False),
]
GLOSS = {  # Chinese words -> the English tokens a description would use
    "游戏": "game", "美术": "art", "画": "draw", "批量": "bulk", "角色": "characters", "立绘": "art characters",
    "像素": "pixel", "道具": "props", "地砖": "tiles", "烤": "baking", "尺寸": "size", "画风": "style",
    "风格": "style", "怪物": "characters", "素材": "art", "背景": "backgrounds", "表情": "expressions",
    "修": "fix", "组件": "component", "周报": "report", "写": "write",
}


def toks(s):
    for zh in sorted(GLOSS, key=len, reverse=True):  # 画风 before 画
        en = GLOSS[zh]
        s = s.replace(zh, f" {en} ")
    return {re.sub(r"(ing|ed|es|e|s)$", "", t) if len(t) > 4 else t for t in re.findall(r"[a-z0-9]+", s.lower()) if len(t) > 2}


def main():
    md = next(ROOT.glob("skill/*/SKILL.md"))
    desc = re.search(r"^description: (.*)$", md.read_text("utf-8"), re.M).group(1)
    descs = {md.parent.name: toks(desc + " " + md.parent.name), **{k: toks(v) for k, v in DECOYS.items()}}
    df = {}
    for d in descs.values():
        for t in d:
            df[t] = df.get(t, 0) + 1
    idf = {t: math.log(len(descs) / c) + 0.1 for t, c in df.items()}
    fails = 0
    for prompt, want in CASES:
        q = toks(prompt)
        score = {k: sum(idf[t] for t in q & d) for k, d in descs.items()}
        best_decoy = max(DECOYS, key=score.get)
        fires = score[md.parent.name] >= MIN and score[md.parent.name] > score[best_decoy]
        ok = fires == want
        fails += not ok
        print(f"{'ok  ' if ok else 'MISS'} {'fires' if fires else 'quiet'} {score[md.parent.name]:5.1f}"
              f" (best decoy {best_decoy} {score[best_decoy]:.1f})  <- {prompt}")
    print(f"{len(CASES) - fails}/{len(CASES)} as expected")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
