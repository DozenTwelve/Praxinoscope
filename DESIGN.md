# Praxinoscope 设计

记录日期：2026-11-30。

## 是什么

一个 agent skill：把 Codex 当成图像生成器，给游戏批量出风格统一的图。Claude（或别的外部模型）指挥 Codex，Codex 也能自己指挥自己。先给自己用，以后可能开源。

只管出图：生成、风格统一、存放和管理。图怎么嵌进游戏不管。

风格由用户自己定。DarkPattern 的木刻风只是一个例子，不是默认值。

不是"给一张人物图、换件衣服"那类修图工具。要解决的是游戏美术素材的问题：一个项目几十到几百张图怎么风格统一、怎么管理，以及**让用户很快看到素材放进游戏里是什么样**（预览，不是嵌进引擎）。

卖点之一：很多人的 Codex 订阅额度根本用不完，这个工具把闲置的额度变成游戏素材。

以后要考虑：Blender，以及 2D 图转 3D 模型（例如 RE 的角色是 3D 模型渲染成精灵图）。第一版不做，但清单的设计不能把素材限定死为一张 PNG。

## 为什么自己做

GitHub 上已经有很多"让 agent 调 Codex 出图"的工具（2026-11-30 查过）：

- [agent-sprite-forge](https://github.com/0x0funky/agent-sprite-forge)：一张定稿的角色图，做成全套动作。互补，不重做。
- [codex-image-in-cc](https://github.com/gmlxo76/codex-image-in-cc)：用风格参考出图，加批量清单。只有一层参考，没有能跑一整夜的队列和账本。
- [claude-skill-codex-imagegen](https://github.com/JunSeo99/claude-skill-codex-imagegen)：借它的精简子进程，关掉技能目录、换成很短的出图指令。
- [aldegad/image-gen](https://github.com/aldegad/image-gen)：借它的做法，图从会话记录里解码，不信模型自己报的路径。

没人做全的是这几样：一个项目一份长期有效的风格包、两层参考、能跑一整夜的队列、按实际使用尺寸检视、清单加账本、每批写教训。

## 核心：变与不变

用户 2026-12-01 总结：要解决的就是一组素材里**什么不变、什么变**。

每一张参考图都是同一个关系："从那张图继承这几样，其余的变"。差别只在继承什么：

| 关系 | 不变 | 变 |
|---|---|---|
| 风格参考（画风统一） | 线、颜色、平涂、刻法 | 主体，参考图里的东西一样都不要 |
| 脸部模板（模板统一） | 底脸的构造 | 头发、配饰、表情、衣服 |
| 角色的姿势 | 脸、发型、衣服、比例、细节 | 姿势，轮廓要明显不同 |
| 表情差分 | 除了脸以外的一切，包括位置和大小 | 脸 |
| 只改一处 | 除了 X 以外的一切 | X |
| 背景的时间差分 | 构图和每一样东西 | 光、天色 |
| 帧序列 | 不动的部分，逐笔照抄 | 要动的那几处 |
| CG | 每个角色的身份、场景的画法 | 构图、动作 |

所以清单里每条参考关系都写两张清单：`keep`（不变）和 `change`（变）。

- 提示词：由这两张清单拼成"保持……完全一样，只改……"。
- 机械检查：只量 `keep` 的部分，比如表情差分量轮廓偏移，帧序列做 pin。
- 人的否定：基本都是"有一样东西本该不变，却变了"。Wojak 的底脸就是一例，DarkPattern 里"姿势图丢了身后的石环"也是。补进 `keep`，风格包升一个版本。
- 参考图的内容漏进新图，是反过来的错：本该变的没变。风格参考要明确写"主体不继承"。

## 体量（硬线）

不做成大工程。第一版的上限：

- `SKILL.md` 约 200 行：进入点判断、三段流程、参考图用法、经验库。流程靠文字讲给 agent，不写成代码。
- 一个脚本 `prax.py`，约 300 行，只有三个命令：`run`、`check`、`sheet`。依赖只有 Python 标准库加 Pillow。
- 能交给 agent 直接做的，不写代码：
  - 审图：agent 自己看总览图；要 Codex 审，就用一条普通的 `codex exec` 带图提问，提示词写在 SKILL.md 里。不做 `judge` 命令。
  - 挑图和淘汰：agent 改清单、把废图移进 `_rejected/`。不做 `pick` / `reject` 命令。
  - 探索、反推风格包、进入点判断：全部是 SKILL.md 里的流程。
- 推迟到第二版：帧序列的对齐和 pin（第一版能出帧序列，但不做对齐）、多后端（2026-12-17 做了）、精简子进程省 token。

超过这个体量之前先停下来问。

## 两类用户，一条路

探索阶段的产出是一份风格包，填充阶段拿它当输入。skill 第一步先读项目，看它处在什么状态，再决定从哪一步进入。判断完跟用户确认一句。

| 项目现状 | 从哪进 |
|---|---|
| 没有图，风格也没想好 | 探索，从头开始 |
| 有几张喜欢的图或参考图 | 探索的"收窄"这一步 |
| 有一批图，风格没写下来 | 反推风格包，然后填充 |
| 已经有风格包 | 直接填充 |
| 只想给已有的图补姿势、补帧、改一处 | 直接做变体 |

判断的依据：素材目录、图片的数量和尺寸、有没有清单或风格包、设计文档里关于美术的部分。

### 探索（不知道自己要什么）

1. 问几个问题：游戏类型、参考过的游戏、画面里最重要的东西、在什么尺寸上显示。
2. 撒图：同一组主体（主角、一只怪、一件道具）画成 6 到 12 种差别很大的风格，拼成一张对比图。
3. 收窄：在选中的方向上做变化，比如线条粗细、颜色多少、写实还是夸张，再出一轮对比图。
4. 拿底稿反复改，用"只改一处"的办法。
5. 定稿，写成风格包。
6. 压力测试：用这个风格包画 5 到 10 个不同类型的东西（人、怪、道具、背景、图标），在实际显示的尺寸上看能不能撑住，过了才进入填充。

### 反推风格包（已经有一批图）

1. 从现有的图里挑 3 到 6 张当标杆，agent 先挑，用户确认。
2. 量出硬规格：画布尺寸、底色、留边、主体占比、游戏里实际显示多大。
3. 写风格描述：Codex 看标杆图写一版，Claude 改一版。
4. 验证：用新的风格包重画 2 到 3 张已有的图，跟原图摆在一起比，看不出差别才算锁住。

### 填充（风格已定，缺内容）

清单、生成、机械检查、Codex 审图、总览图、挑图、记账，每批结束写一节教训。

## 人在哪几处拍板

agent 不能自己判断"像不像这一家"。doomer 实验里鼓手 v2 画法对了，agent 觉得过了，用户一眼看出"不是这个系列的感觉"，原因是这个系列共用同一张底脸，agent 没看出来。所以流程里有固定的几道关，agent 在关口停下，给人看总览图或预览截图，人说了算：

1. **进入点**：agent 判断项目在哪一步，人确认。
2. **定风格**：探索时人从对比图里挑；反推时人确认标杆图和风格包。
3. **试产**：每类素材先出一小批，人看过总览图和预览截图再放量。
4. **抽查**：放量以后按家族出总览图，人扫一眼。

两道关之间 agent 自己跑：出图、机械检查、按风格包自查、重画明显不合格的。

人的每一句否定都要变成风格包里的一条规则，风格包升一个版本，再重画，新旧对比。例如"不是这个系列的感觉"变成了"所有角色都从同一张底脸改出来"。

## 风格统一有两种

- **画风统一**（DarkPattern）：同一个刻工、同样的线条，每只怪长得都不一样。风格参考要写"不要画参考图里的东西"。
- **模板统一**（Wojak 家族）：所有角色都是同一张底脸的变体。参考图要写"就是这张脸，只改头发、配饰、表情、衣服"。

反推风格包时先判断是哪一种，写进风格包。

## 风格包

一个项目一份，`styles/<名字>/`：

- 风格前缀、每类素材的结尾段、变体模板、参考图说明段。
- `anchors/`：3 到 6 张标杆图。
- 硬规格：画布尺寸、底色、留边、主体占比。
- 在多大尺寸、什么底色上看，例如"缩到 240 像素高、黑底"。原图好看不算数。
- 策略：模型只画什么，程序做什么。例如 DarkPattern 只让模型画黑白线稿，二值化和上色交给程序；RE 只让模型画在品红底上，程序抠图。
- 版本号：每张图都记下用的是哪一版风格包。

## 清单

核心字段：`id`、`kind`、`subject`、`of`（我是谁的变体）、`ref`（覆盖默认标杆）、`ar`（画幅比例）、`status`。

每张图另外记：最终发出去的完整提示词、风格包版本、出图后端、调用日志里对应的那一行。项目自己的后处理参数原样传给钩子脚本，核心不去理解它们。

## 变体

只靠一个通用机制：一条清单可以拿另一条的产出当参考（`of`）。

- **单张**：带风格参考。
- **姿势**：拿自己的图当身份参考，"同一只，只换姿势，轮廓明显不同"。
- **只改一处**：拿成品当参考，提示词把整只重述一遍，再写"只改 X"。
- **帧序列**：待机或动作的中间帧，分开写"要动的"和"绝不能动的"。出图后对齐：在缩放和平移上找墨迹重合最多的位置，不按外框对。再做 pin：密度变化小的地方沿用第 0 帧的像素。最后出对比 gif 或录像给人看。

## 命令（`prax.py`）

- `run`：读清单并行出图，每条出 N 张候选。每张在空目录里单独跑。支持断点续跑；连续失败 3 次判定额度用完，等待后再试；安全拒绝的记进日志。
- `check`：机械检查，不调用模型。尺寸和比例、主体有没有碰边、留边。
- `sheet`：总览图，按实际使用的尺寸和底色画，标杆图放在最前面。

出图的调用只有一个入口（`run`），2026-12-17 起后面接四个后端，见最后一节"多后端"。

## 经验库

- 通用的写进 SKILL.md：
  - 参考图会把内容带过来，风格参考要挑跟主体不相干的图。
  - 两张参考图要分别写明各拿来干什么。
  - 姿势图会丢东西，不动的部分要重说一遍。
  - 透明的壳要写明轮廓是合上的。
  - 写意象就会得到意象。
  - 安全系统拒绝时去掉身体部位的说法。
  - 横着的主体用 3:2 画幅。
  - 想好这件事是不是必须让模型画，用程序做会不会更合适。
- 项目自己的经验写在项目里，每批结束追加一节。

## 已知的 Codex 细节

- `codex exec --skip-git-repo-check --sandbox workspace-write --image=ref.png "<话>"`：用 `--image=`，`-i` 会把提示词也当成图片吃掉。
- 一张一两分钟，方图输出 1254×1254。
- Plus 额度多路并行时容易用完，一次并行两三路。额度断掉时图可能已经画出来了，留在 `~/.codex/generated_images/<会话>/` 里。

## 测试

不用 DarkPattern 的素材测试，DarkPattern 已经看得太多了。用户会给新的例子。

第一个测试项目：一个最简单的 galgame（用户 2026-11-30 定）。正好覆盖几类核心需求：
- 角色立绘：同一个角色的多个表情和姿势，是"身份参考"变体最典型的用法。
- 背景：同一个地点的白天、黄昏、夜晚，是"只改一处"的变体。
- 预览：背景加立绘加对话框，按游戏分辨率拼成一张"游戏截图"，不需要引擎。

## 先验证

让 Codex 看图审风格能不能审准，还没验证过。审得准，就在 SKILL.md 里写成一个常规步骤；审不准，就只靠人看总览图。

## 规则放哪（2026-12-01）

- 用户对某个游戏说的"不"（地面要暗、要正俯视、脸要更 Wojak）是口味，只进那个项目的 `style.md`。
- SKILL.md 只收 Codex 的脾性和写提示词的手法（地砖接不上、高东西会斜、俯视走路帧没差别、"照旧"不够要重述），换个游戏也成立的才进。

## 路线图（2026-12-01 重排，用户定了范围）

产品是 skill（`SKILL.md` + 脚本）。不是游戏，也不是素材；`test/` 下的四个项目只是测 skill 的夹具，不再打磨。体量线放宽（原来的"SKILL 约 200 行、脚本约 300 行"太简陋），新线等第一批做完再定；每个功能都要能说出是哪个测试需要它。

**v1 已有**：`run`（并行、续跑、等额度、被拒不重试）、风格包 + keep/change、`check`、四道人工关、`sheet`、`scene`、`out/<id>.json`、`log.tsv`、`_rejected/`、`status`。

**要做**
1. 后处理 `bake`：风格包里每类素材一行规格（尺寸、色板、透明切、无缝、光效压黑、裁外框）。neon 和 DarkPattern 都手写过同一套。
2. 素材库页面 `index`：本地网页，按家族列，每张看提示词、参考图、风格包版本、新旧、废图和原因。
3. `run --stale`：风格包改了以后重画旧图。
4. 清单检查：参考图找不到、多张参考图没写 role、重复的参考图（老板娘第一版就有）。
5. ~~帧序列做全~~（2026-12-01 做了，见下面"第 5 项的决定"）：对齐、钉住不动的部分、精灵表、动画预览，程序生成的动作（晃身体、换色）。
6. ~~导出给引擎~~（2026-12-01 做了，见下面"第 6 项的决定"）：图集 + 元数据。
7. 3D：Blender（本机已装，`/opt/homebrew/bin/blender`），2D 转 3D 多半要用外部 API（用户）。先查 GitHub 和各家 API。（2026-12-01 调研写在 `review/3d.md`；3D 转 2D 的 `turn` 做了，见下面"第 7 项的决定"；2D 转 3D 只有建议：先接 fal.ai。）
   - 7b（用户 2026-12-01 定）：2D 转 3D 接 fal.ai，用户有密钥，回来给。密钥只走环境变量 `FAL_KEY`，不进仓库、不进日志、不写进 out/*.json。2026-12-01 实测：新账户充了 $10，后台显示余额，但网页和 API 都拒（"User is locked. Reason: Exhausted balance."），Discord 上别的新用户同时也报了，是 fal 那边的事。客户端遇到 locked 或余额不足：一次就停，不重试，告诉人去 billing 或找 fal 客服。默认的 API 密钥查不了余额（`/v1/account/billing` 要 BILLING 权限）。2026-12-01 做了 `lift PROJECT ID`（`0d333a8`）：`out/ID.png` 缩到 1024 后以 data URI 提交到 fal 队列，轮询完成后下载 `models/ID.glb`，`models/ID.json` 记端点、参数、request_id、源图 sha1 和估价；密钥用 `curl -K -` 从 stdin 传，不进命令行参数、文件和输出；只提交一次，被锁或余额不足就停；超时给出 `--resume`；源图重画后 `status` 报模型过时。`--resume` 现在按提交时记下的源图 sha1 和参数归档（`models/pending/<id>.json`）。还没做：没有 `texture_size` 参数。
   - 7c（用户 2026-12-01 定）：后面做 3D 要参考 Blender 官方的做法。官方的是 Blender Lab 的 MCP 服务（`projects.blender.org/lab/blender_mcp`，GPL3+，要 Blender 5.1+，本机是 5.3）：插件跑在开着的 Blender 里，MCP 服务经 TCP 转发；工具有查 API 文档、看场景、`render_thumbnail_to_path`/`render_viewport_to_path`、`execute_blender_code`（官方说是最后手段）。它的 `mcp/blmcp/data/prompts.yml` 是给模型的规矩（先看场景再改、不要猜缺的值、先设好 mode 和选中对象、bmesh 改完要写回），`data/api`、`data/manual` 是随包的 bpy 文档。照这些改 `turn.py` 的写法和 SKILL.md 的 3D 段落；GPL 代码只参考，不抄进来。没有官方 SKILL.md。用户另给了 [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills)（社区的，不是 Blender 基金会出的；MIT，3.7k 星，28 个 skill，在 Blender 5.3 上测过；带 MCP 时在开着的 Blender 里干活，不带就后台跑）。MIT 许可，代码可以改了用，注明来源即可，是实际要照着做的参考：`blender-rendering`（色彩变换：AgX 是默认，要和像素值对得上的图形输出用 Standard；整体亮度靠 exposure 调，不靠灯光功率）、`blender-lighting-lookdev`、`blender-stylized-npr`（平涂和卡通）、`blender-core`（5.x 的 API 规矩）。以后接 fal 模型的绑骨和动作看 `blender-character-rigging`、`blender-animation`，减面看 `blender-game-optimization`，出引擎看 `blender-export-pipelines`、`blender-asset-qa`。（2026-12-01 `turn` 的打光和写法照这些改了，见"第 7 项的决定"的"打光"一条，实测在 `review/3d.md` 最后一节。）
8. ~~探索~~（2026-12-01 做了，见下面"第 8 项的决定"）：画风 × 主体自动写清单、拼对比矩阵、收窄成风格包。
9. ~~形态 B~~（2026-12-01 做了，见下面"第 9 项的决定"）：Codex 自己读 SKILL.md 跑。
10. ~~冷启动验收~~（2026-12-01 两轮，记录在 `review/coldstart.md`；形态 B 一轮在 `review/formb.md`）：装进 `~/.claude/skills`，新会话、新的小项目，只靠 SKILL.md 走一遍。
11. ~~README~~（2026-12-01，`README.md`，英文）。仓库仍是私有，公开与否用户定。

### 第 5 项的决定：帧序列（2026-12-01）

- **声明**：资产上加一个可选字段 `"seq": "<序列名>"`，同名的资产按清单顺序就是帧序，第一条是第 0 帧；每帧可选 `"ms"`（默认 125）。不另开一个"序列"对象，也不靠命令行传 id：bake、status、serve 都从清单里按 `seq` 分组。同一序列必须同一 kind（lint 报错），因为整组只用一条 bake 规格。
- **对齐**：对第 0 帧的墨迹（alpha；不透明图用和角落颜色的差）求软交并比最大的缩放和平移，粗到细三层（1/16、1/4、1/2），缩放 ±10%，平移约 ±1/8 画面。一张 1254 方图约 2 秒。不按外框。
- **pin**：块边长 = 长边的 1/64（比 1/48 格的像素画一格还细）。块内平均差 < 32/255 算不动，且 8 邻也不动才用第 0 帧的像素。依据 neon 走路帧：对齐后真不动的块差在 10 以内，真动的块在 100 以上，32 在两堆之间；8 邻条件让接缝不穿过动的部分。
- **整组 bake**：对齐、pin 之后用所有帧的并集外框裁，同一个缩放，`bake_one` 关掉单张裁切。产物 `baked/<id>.png` 每帧一张，外加 `baked/<seq>.sheet.png/.sheet.json/.gif/.onion.png`。json 中性：每帧矩形、id、ms、锚点（第 0 帧墨迹的底边中点，对齐后每帧同一点）。第 6 项在它上面做。
- **程序动作** `motion`：不进清单，命令直接写 `baked/<名>.*`，serve 扫 `baked/*.sheet.json` 也能播。（2026-12-21 起仍不进清单，但 sheet.json 里的 `made_from` 记下来源，见最后一节。）`--bob` 以脚底为定点压扁再回来；`--swap` 精确换色，所以要在 bake 过（压了色板）的图上用。
- **neon 实测**：单张 bake 时 4 帧的缩放是 4.29 到 5.17（每 100 原图像素对应的成品像素），帧间大小跳 20%；整组 bake 只有一个缩放、帧都是 27×40。和第 0 帧不同的像素：单张 bake 79/63/79%，整组 72/35/63%。walk2、walk4 只 pin 住 7%、13%：Codex 把整个人重画了（walk2 的头大了约 19%），对齐救不了，bake 会对 pin < 20% 的帧报警，叫人看洋葱图重画。
- **已知局限**：按墨迹重合找缩放，姿势收拢的帧会被放大（walk2 被放大 11.6%，方向反了）。爆炸这类本来就该变大的序列不该对齐：bake 行写 `"align": false`，只留共享外框和共享缩放（第 6 项时补上）。

### 第 6 项的决定：导出给引擎（2026-12-01）

- **命令** `export PROJECT [--out DIR] [--max 2048] [--pad 2] [--extrude 1] [--godot 1]`，默认写进 `PROJECT/export/`。输入是 `baked/`：清单里每张单图的 `baked/<id>.png`，加上 `baked/*.sheet.json` 的每一帧（清单的序列和 motion 做的都算；motion 的来源图后来被拒或重画了就不收）。画了没 bake 的逐条报 `NOT BAKED`（kind 没有 bake 行也说明），baked 比 out 旧的报 `STALE BAKE`，都照常导出其余的。
- **格式只做一种：TexturePacker JSON（hash）**。查过源码（2026-12-01，pixijs dev 的 `Spritesheet.ts`、`spritesheetAsset.ts`，phaser master 的 `JSONHash.js`）：
  - Pixi 读 `frame`、`rotated`、`trimmed`、`spriteSourceSize`、`sourceSize`、`anchor`（不读 `pivot`）、顶层 `animations`（名字 → 帧名数组），多页靠 `meta.related_multi_packs`（相对 json 的路径数组）；`meta.image` 相对 json 所在目录。
  - Phaser 读 `anchor || pivot`，不读 `animations`、不读多页（每页单独 `load.atlas`），顶层其他键放进 `texture.customData`。
  - 两家都不读 `duration`；它是 Aseprite 导出的写法，留着给要的人。
  - 所以每个序列帧同时写 `pivot`（TexturePacker 自己的键）和 `anchor`（Pixi 的键），值是 sheet.json 的 anchor 除以帧宽高。单图不写 pivot，用引擎默认。不旋转、不裁边（bake 已经裁过），`trimmed: false`。
- **打包**：shelf，按高度从高到低，先放进第一个放得下的页；一个序列整组放进同一页（Pixi 的 `animations` 只在本页的帧里找）。不追求省空间：neon 44 张出来是 2011×141 的一长条，引擎照样读。单张比 `--max` 大直接报错。
- **extrude 全部做，默认 1 像素**：本来只有无缝地砖和最近邻的像素图需要，但给每张图都 extrude 没坏处，只多几个像素，省掉一条"哪些图要"的判断。
- **Godot 4**：`--godot 1` 每页写一个 SpriteFrames `.tres`，每个序列一个动画，每帧一个内嵌 AtlasTexture；`speed` = 1000/第 0 帧 ms，`duration` = 本帧 ms/第 0 帧 ms。约 20 行，所以做了。贴图路径写成相对 .tres 的 `atlas.png`。本机没有 Godot，没在 Godot 里实际打开过。单图不进 .tres。
- **不做其他引擎**（Unity、Cocos、Defold……）：TexturePacker JSON 是事实标准，各家都有现成的导入插件，再写一种格式只是重复。
- **验证**：neon（像素图 + 走路序列）和 cards（480×672 的卡，`--max 2048` 分成 3 页）都导出过；一个 PixiJS 页面从 CDN 加载导出的 json，播 `char.suit.walk`、摆几张单图，截图确认能读。

### 第 8 项的决定：探索矩阵（2026-12-01）

- **画风写在哪**：`style.md` 里每种画风一节 `## look: <短名>`，一段话。清单条目带 `"look": "<短名>"`，`prompt()` 把这段话以 `Art style: …` 接在主体后面。画风只写一次，不进清单。
  - 选这个而不是"每种画风一个 kind"：kind 是画面格式（比例、构图），探索时所有格子共用一个；把画风塞进 kind 就得为 8 种画风各抄一遍格式。
  - 也不在 `load` 里展开"一条主体 × 所有画风"：那样清单里的 id 和文件里的不一致，serve、verdict、stale 都要跟着懂展开。现在 `explore` 直接把 32 条写进 `assets.json`，其余命令照常读。
- **stale**：prompt 里含这一节的文字，所以改一种画风只让那一行的 prompt 变，`stale` 不用改就只报那一行。地铁 32 条转成新格式后 prompt 和原来逐字相同（拆分点就是原来的 `" Art style: "`），转完 `status` 全是 ok。
- **`explore PROJECT [--kind K] [--subject NAME="…" …]`**：每个 `## look:` × 每个主体写一条 `<look>.<subject>`，已有的只更新主体文字和 look。不给 `--subject` 就用矩阵里已有的主体，所以加一节新画风再跑一次就多一行。画风名和主体名只许字母数字 `_-`（它们拼成 id，点号会拆错）。`lint` 报清单里引用了不存在的 look。
- **`matrix PROJECT OUT.png [--h 240]`**：行是 look（`style.md` 的顺序），列是主体（清单里第一次出现的顺序），左边写画风名，上面写主体名。没图的格子是一块暗灰，写"not drawn"/"BLOCKED"/"no entry"，后面的格子不挪。没复用 `sheet`：它跳过没图的项、按宽度折行，网格两样都不能做；只复用了 `font` 和"灰底衬透明"的做法。列宽取这一列最宽的图，横版图也放得下。地铁：8×4，和原来 `review/subway-matrix.png` 逐格比（缩到 24×24 求平均差），每格都和自己对应的那格最像，最大差 0.6/255。
- **serve**：清单里有 look 时页头多一个"looks × subjects / by family"切换，默认矩阵：表格，行 look、列主体，空格子留空；其他条目照旧按家族列在下面。
- **`narrow PROJECT LOOK[,LOOK] NEWDIR`**：收窄进一个新文件夹，探索项目原样不动。
  - 为什么另开文件夹：`## style` 一改，探索里 32 条全部 stale，而且探索用的 kind 是"概念测试图"，不是游戏的 kind。
  - `NEWDIR/style.md`：`## style` = 探索的 `## style` + 选中画风的段落；两种画风（"A 的线条加 B 的颜色"）两段都放进去，文件头写明要先合成一段。其他节（kind、setting）原样抄过去，`## look:` 不抄。文件头写来源、版本和还要做的事（显示尺寸、换成游戏的 kind）。
  - `anchors/<look>.<subject>.png`：选中那几行已画出的图。
  - `assets.json`：把那一行的主体用新风格包重画一遍，每条拿同一行里**下一个主体**的锚图当风格参考（不同主体，内容不漏），多种画风就每种一张、各写 role。重画出来和锚图摆一起，就是"定风格"关：只靠这段文字加风格参考能不能画回这个味道。
  - 产出能 `load`、`lint` 无错无警告（自检里有）。
- **没做**：从矩阵里点选一行直接收窄（页面只看不改，收窄是 agent 跑命令）；`matrix` 不读 `baked/`，只看原图。

### 第 7 项的决定：3D 转 2D（2026-12-01）

调研和建议在 `review/3d.md`。这一版只做 3D 转 2D；2D 转 3D 先不写代码，建议下一步接 fal.ai。

- **命令** `turn PROJECT MODEL.glb NAME --kind K [--views 8] [--angle 30] [--ortho 1] [--size 512] [--action Walk] [--fps 12]`。`prax.py` 只管文件：写 job.json，跑 `blender -b --factory-startup -P scripts/turn.py -- job.json 临时目录`，把 `v<方向>_f<帧>.png` 搬进 `out/`。`turn.py` 不知道 Praxinoscope 的任何格式，单独也能用。
- **相机**：相机和两盏平行光挂在一个空物体上，转的是这组，不转模型，所以每个方向在画面上的受光一样（主光在左上）。第 0 方向看模型正面（glTF 的 +Z）。取景按模型**全部动作**每一帧的包围盒算一个圆柱：正交时宽 = 直径，高 = 高度·cos 俯角 + 直径·sin 俯角，再留 4%；透视按外接球算距离。所以一个模型的静止、走、跑、所有方向共用一个缩放和地面点。只按本次动作取景的话，静止图比走路图大一圈（Fox 实测）。
- **id**：`NAME.<方向>`，有动作时 `NAME.<动作>.<方向>.<帧>`，序列名就是去掉帧号，每个方向一个序列。方向是画面上模型朝哪：1/2/4/8 个方向用 s、sw、w、nw、n、ne、e、se（s 朝着看的人），其他数目用相机角度的三位数。动作帧按 fps 均匀取，循环动作的最后一帧就是第一帧，不重复；每帧 ms 按动作实际长度算（Fox Walk 12fps 得 8 帧 89ms）。
- **"不是 Codex 画的"的标记**：清单条目上的 `"render": {model, action, view, views, angle, ortho, size, fps, frame, light, exposure}`，`out/<id>.json` 里存同一份，外加模型文件的 sha1 和地面点。选字段不选 kind：kind 管的是风格包里的文字和 bake 行，渲染图照样要按 kind bake；一个 kind 里也可以混着画的和渲的。
  - `run`：带 `render` 的条目不画，缺了也不画；`--stale` 不把它们挪去 `_rejected/`，只提示"重新跑 turn"。
  - `stale`：不比提示词（没有）。清单的 `render` 和 json 的不一样（改了相机或打光）报 "render settings changed"；模型文件 sha1 变了报 "model changed"；模型找不到也报。sha1 按（路径、修改时间、大小）缓存，serve 反复刷新不重算。拿渲染图当 `keep` 参考的条目，照旧按 `drawn` 时间判"重画过"，不用改。
  - `serve` 的 "accept" 对渲染图不起作用（它记的是提示词）；要更新就重跑 `turn`。
  - 同一个 NAME 和动作再跑一次 `turn`：先删掉清单里旧的那组（按 `render.action` 和 id 前缀），再追加新的；id 和手写的条目撞了直接报错。
- **bake**：渲染图的画面就是相机的画面，所有方向、所有帧一样大、地面在同一像素，所以 bake 对它们强制 `"align": false, "crop": false`：不对齐、不 pin、不按墨迹裁，整幅按 bake 行缩放。顺带：`bake_seq` 以前不管 `crop`，现在 `"crop": false` 也让序列保留整幅。单张图的 bake 输出没变。
- **锚点**：sheet.json 的 anchor 以前取第 0 帧墨迹的底边中点；Fox 8 个方向在 93 到 111 像素之间（俯视 30° 时，离镜头近的脚更靠下），转身时精灵会跳。现在 Blender 算出模型中心正下方的地面点（在转轴上，每个方向同一像素），写进 json，bake 用它当序列的 anchor。Fox 16 个序列都是 (64, 89)。
- **实测**：Fox（glTF-Sample-Assets，CC0 + CC BY 4.0），M1 上 512² EEVEE 约 0.9 秒一张，8 方向 × (静止 + Walk 8 帧 + Run 14 帧) = 184 张，bake、export 直接通过。
- **打光（7c，2026-12-01）**：`--light soft|studio|flat`，默认 soft；`--exposure` 是曝光档数，默认 0。色彩变换一律 Standard（AgX 会压暗、去饱和，flat 要像素对得上贴图，见 blender-skills 的 `blender-rendering`、`blender-stylized-npr`）。
  - 暗的原因（robot `s` 方向，主体平均亮度：原图 130，原来的渲染 68）：一是 bug：5.0 起新建的 world 用节点，`world.color` 不起作用，环境光实际是 0.05，不是写的 0.35（官方随包 API 文档：`World.use_nodes` 5.0 起废弃）；修好后 86。二是 fal 的金属度贴图平均 0.38，半金属反射暗环境，去掉后 100。三是贴图本身：直接显示贴图（flat）是 98，比原图暗约一档（sRGB 里各通道 ×0.75），灯泡眼睛在贴图里是灰的。色彩变换不是原因：turn.py 本来就用 Standard，换 AgX 是 63。
  - studio：原来的主光 3 + 补光 0.8，环境光修好后真的是 0.35。soft：环境光 1.0 + 主光 0.8 + 补光 0.3，均匀、仍有体积，不改材质。flat：每个材质的 Principled 换成 Emission，接原来 Base Color 的输入，Alpha 有连线或小于 1 时混一个 Transparent；没有灯。
  - 默认改成 soft：三个 fal 模型和 Fox 上，studio 都比贴图本色暗（robot 86 对 98），主光从左上来，朝镜头的面偏暗；soft 和贴图本色差不多或略亮，游戏精灵要先看得清颜色。要更有立体感用 studio。
  - `--exposure 1`：lift 出来的模型比原图暗约一档，flat 加一档后 robot 132 对原图 130，chest 103 对 106（颜色也对得上）。不默认加：Fox 这种正常贴图会过曝；女站务员原图本身就暗（44），贴图 39。
  - 写法照官方规矩改的（只改相关的）：开头 `read_factory_settings(use_empty=True)` 建空场景，不删启动场景里的东西了；导入失败、模型里没有网格、渲染失败，都带上下文退出（模型路径、对象名、方向和帧、引擎），以前是 Python 报错栈。没改的：只用到导入和渲染两个算子，都不依赖选中和 mode，空场景本来就是 Object mode；读包围盒前 `frame_set` 已经更新 depsgraph，算地面点前有 `view_layer.update()`。
- **没做**：卡通着色、描边、像素化（交给 bake 的色板或 Codex 重画）；flat 不带 glTF 的自发光（emissive），原图里发光的部分要靠贴图本身；模型正面不是 +Z 时的转向参数；单张静止图在 export 里没有 pivot（画面一样大，引擎默认 pivot 也一致）。2D 转 3D 的 API 客户端后来做了，就是 `lift`。

12. ~~照 EL4CTEO/blender-skills 整理 skill 本身~~（2026-12-01 做了，见下面"第 12 项的决定"；用户："我们可以参考它们不少东西"）。
   - **体量**：它每个 SKILL.md 约 2.5k token，description 不超过 400 字符，细节放在 `references/*.md`，SKILL.md 指到才读。我们的 SKILL.md 约 7k token，description 521 字符。拆成核心 SKILL.md（进入点、四道关、变与不变、清单、命令一览）加 references（探索、帧序列和 bake、导出、3D、Codex 形态、测试里学到的规矩）。
   - **校验**：照它的 `validate_skills.py` 写一个：frontmatter、行数和 token 预算、链接能解析、SKILL.md 里提到的命令在 prax.py 里都有。照 `trigger_check.py` 写一组"该触发／不该触发"的提示词。
   - **打包安装**：`.claude-plugin/plugin.json` 加 `marketplace.json`（`/plugin marketplace add`）；`install/install.sh` 同时装到 `~/.claude/skills` 和 `~/.agents/skills`。
   - **脚本约定**："跑脚本，别读脚本"：每个命令的参数写在 usage 里；给 agent 读的命令（status、check、lint）可以加 `--json`。
   - **仓库**：AGENTS.md（在这个仓库里干活的规矩，CLAUDE.md 指向它）、CHANGELOG、版本号，GitHub Actions 跑 `test_prax.py`。有 Blender 的机器上真跑一次 turn 的测试，没有就跳过。
   - **3D 不重造**：绑骨、动作、减面、导出模型，SKILL.md 指向 blender-skills（装了就用），我们只管"图 → 模型 → 精灵"这一段。

**不做**：游戏、关卡、把测试项目画到满意。（这里原来还写着"多后端，出图暂时只锚定 Codex"，用户 2026-12-17 推翻了，见最后一节"多后端"。）

2b. 挑图并进第 2 项的页面（用户同意）：在浏览器里点要/不要、写原因，回写清单和 `_rejected/`。

### 第 9 项的决定：形态 B（2026-12-01）

- **装法**：Codex 读 `~/.agents/skills/<名>/SKILL.md`（还有 `$CODEX_HOME/skills`）。符号链接 `~/.agents/skills/praxinoscope` 指向仓库里的 `skill/praxinoscope`，和 Claude 那边一样；`codex debug prompt-input` 能看到它进了技能清单，不花额度。
- **出图走会话内（a），不走嵌套 run（b）**：
  - (b) `prax.py run` 里再起 `codex exec`：`workspace-write` 下内层 Codex 一启动就失败（写不了 `$CODEX_HOME`；把它 `--add-dir` 进来、开网络，仍卡在 thread-store 权限）。只有 `danger-full-access` 能跑：一张 45 秒，外层另吃 18 万 token。
  - (a) Codex 在自己会话里用内置工具画：沙箱里就能跑，不用再开会话，参考图直接看。代价是没有并行、没有等额度、上下文越画越长；大批量、过夜仍让人在自己终端里跑 `run`。
- **`take PROJECT ID [IMAGE]`**：不带图打印 `run` 会发的原样提示词和 ref1/ref2 对应的文件；带图把它登记成 `out/<id>.png` 加 json（提示词、风格包版本、refs、时间，`"by": "session"`），log.tsv 记一行。stale、bake、serve 不用改就能接上。写 json 的那段从 `draw` 里抽成 `record`，两边共用。只收 PNG（以前只看文件头，2026-12-21 起逐块查到结尾）。
- **`GENERATED` 跟 `$CODEX_HOME`**：Orca 里 Codex 的家目录是 `~/Library/Application Support/orca/codex-accounts/<id>/home`，写死 `~/.codex` 就找不到被截断时留下的图。
- **沙箱里另外两处不通**：`uv run --with pillow`（没网、写不了 uv 缓存；`--add-dir "$(uv cache dir)"` 后用缓存就能跑），`serve`（不能开端口）。都写进 SKILL 的 "If you are Codex"，让 Codex 告诉人，不自己绕。
- 冷启动记录见 `review/formb.md`。

### 第 12 项的决定：整理 skill 本身（2026-12-01）

- **拆分**：SKILL.md 本体约 2.8k token（按字符数/4），description 521 → 396 字符。本体留进入点、四道关、两种一致性、变与不变、两个文件的最小格式、命令一览、每批之后；开头一张表写"什么时候读哪篇"。细节逐字搬进 `references/` 九篇：gathering、flows、files、running、bake-sequences-motion、export、3d、codex、lessons。测试里学到的规矩按主题放：帧序列和像素图的进 bake-sequences-motion，lift 的进 3d，"反推的描述会错"进 flows，其余进 lessons。
- **搬家不改意思**：脚本把旧 SKILL.md 拆成 296 个要点（每句、每行表格、每行代码），在新文件里逐字找到 290 个；没找到的 6 个都是标题改成 `##` 或交叉引用改了（"next section" → 指向 SKILL.md 那一节，"below" → 指向 lessons.md）。
- **3D 交给 blender-skills**：3d.md 末尾写明绑骨、动作、减面、导出模型、卡通着色交给 blender-skills（装了就用，没装就停在 glb），我们只管"图 → 模型 → 精灵"。
- **校验**：`tools/validate_skill.py`（frontmatter、本体 ≤ 3000 token 和 500 行、每篇 reference ≤ 2500 token、相对链接、每篇 reference 都从 SKILL.md 链到、文档里的每个 `prax.py <命令>` 在 prax.py 里有、prax.py 分发的每个命令都在 usage 里、版本号和 plugin.json 一致）。`tools/trigger_check.py`：10 条该触发、8 条不该触发（中英都有，中文先过一张小词表），对 6 个诱饵描述按 IDF 打分；新 description 18/18，旧的 17/18（缺 "sprites"，"给女主角做表情"那条没触发）。两个都单独跑，不进 `test_prax.py`：它们查的是仓库（plugin.json、tools），`test_prax.py` 随 skill 装到用户那里。
- **不搬目录**：官方文档说 plugin.json 的 `skills` 字段是"加在默认 `skills/` 扫描之外"，写 `"skills": "./skill/"` 就行，所以 `skill/praxinoscope/` 原地不动，家目录的符号链接不用改。`claude plugin validate .` 通过，认出 `praxinoscope:praxinoscope`；临时 HOME 里从本地路径 `plugin marketplace add` + `plugin install` 装上了。从 GitHub 装要仓库能访问（现在私有）。
- **install.sh**：默认符号链接到 `~/.claude/skills` 和 `~/.agents/skills`，`--copy` 复制，`--uninstall` 删；那里已有一个不是本 skill 的文件夹就跳过。
- **仓库**：AGENTS.md（CLAUDE.md 只有 `@AGENTS.md`）、CHANGELOG 0.1.0、frontmatter 加 license（先写 proprietary）、compatibility、`metadata.version`（版本放 metadata 下，是 Agent Skills 规范允许的写法，和 blender-skills 一样）。CI 跑自检、两个校验和安装脚本，不调 Codex、fal、Blender。
- **没做**：status/check/lint 的 `--json`；有 Blender 的机器上真跑 turn 的测试；没有插件图标。（license 后来定了 MIT，plugin.json 和 `LICENSE` 都有。）

### 多后端（用户 2026-12-17 定）

- **为什么改主意**：原来写的是"不做多后端，只锚定 Codex"。用户的 Reddit 帖子下有人问"我有 Claude 和 Gemini，能用吗？"；另一个人拿同样的参考图试了 Flux/Klein，效果比 Codex 差很多。前一种人现在完全用不了，后一种人自己在接别的模型。所以 `run` 也要能用别的图像模型画，走 OpenRouter 或自己架的服务器。
- **四个后端**：`codex`（默认，什么都不写就和以前一样）、`openrouter`（`POST /api/v1/images`）、`openai`（任何带 OpenAI 图像接口的服务器，比如 vLLM-Omni：有参考图走 `/images/edits`，没有走 `/images/generations`）、`fal`（同日晚些时候加的：用户在 fal 有余额，能便宜地真测一次；走同步接口 `fal.run`，一次请求一个回答，fal 自己不重试，队列会）。fal 上纯文字和带参考图多半是两个端点，所以项目里写两个名字：`model` 和 `edit`，不去猜 `/edit` 后缀。每个端点收什么字段、几张参考图，从它公开的 schema 里读；价格从要密钥的价目接口读，顺便验了密钥；每张的花费 = 返回头里的计费单位 × 单价。和 `lift` 共用 `http()` 和"账户锁定、余额不足"的说法。不做：ComfyUI、直连 Google、后端插件机制、按类或按单张选后端。
- **在哪选**：`style.md` 的 `## style` 下面一行 `spec: {"backend": …, "model": …}`，`run --backend --model` 只管这一次。`narrow` 把这行带进新风格包，不然新包会悄悄改回 Codex。项目里写的模型只跟着项目里写的后端走。
- **地址和密钥只从环境变量来**（`OPENROUTER_API_KEY`、`FAL_KEY`、`PRAX_IMAGE_URL`、`PRAX_IMAGE_KEY`）：别人给的项目文件不能让你的密钥发到他的服务器上。密钥走 curl 的 stdin 配置，和 `lift` 共用一个 `http()`；服务器的回话原样处理，要显示或写进文件的字才抹掉密钥（在原始回话里抹，会漏掉 JSON 转义过的，也会弄坏图）。curl 带 `-q`，不读 `~/.curlrc`：里面的 `trace` 会把密钥写进文件，`retry` 会重发付费请求；代理用 `HTTPS_PROXY`。
- **项目外的图不上传**：三个 API 后端在付费前查每张参考图的真实路径，出了项目文件夹（绝对路径、`..`、符号链接）就停。别人给的项目不能借 `refs` 把你硬盘上别处的图传出去。Codex 照旧不查，免得旧项目跑不了；六个测试项目都没有这种参考图。
- **换后端不让旧图过时**：发给 API 的提示词去掉只对 Codex 说的头尾两句；`stale` 比较时两边都去掉再比。`dep_state` 的哈希仍按 Codex 那份算，以前"accept"过的记录照样有效。
- **先查后花钱**：密钥、地址、模型名、每条的参考图张数、模型给不给像素图、要不要 Pillow，都在第一次付费请求之前用免费请求查完；`--stale` 挪旧图也在这之后。模型不支持透明底或画幅差太多，先警告再画。
- **不重复付钱**：一次尝试只发一个请求。超时、断线、回了 200 却没有图，都记 `UNSURE`，这一轮不再发，由人决定；图回来了但存不了 PNG，原样留在 `_rejected/`。出错时只有文档写明不收费的才重发：fal 的 500 以上，OpenRouter 的 502 和模型开工前就退回的 4xx；自架服务器的 5xx 可能是网关在图画完以后才报的，不重发。一条在整个 `run` 里最多试两次，`--wait` 等过限额也不重新数，被限额挡回的不算一次。401、402 和密钥限额记 `STOP`，`--wait` 也不等；429、503、529 记 `LIMIT`，`--wait` 等的就是它。从不自动换后端。
- **`describe` 不做第二份**：没有 Codex 时，看得见图的 agent 自己看、自己写。
- **老实话**：经验库全是拿 Codex 画出来的，换模型先画一小批试。
- **fal 实测**（2026-12-17，`fal-ai/flux-2/klein/4b` 和 `/edit`）：5 次付费调用，5 张，按返回的计费单位算 $0.0403，没有失败；`check` 全过，第二次 `run` 什么都不画。参考图没有另外计费（返回的单位只算了输出的像素）。角色两张变体里脸、衣服、靴子几乎逐线不变；但该举右手举了左手，拿灯那张多出一只手，只当风格参考的灯把橙色圆玻璃漏进了茶壶。
- **还没做：OpenRouter 和自架服务器的真模型实测**。这两个后端目前只对着本机的假服务器测过（用户暂时没有这笔预算，2026-12-17 推迟）。reference、README、CHANGELOG 都写明了这一点，请试过的人开 issue 说结果。
- **等用户定**：抠色键（给不会透明底的模型用；OpenRouter 上 69 个模型里 13 个会透明底）；画质和分辨率参数（现在用模型的默认值，GPT Image 会自己挑画质，也就自己定了价钱）；`BLOCKED` 要不要按后端分开记（现在被一个后端拒过的，换了后端也不再画，要换个 id）。
- **不做**：`stale` 盯 `ar`、`alpha` 的改动，`check` 已经会标出不合的图；改格式时把 kind 的文字一起改，旧图就过时了。读 `Retry-After`（按 `--wait` 的秒数等）。

### 画两个游戏时发现的小缺口（2026-12-17）

来源：2026-12-01 用 skill 画 Night Orchard（怪物）和 Tock（平台游戏的环境）。

- **`narrow` 先挑单个东西的图，没有才用场景**：Orchard 的乌鸦拿到的参考是宽幅场景，里面本来就有乌鸦。脚本只看形状：kind 的 `ar`，没写就看图本身；4:3 及更宽、或像手机屏那样竖长的算场景，`alpha` 的 kind 不算（抠出来的宽平台还是一个东西）。两个主体像不像脚本不知道，所以把每条拿到的参考打印出来，让 agent 改。
- **`explore --drop`，不加新命令**：所有画风一起删，图挪到 `_rejected/<id>.dropped.png`；还有别的条目拿它当参考就拒绝。先写清单再挪图：反过来的话，清单写不进去时条目还在、图没了，下次 `run` 会重画。挪到一半失败就全部退回，原样重来。
- **`scene` 里 id 指烘好的图**：高度才是怪物自己的高度。没烘或比原图旧就用原图，并说一行；序列按整组判断，因为每帧都含第 0 帧的像素。要原图就写 `out/<id>.png`。透明的图拿来铺底时按 alpha 贴在黑底上，不露出透明处藏着的颜色。
- **平台单独一个宽 kind**：只改文档，写在 lessons.md。
- **id 和 `seq` 名里的 `/` 一律报错**（同一个检查；`seq` 里的 `../` 会写到 `baked/` 外面）：查过，没有项目用；子文件夹本来也不通（`take`、`bake` 都因为没有文件夹而失败）。同时拒绝 Windows 不收的字符和设备名、超过 190 字节的。
- **`lift` 不上传项目外的图**：只在提交前查；`--resume` 不上传，所以不拦，已经付过钱的还能取回。

### 0.2.0 审查后的修复（2026-12-21）

来源：Codex 对整个 0.2.0 审了两遍（一遍代码，一遍 skill 的文字），逐条在代码里核对过才改。

- **命令行一张表**（`TAKES`）：每个命令收哪些词、哪些选项、什么类型，全在一处；不认识的选项、缺值、空的 `--only`、多出来的词，都在付钱和动文件之前停下并说出错在哪。以前打错一个字，"只画一张"就成了"全画"。给人看的文字（`--say`、`--subject`、`--note`、`--ask`）可以用 `--` 开头，除非它正好是这个命令的下一个选项，那时要写成 `--ask=…`。usage 就是约定，自检拿它和表对。
- **两个 `run` 不能同时画一个项目**：锁加在项目文件夹本身上（`flock`），不用锁文件，所以 git 里不会多东西，进程怎么死锁都会放开；整个 `--wait` 期间都拿着。Windows 锁不了文件夹，照旧不拦，文档里写明。
- **`lift` 有没取回的请求就不再提交**：以前再跑一次会再付一次，还把第一次的 request_id 盖掉。要放弃旧的得明说 `--force 1`，旧 id 照样打印出来。文件夹在付钱前建好，id 一拿到就打印，再碰磁盘。下载的文件只看 GLB 头里的三个数（标记、版本 2、长度），错误页和半截文件都过不了。
- **`take` 不覆盖旧图**：旧图和 json 先挪去 `_rejected/<id>.replaced.*`，中途失败就全部放回。新图先整张读进内存并查完整（逐块长度和校验和，图像数据能解到结尾，不用 Pillow），所以 `take P ID out/ID.png` 这种自己登记自己的也安全；直接画进 `out/`、还没有 json 的不算旧图。`put_aside` 现在两个文件要么都挪，要么都不挪（`take` 需要；`--drop` 和 `--stale` 也跟着受益）。
- **`run --stale 1` 只挪它要重画的**：被拒过（`BLOCKED`）的、抄这种图的，留在原处并说明原因。**`--only` 要自成一套**：选中的条目抄（`keep`）的图过时了或缺着，而这次又不画它，就在动文件和付钱之前停下，列出要补的 id。只当风格参考的图过时不算，缺了才算。这次要重画的，算它已经重画了：拒了 a 和 c、留着中间的 b 时，c 会照旧 b 画，画完两张都过时，所以也停；加 `--stale 1` 就先重画 b。只有这次要画的图抄它，才连它一起重画，免得多花钱。不带 `--only` 的普通 `run` 照旧：缺参考图的条目等着，最后列在 not drawn 里。
- **按张收费的后端，先问再画**（用户 2026-12-21 定）："先画几张试试"可以不问就画，只限 Codex（用的是人自己的额度）。OpenRouter、fal、收费的服务器，第一次付费之前要说清几张、哪个模型、大约多少钱，等人点头；人给过够用的预算就不用再问。重画和探索都算在同一笔预算里。
- **重画只点名**：文档里原来写"改完再 `run`"，照做会把没过试画关的整批也画了，还会重发可能已经收过钱的。现在都写成 `run --only 那几个 id`。
- **`review.tsv` 带年份**：以前只有月日，跨年时十二月的评语会算到一月的新图头上。旧行没有年份，按文件里的先后往回推（留一天的余地，给时钟和时区），不改写旧文件。
- **bake 记下用的规格**：`baked/bake.json` 里每个 id 一条，`bake:` 行改了就自动重烘。放单独一个文件，不写进 PNG：项目自己的脚本会改写 PNG，写在里面会丢。旧版烘的没有记录，当作新的，不重烘（有的项目用自己的脚本加工过 `baked/`，重烘会盖掉），同时补上记录，下次改就能发现。scene、export、页面、motion 共用一个判断 `bake_old`。
- **motion 仍不进清单，但它的 sheet 记得来源**（`made_from`：每个来源 id 的原图 sha1、烘的规格、烘好的图的 sha1；最后一项是后来加的，没有就不比）。只收 id 和序列名，路径会绕过所有检查。来源被拒、重画或换了规格，或者序列的帧、时长变了，export 就不收，页面也不放。拿烘过的单独一帧做的，记整个序列：那一帧里可能有第 0 帧的像素。以前被拒的一帧会从旧 bake 里借 motion 的手回到图集。没有这个字段的旧 sheet 照旧。
- **清单里没法用的先说清楚**：重复的 id、没有 `kind`、参考图没有 `from`，在 `load` 里就停，说出是哪条，所有命令都一样；其余的仍归 `lint`。页面打开着时把这句话放在 lint 那一行。`{名字}` 没有对应的节只警告：文字里可能真要写花括号。
