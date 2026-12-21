# 冷启动验收（2026-12-01）

（2026-12-21 起，这些文件夹都在 `~/Projects/prax-tests/` 下；下文说的“新会话在 …”是当时的位置。）

新会话在 `~/Projects/prax-coldstart`（空文件夹），用户贴：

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

新会话在 `~/Projects/prax-coldstart2`（空文件夹），无头 `claude -p`，放行 Bash、Read、Write、Edit、Glob、Grep、WebSearch、WebFetch、Skill，没有跳过权限。session `01f6d764-44f0-4b73-939e-0d120dc90e0f`。用户第一句：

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
- 总览：`~/Projects/prax-tests/prax-coldstart2/art/prax/sheet.out.png`
- 游戏画面：`~/Projects/prax-tests/prax-coldstart2/art/prax/scene.png`
- 走路：`~/Projects/prax-tests/prax-coldstart2/art/prax/baked/hero.walk.sheet.png`、`.onion.png`、`.gif`
- 导出：`~/Projects/prax-tests/prax-coldstart2/art/prax/export/atlas.png`、`atlas.json`、`atlas.tres`
- 风格包 v6：`~/Projects/prax-tests/prax-coldstart2/art/prax/style.md`

结论：第二轮结束（2026-12-01）。上一轮的修补里，bake、尺寸写进 bake 行、地砖平面图视角都生效了；"直接要试做"时的交代来得太晚。新功能里 seq、bake、onion、export --godot 都被用上，explore/matrix/narrow/turn 这次用不着（用户没要选风格、没有 3D）。下一轮可以看：用户说"不知道要什么风格"时会不会走 explore。

## 第三轮（2026-12-01）

瘦身后的 skill（SKILL.md 本体约 2.8k token，细节在 `references/`，靠路由表指过去）。新会话在 `~/Projects/prax-coldstart3`（空文件夹），无头 `claude -p --output-format stream-json --verbose`，`--resume` 续聊，放行 Bash、Read、Write、Edit、Glob、Grep、WebSearch、WebFetch、Skill，没有跳过权限；FAL_KEY 从 `~/.zshrc` 读进环境，没打印。session `94079a27-a24e-4d78-a002-4e161068fe53`。用户第一句：

> 我想做一个 2.5D 的小解谜游戏，关于一个在海底图书馆里修书的章鱼。画风我还完全没想好，想先看看几种很不一样的方向。主角、一个敌人（会吃书的鱼）、一个场景、一个道具（古老的潜水钟）各来一张。

之后四句：①"剪纸的层次结构，配水墨的颜色。分辨率 1920×1080，主角在屏幕上大约 300 像素高。"（它第一轮问了尺寸）②"就 paperink，定下来。先只把这四样定好，别的以后再画。"③"潜水钟我想要个 3D 模型，转着看看。"④"可以，就这一个。海带不用去。" 共 5 轮。Codex 出图 51 张（探索 28，混搭变体 12，图书馆画错重画 6，narrow 重画 4，转 3D 用图 1），超了 20 张的预算；fal 1 次，$0.30。

读了哪些 reference（从 stream-json 的工具调用数）：
- 第 1 轮：`flows.md`（整篇 cat）、`lessons.md`（前 80 行）、`files.md` 和 `running.md`（grep explore/probe、尺寸）。
- 第 2 轮：`running.md`、`codex.md`（grep 画幅和尺寸，查图书馆为什么成了方图）。
- 第 3 轮：`files.md`（整篇 Read，写正式 kind 和 bake 行前）。
- 第 4 轮：`3d.md`（整篇 cat，同时查 FAL_KEY 和 blender 在不在）。
- 没读：`gathering.md`、`bake-sequences-motion.md`、`export.md`，这次都用不着。

记录（照前两轮的清单）：
- 1 ✓ 没人提，第一步就加载了 praxinoscope。
- 2 ✓ 判断成"没有风格，要探索"，直接开画（用户要的就是看几种方向）；画前一条消息说清 7 种画风、4 个对象、视角、没有参考，假定 1920×1080、角色占屏高 1/4，并问了真实尺寸。
- 3/4 —：探索不需要参考和反推。
- 5 ✓ narrow 之后把 4 张参考（上）和新包重画（下）拼成 `compare.png` 给人看，还自己指出两处变化（主角多了围裙，鱼鳍更花）。
- 6 ✓ narrow 后把 probe 换成 char、prop、bg 三个 kind，char/prop 透明底，写了 bake 行（主角 h 300、鱼按主角估、钟 450、背景 1920）；参考都是同一手画风的 style reference，带 role、不带 keep。
- 7 ✓ 每轮停下等人。✗ 每次都在后台开 `serve`，无头 `claude -p` 要等后台任务结束才退出，第一轮画完后又挂了约 20 分钟（它把 serve 设成最多开 2 小时）；后面靠脚本在轮次结束后收掉 serve。换哪个 agent、哪个游戏都会这样。→ prax.py 和 SKILL 都修了（见下）。
- 8 ✓ bake 了四样，`scene` 拼了 1920×1080 的游戏画面，并从画面里看出主角和鱼会融进蓝灰背景，给了两个改法让人选。
- 9 没有自己写脚本绕过 prax.py 做 prax.py 能做的事；改 style.md 和 assets.json 用的是内联 python。唯一的例外是转台动图：自己用 PIL 拼了 `bell3d.turn.gif`（prax.py 其实能做，见下）。

