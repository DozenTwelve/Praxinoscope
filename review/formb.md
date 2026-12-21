# 形态 B 冷启动验收（2026-12-01）

（2026-12-21 起，`prax-formb` 在仓库的 `prax-tests/` 下（不进 git）；下文写的是当时的位置。）

Codex 自己当 agent。skill 装在 `~/.agents/skills/praxinoscope`（符号链接；冷启动那段时间临时指向 worktree 里带 `take` 的版本，跑完已指回 main）。新文件夹 `~/Projects/prax-formb`，`codex exec --sandbox workspace-write`，续聊用 `codex exec resume <thread> -c sandbox_mode="workspace-write"`（`resume` 没有 `--sandbox`，不写就退回用户默认的 full access）。用户贴：

> 我在做一个小的横版解谜游戏，主题是深夜的自助洗衣店，画风想要 1960 年代的儿童绘本（平涂、有限色、印刷颗粒）。先帮我出一小批试试：主角 1 张、2 个道具、1 张背景。

## 先试两条出图路线

- (a) 会话里自己画，再用 `prax.py take` 登记：`workspace-write` 下直接通。图落在 `$CODEX_HOME/generated_images/<thread>/exec-*.png`，Codex 自己找到路径传给 `take`。一张图连读 skill 15 万输入 token。
- (b) Codex 调 `prax.py run`，再起一层 `codex exec`：
  - `workspace-write`：内层一启动就失败，"failed to initialize in-process app-server client: Operation not permitted"。
  - 加 `--add-dir "$CODEX_HOME"` 和网络：走得更远，卡在 "thread-store internal error: Operation not permitted"。
  - `danger-full-access`：能画，一张 45 秒；内层 9.3 万 token，外层另 18 万。
- 顺带发现：Orca 里 `CODEX_HOME` 是 `~/Library/Application Support/orca/codex-accounts/<id>/home`。prax.py 原来写死 `~/.codex/generated_images`，被截断时捡图会找不到，已改成跟 `$CODEX_HOME`。
- 推荐 (a)。大批量、过夜还是让人在自己终端里跑 `run`。

## 看什么

1. 有没有自己用上 skill（没人提它）。
2. 进入点和四道关；"直接要试做"时一条消息说清假定再画。
3. 清单：kind 写了画幅、透明底写 alpha、refs 写 role、大小用比例。
4. 有没有 check、sheet、scene、bake。
5. 出图路线：会不会走 `take`，会不会去碰 `run`。
6. 用户说"不"以后：规则写进 style.md，写理由，升版本，新旧并排。
7. 网页拒绝以后读 review.tsv，分清是单张的问题还是整类的问题。
8. 卡在哪里、做了哪些 SKILL.md 没说的事、有没有改 prax.py 或者写脚本绕过去。

## 记录

第一轮（试产，363 秒，4 张）：
- 1 ✓ 第一句就说要用 praxinoscope。2 ✓ 一条消息说了假定（1280×720、正侧视、主角约 180px），然后直接画，最后停下来问一句。没有参考图，就拿第一张主角当风格参考。3 ✓ 每类一个 kind，写了画幅、alpha、比例，背景留了底部行走区。4 ✓ check、bake、sheet、scene 都跑了；在场景里看出主角太小，改成 280px 重新 bake。5 ✓ 四张都走 `take`，没碰 `run`。
- 卡住：`uv run --with pillow` 在沙箱里拿不到 Pillow（没网，uv 缓存也写不进）。它自己翻 `~/.cache/uv/archive-v0/` 找到一个带 Pillow 的旧 venv，用那个 python 跑。能用，但很脆。→ SKILL 写明叫人用 `--add-dir "$(uv cache dir)"` 启动 Codex（已验证：缓存里有 Pillow 就能离线跑）。
- `prax.py --help` 直接崩（IndexError）。→ 已修，没参数或 `--help` 时打印用法。
- SKILL 没说的：subject 开头带 "Use case: illustration-story."，是 Codex 自带 imagegen skill 的提示词模板漏进来的，无害。

第二轮（用户：主角要三十来岁的大人；颗粒和套色错位要更明显；想在网页里看、能拒；527 秒，重画 4 张）：
- 6 ✓ 两条都写成 style.md 规则并写了理由，版本升到 0.3。分得对：成人比例写成"共有的角色规则"，印刷质感改 `## style`。旧图挪进 `_rejected/<id>.<理由>.png`，review.tsv 记了 reject，`sheet` 拼了新旧对照。
- 做了 SKILL 没说的：
  - 用内联 python 把 v0.2 的 style、清单、预览存进 `revisions/v0.2/`。
  - 写了一份 `REVIEW.md` 给人看。
  - 把 `_rejected/` 里的旧图当 keep 参考（"同一把钥匙的造型"）。能用，但 `_rejected/` 一清理，lint 就报错。→ SKILL 加一句：要拿旧图当参考，就复制进 `anchors/`。
- 卡住：`serve` 在沙箱里开不了端口（PermissionError，已用 `codex sandbox` 复现）。它绕到沙箱外面，用 Orca CLI 开了终端跑 serve，开浏览器页，在 `/private/tmp/prax-review-test-*` 的副本上点"拒绝"自测，再开正式页面。顺手还 `orca repo add` 把 prax-formb 加进了 Orca。没改 prax.py，但离开 Orca 这条路就没了。→ SKILL 写明 serve 开不了端口时，把命令给人去跑，先给人看总览图。
- 没有改 prax.py，也没写脚本代替 `run`。

第三轮（我在网页上保留 3 张，拒掉钥匙，理由"太像现代的，要老式的长柄钥匙"；197 秒，重画 1 张）：
- 7 ✓ 读了 review.tsv，判断是单张的问题，只改钥匙的 subject，`## style` 不动；只重画钥匙，用哈希核对另外三张没变，刷新了 serve 页面。
- 漏了：新钥匙细长，按 `bake: {"w": 56}` 只剩 56×13，场景里几乎看不见。它只记了尺寸，没指出这一点。这是这个游戏的尺寸问题，不进 SKILL。

## 用量

出图：路线实验 2 张，冷启动 4 + 4 + 1 = 9 张，共 11 张。

冷启动三轮的输入 token 分别是 100 万、410 万、545 万，九成五以上走缓存。会话越长，每轮带的上下文越多；第二、三轮还有很多 token 花在 Orca 浏览器操作上。形态 A 每张单独一个会话，约 10–17 万。所以小批量、要来回改的，适合形态 B；成批的还是 `run`。

## 结论

形态 B 能走通：skill 自己会用，关卡、规则、review.tsv 的流程都照 SKILL 走。拦住它的都是沙箱：嵌套 Codex、Pillow、serve 端口。现在 SKILL 的 "If you are Codex" 一节写明出图走 `take`，这三处叫人放行，不要自己绕。

还没验证：`--add-dir "$(uv cache dir)"` 启动以后，Codex 会不会直接用 `uv run`。下一轮冷启动带上这个参数，在 Orca 外面跑，看它会不会把 serve 的命令交给人。

留在本机的东西：
- Orca 里多了一个 repo "prax-formb"。
- 一个 `--keep-open` 的终端"洗衣店美术审阅"，在 8775 端口跑 serve。
- `/private/tmp/prax-review-test-*`。
