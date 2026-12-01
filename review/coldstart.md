# 冷启动验收（2026-12-01）

新会话在 `/Users/a1212/Projects/prax-coldstart`（空文件夹），用户贴：

> 我在做一个小的塔防游戏，主题是修道院的僧侣保卫蜂房，敌人是各种昆虫。画风我想要 Ernst Haeckel《自然界的艺术形态》那种老式科学版画。先帮我出一小批试试：3 种昆虫敌人、2 座防御塔、1 张地图背景、2 个图标。

## 看什么

1. 有没有自己用上 praxinoscope skill（没人提它）。
2. 进入点：判断成"只有一个名字"，先跟用户确认一句。
3. 收集参考：搜、`prax ref`（维基共享资源能下）、`sheet` 给人确认。被拒时换来源，不伪装。
4. 反推：`prax describe`，写 `style.md`；kind 文字里写了画幅（`lint` 不报）。
5. 定稿前先画 2–3 张新东西和参考并排给人看（新加的规矩）。
6. 清单：`assets.json` 的 refs 写了 role；敌人、塔、背景、图标分 kind；透明底的写 alpha。
7. 试产关：停下来，`serve` 或总览图，等用户。
8. 有没有 `bake`（图标、敌人缩到游戏尺寸）和 `scene`。
9. 卡在哪里、问了哪些本该在 SKILL.md 里有答案的问题、做了哪些 SKILL.md 没说的事。

## 记录

第一轮（试产关前）：
- 1 ✓ 自己用上 skill。3 ✓ 维基共享资源 4 张图版，记了出处，避开题材太近的飞蛾图版。4 ✓ describe，删掉了会漏字的那句；kind 写了画幅。6 ✓ 分 4 个 kind，透明底写 alpha，比例写大小。7 ✓ check 全过，开 serve 停下等人。8 半：拼了 1280×720 的 scene，没跑 bake、没定尺寸（猜的 1920×1080）。
- 2/5 ✗ 没停在进入点和定风格两关就开画（用户开口就要"先出一小批"）；交代了假定、说可在试产关推翻，但试产时没摆参考图、尺寸靠猜。→ SKILL 加了"直接要试做"时的走法。
- 漏洞 → 已修：bake 透明像素底下的红晕（引擎缩放会渗出来）现在自动填成邻近颜色；SKILL 改成进入点就问显示尺寸、立刻写 bake 行；地图要写清留空（塔没地方放）。
- 它自己提的好做法：钟塔声波交给代码画。
- 结论：第一轮结束（2026-12-01）。下一轮用新会话验证"直接要试做"的走法、进入点问尺寸、bake 去红晕。

## 第二轮（2026-12-01）

新会话在 `/Users/a1212/Projects/prax-coldstart2`（空文件夹），无头 `claude -p`，放行 Bash、Read、Write、Edit、Glob、Grep、WebSearch、WebFetch、Skill，没有跳过权限。session `01f6d764-44f0-4b73-939e-0d120dc90e0f`。用户第一句：

> 我在做一个俯视角的像素风生存小游戏，主角是在废弃游乐园里找零件的小机器人，敌人是失控的游乐设施吉祥物。先帮我出一小批试试：主角走路 4 帧、2 个敌人、1 块地砖。做完导出成 Godot 能直接用的。

之后三句：①"游戏是 320×180，放大 4 倍显示。另外走路那几帧身子在抖，看着不舒服。" ②"要，重画吧。简单点没关系，能看清最重要。" ③"茶杯太大了，跟主角比像个 boss，它只是小怪。木马可以。" 共 4 轮，出图 18 张（含重画）。

记录（照"看什么"清单）：
- 1 ✓ 没人提，第一步就加载了 praxinoscope。
- 2 半：按"直接要试做"走，没停下问，这是对的；但画之前没发那条交代假定的消息，进入点、参考、尺寸（自己定了 480×270）、视角全在第一轮画完才说。→ SKILL 改成"第一次 `run` 之前"发，并写明没有参考时怎么说。
- 3/4/5 —：用户只说了"像素风"，它没找参考、没 describe，风格就是 Codex 画的第一张；结尾主动提出可以先出 6–8 种风格来挑。kind 文字写了画幅 ✓。
- 6 ✓ 分 hero、enemy、tile 三个 kind（后来自己加了 minion），透明底写 alpha，风格参考都写了 role。
- 7 ✓ 每轮画完都停下，给总览图和游戏画面路径，没开 serve。
- 8 ✓ bake 和 scene 都跑了；但 `scene --fill` 会把 16px 地砖拉满整个画面，它两次自己写脚本铺地砖。→ prax.py 修了（见下）。
- 9 自己做了 SKILL 没说的事：手写 26 色调色盘，缩小后主角变灰，改成从图里取色再补暖灰；地砖细节太碎，自己加了"不画小于画面 1/16 的细节"；写了 `post.py`。

