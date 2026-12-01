# 风格包：doomer（重金属土味爱情 galgame）

版本 3，2026-12-01。v3：这是"模板统一"的风格，所有角色都从同一张 Wojak 底脸改出来（用户：v2 鼓手"不是这个系列里面的感觉"）。版本 2，2026-11-30。v1 画新角色时鼓手整个跑成了普通卡通（肤色、肌肉、干净线条），老爸的皱纹画得太细；v2 在风格段里加了一句"每个人都是同一种纸白皮肤，年龄和情绪只靠几笔"。从 `anchors/doomer.png`、`anchors/doomergirl.png` 反推：Codex 看图写了一版（`style-codex.txt`），Claude 删短、补了游戏用的规格和东北的场景。

## 硬规格

| 类别 | 画布 | 底 | 构图 | 在哪看 |
|---|---|---|---|---|
| sprite 立绘 | 竖 2:3 | 透明 | 腰以上，头顶留一点空，身体从画面下沿切出 | 1280×720 画面里约 600 像素高 |
| bg 背景 | 横 16:9 | 满画面 | 平视，地平线在中间偏下，画面中央留给人站 | 1280×720 全屏，压在立绘下面 |

## 风格段（每条提示词都带）

Rough, restrained Wojak / Doomer meme drawing, as if drawn by the same person who drew the two style reference pictures. Near-black, slightly wobbly hand-traced outlines, about 2-4 px thick at 500 px width, with finer disconnected marks on the face. Irregular pale oval face, almost white and unshaded; subtly mismatched features, heavy half-lowered eyelids, simple dark pupils, uneven brows, a nose drawn with a broken curve and one or two nostril marks, a small subdued mouth. Muted mauve under-eye arcs, dusty pink blush or sparse stippled stubble only where the character needs them. Hair and clothes are broad near-black or charcoal flat shapes with very few inner strokes. Big head, simplified neck and sloping shoulders. Every character, whatever their age, build or mood, has the same paper-white unshaded skin and is drawn with as few lines as the reference pictures: age and mood come from two or three marks (eye-bag arcs, a couple of wrinkle lines, stubble dots, blush), never from rendering, skin tone or muscle definition. Flat fills, slight raster softness, handmade asymmetry. Never: glossy skin, rim light, polished cel shading, rendered hair strands, sparkling anime eyes, perfect symmetry, intricate folds, pores, depth of field, text or logos.

## 背景段（bg 才带）

A dim, loosely painted scene in the same hand: blue-black and rust-brown flat shapes, indistinct lights, low contrast, simplified architecture with wobbly outlines, no people. Setting: a declining old heavy-industry town in north-east China, winter. Typical things: rusted factory halls and chimneys, Soviet-style five-storey brick tube apartment blocks, snow on the ground, coal smoke, bare poplar trees, small street-side shops with blank signboards (no readable text).

## 参考图怎么带

- **新角色一律用脸部模板**：带 `out/sprite/hero/base.png` 当底脸，写"同一张 Wojak 脸，只改头发、配饰、表情、衣服"，像 Bloomer、Boomer 从 Doomer 改出来那样。不要只当风格参考，那样会画出一张新脸。

- 风格参考：两张 anchor 一起带，说明"只看线、脸的画法、颜色和平涂，不要画这两个人"。
- 身份参考：同一个角色的底图，说明"同一个人，同样的脸、发型、衣服、大小和位置"。
