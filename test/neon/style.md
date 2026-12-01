# 风格包：霓虹 1987（俯视像素动作）

原创：一座叫 Coral Shore 的虚构海滨城市，1987 年，俯视角像素动作游戏。八十年代霓虹、热带、暴力美学的大方向，不复刻任何现成游戏的角色、面具、名字和关卡。素材以道具、地砖、贴花、光效为主，人物只有几个。

"画风统一"：先画两件试产（街机柜、棋盘格地砖）当标杆，后面拿它们当风格参考。用户睡着了，试产没人看，早上补看。

像素：模型画出来的是放大的"像素画"，格子不严格。后处理 `post.py` 把它缩回真实的格子、压到固定色板，原图留在 `out/`，处理后的在 `pix/`。

版本 2，2026-12-01 夜：地毯、草地、浴室砖第一版铺开有接缝（`check` 抓到，2×2 平铺图上看得见），地砖段加了"花纹在一块砖里重复整数次、左边接右边"；道具不再要求方图，台球桌、沙发按自己的形状画是对的。

版本 3，2026-12-01 夜：拼进测试房间（`post.py room`）后看出三个问题：①视角混了，街机柜、冰箱、电话亭、电视、点唱机、录音机、书桌、吧台是正面或 3/4 斜视，台球桌、沙发、床是正俯视；统一成正俯视，只看得到顶面。②人物大小不一（保镖很小，摩托党横着占满画面）：规定人物在画面里占多大。③走路四帧几乎一样：俯视看不见腿，要写出鞋尖从身体轮廓里伸出来多少。

版本 4，2026-12-01 早：用户看测试房间："太精神污染了"。地面是黑白棋盘和紫红配绿的锯齿地毯，反差最大，道具、人、血全被吃掉。地面是背景：暗、反差小、花纹小，亮色只留给道具、人、血和光。七块地砖全部重画；`post.py` 里地砖单独压到暗色板（`FLOOR`），保证画亮了也会被压下去。

版本 5，2026-12-01：加墙（用户同意）。房间没墙看着像一块地上摆东西。墙是正俯视看到的墙顶，一条粗带子；只画直段，转角、竖墙由程序拼（直段转 90 度、两段叠在一起）。

看的地方：游戏内部分辨率 480×270，放大 4 倍显示；一格地砖 32×32，道具 32 到 64，人物约 32 高。

## style

Original top-down pixel art for an action game set in a fictional neon-lit Florida beach town in 1987. Seen straight from above, as in a top-down action game. Chunky pixel art drawn on a coarse grid: every art pixel is a crisp square block, about 1/48 of the picture wide, no anti-aliasing, no gradients except hard dithering, dark 1-pixel outlines. Palette: hot magenta, electric cyan, sunset orange, acid yellow, palm green, deep purple shadows and near-black. Strong contrast, simple readable shapes. No text, no letters, no logos, no brands.

## kind: tile

spec: {"ar": "1:1", "tile": true}
bake: {"size": 64, "resample": "box", "seamless": true, "palette": ["1a1420", "2a2033", "3a2d45", "4a3d55", "14262b", "1f3a3f", "2c4d52", "2b1d18", "45302a", "5c4436", "262b2e", "3a3f42", "4f5457", "1f2e22", "2f4532", "243548", "34495e", "6b5a3a"]}
A seamless floor tile seen straight from above: the pattern fills the whole square edge to edge and repeats a whole number of times across it, so the left edge continues exactly into the right edge and the top edge into the bottom edge, and copies laid side by side join without any visible seam. No border, no frame, nothing standing on it. This is the floor under the action, the quietest thing on screen: dark and muted, as if in a dim room at night, all its colours close to each other in brightness (low contrast), the pattern small and calm. Props, characters, blood and lights are drawn on top of it and must stand out clearly; never use bright, saturated or high-contrast colours on a floor.

## kind: wall

spec: {"ar": "1:1", "alpha": true, "touch": ["left", "right"]}
ONE straight interior wall seen strictly from directly above, like a floor plan: only the top of the wall is visible, a thick flat band about 1/5 of the picture tall, running horizontally across the whole picture from the left edge to the right edge, centred vertically. Its left end continues exactly into its right end so copies laid end to end join into one long wall. Dark outline along both long sides. Transparent background with a real alpha channel above and below the band: no floor, no shadow.

## kind: prop

spec: {"alpha": true}
bake: {"size": 56, "resample": "box", "alpha": 110, "palette": ["0b0710", "24132f", "3d1f4d", "5e2a6e", "ff2d95", "ff7ac6", "ffd1ea", "00e5ff", "6ff3ff", "0a7f99", "ff8a1f", "ffb35c", "ffe14d", "fff6b0", "2fbf71", "137a4a", "a86b3c", "6b3f22", "e8e0d0", "9a92a6", "5a5466", "c8102e", "1d3fbf", "ffffff"]}
ONE object seen strictly from directly above, like a floor plan: only its top surface is visible, never its front or sides, even for tall things (an arcade cabinet shows its roof and the top of its control panel, a fridge its top, a phone booth its roof). Centred, with a wide empty margin. Transparent background with a real alpha channel: nothing around the object, no floor, no shadow.

## kind: decal

spec: {"ar": "1:1", "alpha": true}
bake: {"size": 40, "resample": "box", "alpha": 110, "palette": ["0b0710", "24132f", "3d1f4d", "5e2a6e", "ff2d95", "ff7ac6", "ffd1ea", "00e5ff", "6ff3ff", "0a7f99", "ff8a1f", "ffb35c", "ffe14d", "fff6b0", "2fbf71", "137a4a", "a86b3c", "6b3f22", "e8e0d0", "9a92a6", "5a5466", "c8102e", "1d3fbf", "ffffff"]}
A flat decal to lie on the floor, seen straight from above, centred, with a wide empty margin. Transparent background with a real alpha channel, so it can be laid over any floor tile.

## kind: light

spec: {"ar": "1:1"}
bake: {"size": 96, "resample": "box", "glow": true, "palette": ["0b0710", "24132f", "3d1f4d", "5e2a6e", "ff2d95", "ff7ac6", "ffd1ea", "00e5ff", "6ff3ff", "0a7f99", "ff8a1f", "ffb35c", "ffe14d", "fff6b0", "2fbf71", "137a4a", "a86b3c", "6b3f22", "e8e0d0", "9a92a6", "5a5466", "c8102e", "1d3fbf", "ffffff"]}
A light effect sprite for additive blending: the light alone on a pure black background (#000000), centred, fading to pure black well before every edge. No objects, only the light and its glow, drawn as stepped pixel bands, not a smooth gradient.

## kind: char

spec: {"ar": "1:1", "alpha": true}
bake: {"size": 40, "resample": "box", "alpha": 110, "palette": ["0b0710", "24132f", "3d1f4d", "5e2a6e", "ff2d95", "ff7ac6", "ffd1ea", "00e5ff", "6ff3ff", "0a7f99", "ff8a1f", "ffb35c", "ffe14d", "fff6b0", "2fbf71", "137a4a", "a86b3c", "6b3f22", "e8e0d0", "9a92a6", "5a5466", "c8102e", "1d3fbf", "ffffff"]}
ONE character seen straight from above as in a top-down action game: the top of the head and the shoulders, arms and weapon visible from above, facing the top of the picture. The body (head and shoulders) is about one third of the picture wide, centred; arms and weapon may reach further; a wide empty margin. Transparent background with a real alpha channel, no floor, no shadow.