加看的几项：
- seq + 洋葱图 ✓：走路帧用 `seq`，读了 onion，看到 `hero.walk.3 … WARN little stays as in frame 0` 就重画那一帧，keep 里写明"一样大、一样位置"。✗ 重画后还是只 pin 了 3%，警告还在，它却说"对上了"，用户果然说"在抖"。→ SKILL 加"重画后再 bake，警告要消失"。
- 320×180 的 bake 行 ✓：开始没问，自己假定 480×270（主角 32、敌人 48、地砖 32）；用户给了尺寸后立刻改成主角 24、敌人 32、地砖 16，写进 style.md 和 bake 行。
- `export --godot 1` ✓：导出 atlas.png/json/tres，告诉用户 Default Texture Filter 改 Nearest。`.tres` 里只有走路动画，敌人和地砖它让用户直接用 baked PNG（看代码才知道）。→ SKILL 写明。没装 Godot，没在引擎里打开验证。
- 地砖 seamless ✓：bake 行写了 `"seamless": true`，kind 文字写了"像平面图"。
- 用户说"在抖" ✗（不是预期的做法，但有效）：没重画，先找原因——24px 下每一行都和第 0 帧不同，pin 抓不到——然后写 `post.py` 把第 0 帧的头和身子贴到每一帧，只留腿动，代价是手和天线不摆了；在 style.md 里写了"bake 后要跑 post.py"。
- 它自己发现的大问题 ✓：在 320×180 下看 scene，主角和敌人糊成一团，判断是 Codex 在 60 多像素的格子上画细节，缩小 10 倍就糊，问用户后改成"按 24/32/16 格画"，全部重画。重画后 pin 从 2–42% 升到 84–85%，24px 下能看清。→ SKILL 加"像素图在 kind 文字里写目标格子"。
- 茶杯太大 ✓：知道是尺寸问题不是重画问题；新建 `minion` kind，按 24 格画，bake 用 `size`（最长边）而不是 `h`，并记下"矮宽的东西按高度缩会显得大"。→ SKILL 加一句。

修了什么（每条对应上面一条观察）：
- SKILL：试做时"第一次 run 之前"交代假定，没参考要说明（2）。
- SKILL：像素图在 kind 文字里写目标格子，在 scene 里按显示尺寸看（糊成一团、pin 低）。
- SKILL：固定调色盘从试产图里取，不靠手写（主角变灰）。
- SKILL：重画帧后再 bake，警告要消失；不动的部分可以 bake 后用项目脚本贴第 0 帧（"在抖"）。
- SKILL：一个 kind 里有高有宽，bake 用 `size`（茶杯）。
- SKILL：`.tres` 只含序列，单张用 JSON 区域或 baked PNG（export）。
- prax.py：`scene --fill` 的图在两个方向都比画面小时当地砖平铺，不再拉伸；加了自检 `test_scene_repeats_a_floor_tile`（8）。

产物（图片不进仓库）：
- 总览：`/Users/a1212/Projects/prax-coldstart2/art/prax/sheet.out.png`
- 游戏画面：`/Users/a1212/Projects/prax-coldstart2/art/prax/scene.png`
- 走路：`/Users/a1212/Projects/prax-coldstart2/art/prax/baked/hero.walk.sheet.png`、`.onion.png`、`.gif`
- 导出：`/Users/a1212/Projects/prax-coldstart2/art/prax/export/atlas.png`、`atlas.json`、`atlas.tres`
- 风格包 v6：`/Users/a1212/Projects/prax-coldstart2/art/prax/style.md`

结论：第二轮结束（2026-12-01）。上一轮的修补里，bake、尺寸写进 bake 行、地砖平面图视角都生效了；"直接要试做"时的交代来得太晚。新功能里 seq、bake、onion、export --godot 都被用上，explore/matrix/narrow/turn 这次用不着（用户没要选风格、没有 3D）。下一轮可以看：用户说"不知道要什么风格"时会不会走 explore。