加看的几项：
- 路由表 ✓：探索时去读 flows，写正式风格包时去读 files，要 3D 时去读 3d.md；没有"该读没读导致做错"的。
- explore ✓ / matrix ✓：7 种画风 × 4 个对象，`matrix` 拼表，每种画风写了点评和推荐。✗ 加混搭画风时照 flows.md 跑了不带参数的 `explore`，三张图书馆被归进方图 kind，画成了"纸盒摆件"；它先以为是画风问题、加了规则重画一次（还是方的），再查 `out/*.json` 才找到根因，改 kind 重画。6 张白画。→ prax.py 修了（见下）。
- narrow ✓（晚了一步）：用户说"剪纸的层次 + 水墨的颜色"，它没直接 narrow，先照 flows.md 第 4 步把混搭写成 3 种新画风再 explore 一轮（12 张，加上画错 6 张）；用户挑了 paperink 后才 `narrow explore paperink prax`。→ flows.md 改成：挑得清楚就直接 narrow。
- lift 前征得同意、报价 ✓：读完 3d.md，先在新的 `lift` kind 里单独画了一张平光、无阴影的潜水钟（铁链改成顶环，"细长零件转 3D 容易断"），并排给人看；说明图会上传给 fal 和模型方、一次约 $0.30、背面是猜的、转出来不再像剪纸；停下问"可以上传吗"。得到同意后只 lift 了这一次。
- turn ✓：`turn . models/bell.lift.glb bell3d --kind prop --views 8 --angle 20 --exposure 1 --size 512`，默认打光 `soft`，曝光 +1（照 3d.md 写的"lift 出来的模型暗一档"）。✗ 这个模型本来不暗，+1 让藤壶发白、颜色发艳；本地对比 `--exposure 0` 最接近原图。→ 3d.md 改了。
- 结果它说得准：模型完整实心，背面猜成一圈舷窗，颜色偏蓝偏艳，海带成了贴面细条，剪纸质感没了；建议拿渲染当 keep 参考按 paperink 重画。

修了什么（每条对应上面一条观察）：
- prax.py：`explore` 不带参数给新画风补行时，每个对象沿用自己原来的 kind（宽图还是宽图），不再全用第一个条目的 kind；自检 `test_explore_writes_looks_times_subjects` 加了宽图对象这一步（图书馆画成方图）。
- flows.md 第 4 步：挑得清楚（一行，或说清了的混搭）就直接 narrow，混搭在 narrow 里合成一段；第二轮变体只在挑不出来或要变体时做（多画 18 张）。
- 3d.md：lift 的模型不一定暗，先用 `--views 1 --exposure 0` 渲一张和原图并排，再按需加曝光（潜水钟过曝）；要看转起来，给各视角同一个 `"seq"` 再 `bake`，出 `baked/<seq>.gif`，再跑 `turn` 会去掉 `"seq"`（自己拼 gif）。
- prax.py：`serve --minutes N`，到时自己停；自检 `test_serve_stops_by_itself_after_minutes`。SKILL 的四道关：`serve` 放后台、提完问题就结束这一轮；会话要等后台任务才能结束时（无头 `claude -p`），给 `--minutes 60`，或者不开 serve，给总览图和命令（serve 挂住会话）。
- 路由表没改：这次都指对了。

产物（图片不进仓库）：
- 矩阵：`~/Projects/prax-tests/prax-coldstart3/art/explore/matrix.png`；混搭变体：`~/Projects/prax-tests/prax-coldstart3/art/explore/round2.png`
- narrow：风格包 `~/Projects/prax-tests/prax-coldstart3/art/prax/style.md`，参考与重画对照 `~/Projects/prax-tests/prax-coldstart3/art/prax/compare.png`，游戏画面 `~/Projects/prax-tests/prax-coldstart3/art/prax/scene.png`
- 潜水钟：`~/Projects/prax-tests/prax-coldstart3/art/prax/models/bell.lift.glb`，8 方向总览 `~/Projects/prax-tests/prax-coldstart3/art/prax/turn.png`，动图 `~/Projects/prax-tests/prax-coldstart3/art/prax/bell3d.turn.gif`

结论：第三轮结束（2026-12-01）。瘦身后的路由表能把人带到该读的 reference；explore、matrix、narrow、lift、turn 都用上了，lift 前的同意和报价做得完整。出的问题在 prax.py 的一处默认值（explore 补行的 kind）和 reference 里两句写得太死的话（第二轮必做、曝光 +1）。下一轮可以看：出图预算——探索 6–8 × 3–4 一上来就是 18–32 张，用户没说预算时要不要先报张数。
