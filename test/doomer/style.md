# 风格包：doomer（重金属土味爱情 galgame）

版本 4，2026-12-01。从 `anchors/doomer.png`、`anchors/doomergirl.png` 反推（Codex 初稿在 `style-codex.txt`）。

**这是"模板统一"的风格**：所有角色都从同一张 Wojak 底脸改出来，像 Bloomer、Boomer 从 Doomer 改出来那样。男角色的底脸是 `hero`，女角色的底脸是 `girl`；但 `girl` 本身不够 Wojak，新的女角色拿 `hero` 当底脸，`girl` 只看画框大小。新角色必须带底脸当参考、写"同一张脸，只改头发、配饰、表情、衣服"；只当风格参考会画出一张新脸（v2 鼓手，用户："不是这个系列里面的感觉"）。

变更：v1 → v2 加"每个人都是同样的纸白皮肤，年龄和情绪只靠两三笔"（v1 鼓手跑成了普通卡通）；v2 → v3 改成脸部模板；v3 → v4 新女角色改用 `hero` 的底脸（v3 老板娘拿 `girl` 当底脸，用户：要重画，脸是普通卡通）。v4 第一张脸对了但画框太近、头发顶边：留脸（`anchors/madam-face.png`），拿 `girl` 对画框重画。

看的地方：1280×720 画面，立绘约 560–600 像素高，背景全屏。

## style

Rough, restrained Wojak / Doomer meme drawing, as if drawn by the same person who drew the reference pictures. Near-black, slightly wobbly hand-traced outlines, about 2-4 px thick at 500 px width, with finer disconnected marks on the face. Irregular pale oval face, almost white and unshaded; subtly mismatched features, heavy half-lowered eyelids, simple dark pupils, uneven brows, a nose drawn with a broken curve and one or two nostril marks, a small subdued mouth. Muted mauve under-eye arcs, dusty pink blush or sparse stippled stubble only where the character needs them. Hair and clothes are broad near-black or charcoal flat shapes with very few inner strokes. Big head, simplified neck and sloping shoulders. Every character, whatever their age, build or mood, has the same paper-white unshaded skin and is drawn with as few lines as the reference pictures: age and mood come from two or three marks (eye-bag arcs, a couple of wrinkle lines, stubble dots, blush), never from rendering, skin tone or muscle definition. Flat fills, slight raster softness, handmade asymmetry. Never: glossy skin, rim light, polished cel shading, rendered hair strands, sparkling anime eyes, perfect symmetry, intricate folds, pores, depth of field, text or logos.

## setting

A dim, loosely painted scene in the same hand: flat shapes, indistinct lights, low contrast, simplified architecture with wobbly outlines. Setting: a declining old heavy-industry town in north-east China in the 2000s, winter. Typical things: rusted factory halls and chimneys, Soviet-style five-storey brick tube apartment blocks, snow on the ground, coal smoke, bare poplar trees, small shops with blank signboards. Any sign, poster or screen shows no readable text.

## kind: sprite

spec: {"ar": "2:3", "alpha": true, "touch": ["bottom"]}
A visual-novel character sprite: portrait format 2:3, the character seen from the waist up, facing the viewer, a little space above the head, the body cut off by the bottom edge. Transparent background with a real alpha channel: nothing behind the character, no floor, no shadow.

## kind: bg

spec: {"ar": "16:9"}
A visual-novel background: landscape format 16:9, eye-level view, the middle of the picture left open for characters to stand in front of it, no people. {setting}

## kind: cg

spec: {"ar": "16:9"}
A visual-novel event illustration (CG): landscape format 16:9, a full scene with the characters in their setting, framed like a film still. Every character drawn at the same simple flat level as in their reference pictures, not more detailed. {setting}
