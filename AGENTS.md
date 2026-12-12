# 在本仓库干活（所有 agent 通用：Claude Code、Codex 等）

开工：读完本文件 → 读你那条线的交接（见"地图"）→ 交接开头"待答问题"里有新回答就先处理。
本文件只放红线和地图，限 60 行（tests/guards/test_docs.py 守着）。只有做某块活才要知道的，写进那块的文件，这里只留指针。

## 红线
- 含目录联接的文件夹不许递归删除（`work/extsdk`、各工作区的 `work`、`.claude/worktrees/RA3-ChineseVoice`），删除会穿过联接清空目标（2026-11-10 因此清空过 work/ 和 SDK）。先 `python work/re/scripts/extsdk_setup.py --unlink`，或者问。
- 删除或清理任何东西前，先把它推到私有仓库。
- 逆向产物（地址、反编译说明）只放 `work/re/`（私有仓库）。本仓库是公开的，跟踪的文件里不许出现。
- 不改 Steam 游戏目录；用户在玩时不碰游戏和 Mods；不往开着的那局正用的 mod 里写（构建会自动转 staging）。上台排队用锁（`experimental/testbench/run_queue.py` 自动拿）。
- 不往 `Mods\CampShell`、`CampShellEn` 装、更新或重装：里面是用户从 Codex 分支 `codex/a2-a3-campaign` 装的九关新图版，该分支合进主线前，验证一律用自己的构建名（12-12 被盖过一次，从 Codex 工作区重建装回）。
- mod 名和构建名不超过 15 个字符、不带下划线，否则游戏启动即崩（`test_every_build_name_fits` 守着）。
- 不改远端仓库可见性；不输入密码、密钥；不改系统和安全设置；用户的个人信息不进文件、不进外部请求。
- 不抄 Uprising / EA 的代码。

## 提交
- 做完、跑过相关测试就提交推送（作者身份用本机 git 设置，不再指定；用户 12-07 去掉了匿名身份的要求）。
- 只 add 自己的文件。先提交再 `git pull --rebase`；不加 `--autostash`，不 stash、不碰别人没提交的改动。
- 引擎各线（A–E）改公开仓库的代码一律在自己的独立工作区里做，不在主仓库留没提交的改动（11-13 三条线的改动混在主仓库，测试红了分不清是谁的）——`git worktree add ../RA3-CampaignLab-<线名> origin/main`（没有自己的 work 时自动用主仓库的，不建联接），在那里 cherry-pick、rebase、`git push origin HEAD:main`。在独立工作区里上台用本工作区的 `experimental/testbench/run_queue.py`（跑的是它所在工作区的代码）。`work/re`（私有仓库）各线共用一份：里面任何跟踪的文件（交接、草稿、清单）改完马上提交推送，不等测试结果再"一起提交"——没定的写"待定"先推，定了再推一次（11-13 一份没提交的交接挡住了所有线的 pull；11-18 一晚又挡了四次）。只改自己的交接：给别线的答复写进自己的文件（`work/re/<线><轮>_*.md`），在自己交接里指过去（11-13 两条线同时写一份交接，覆盖掉 21 行）。
- 清单页（docs/engine 下 inventory 开头的三张）不提交，按需生成（ADR 0030）：`experimental/cnv/` 下的 `inventory.py`、`inventory_levels.py --write`、`inventory_ai.py levels --write`。

## 干活
- 目标（ADR 0026）：清单各部分按用量已对拍 ≥ 90%，再往 100% 推；11-13 用户定：原版 27 关用到的全部补到已对拍（`experimental/cnv/inventory_retail.py` 列缺口和归属）。"已对拍" = 读数写进台子旁边的读数数据、一致性跑器核对相符（ADR 0035，`docs/engine/testing.md`）；不再新写点名台子的整局测试，旧的和手写登记表只减（`tests/guards/test_bench_tests.py`）。
- 每项：先从数据预测 → 上台 → 读数不符照数据修模拟器（猜的标 INFERRED）→ 登记 + 测试。每轮只做一件能提交的事。
- 代码只许慢涨（用户 11-20：仓库无限膨胀，每次都要读大量文件，维护越来越难）：改动落在最小范围，先找能复用、能删的，再写新的；测试写能抓住变异的最少几条，不按场景堆；一次性的调查脚本不进仓库（放 `work/` 或临时目录）。提交说明写净增减行数（`git diff --shortstat`），净增大的写一句为什么。
- 开新方向（新工具、新研究、新设计）前先查原厂资料清单 `docs/research/first-party.md`：EA 写过、做过的不重造（11-26：WorldBuilder 说明书在游戏目录里放了六周没人读）。
- 难题在交接里列一张假设表（假设、能区分它的那次运行、结果）。连续两轮解释不了就停。
- 卡住不等人：写进自己交接开头的 `## 待答问题`（问题、你倾向的答案、卡住了哪项），转去做下一项。回答的人写在问题下面。
- 测试：收尾跑 `python -X utf8 experimental/testbench/affected_tests.py --cmd` 打出的命令（模拟器文件按导入关系挑、其余按覆盖率图挑，含守卫；默认不带 `tests/replay_tests.txt` 里的整局和台子关回放，改的正是某个回放测试或要拿它当对拍证据时加 `--with-replays`；整机重活共用 CPU 令牌池 `experimental/testbench/cpupool.py`：`-n` 按现在空着的令牌算、一次最多 2 个（独占 `RA3_CPU_EXCLUSIVE=1` 才拿全部），先来先到排队，别自己另开并行）；挑得太多、慢文件跑不完的，在提交说明里写"留给总控全量"。工具报错时退回：改到的测试文件、`git grep -l <模块名> tests/`、`tests/test_inventory*.py`、`tests/guards/test_docs.py`、`tests/guards/test_architecture.py`（G4：新文件别加 `sys.path.insert`，按文件路径加载）、`tests/guards/test_no_program_addresses.py`（守公开文件里不出现程序地址）。不跑全量，全量由总控跑。
- 输出只看结论：长输出写 `work/logs/<名字>.log`，屏幕只看末几行；`pytest -q | tail -n 5`；能用数字（`cnv_check`、`bench_counters`）就不截图；读文件先搜索再按行读。数字解释不了时再看画面，别猜。
- 上下文快满：写交接（在做什么、下一步、没提交的改动、坑；只写指针）→ 提交推送 → 停掉后台任务 → 最后一行"可以清空：读 <交接> 接着做 <下一步>"。
- 交接是每次开工都整份读的：**限 100 行、1 万字，单行 800 字**（`python work/re/scripts/handoff_size.py` 查；用户 12-12 从 2 万降）。只留在做什么、下一步、坑、待答；做完的项至多一行指针。更新 = 改写那一段，做完的项删掉、细节挪进自己的 `handoff-<线>-archive.md`（平时不读），不写"以下是之前的"往后追加（11-19 R2 交接 8 万字，一开工先吃 5 万多 token，一个窗口只够做一步）。

## 地图
| 要做 | 先读 |
|---|---|
| 第一次来，找东西在哪 | `docs/map.md`（每块干什么、从哪进、外层工作区命名） |
| 引擎线 A 脚本 / B AI / C 武器 / D 注入 / E 物体模块 / R / R2 / R3 模拟器分层重构（ADR 0029，搬完前只有这三条改模拟器，分工 `work/re/sim_split/parallel.md`） | `work/re/handoff.md` / `handoff-b.md` / `handoff-c.md` / `handoff-d.md` / `handoff-e.md` / `handoff-r.md`、`handoff-r2.md`、`handoff-r3.md` |
| 台子怎么跑、坑 | `docs/engine/know-how.md` |
| 写测试（分几层、放哪、怎么加一条台上读数） | `docs/engine/testing.md`（ADR 0035） |
| 清单和进度 | `python -I -X utf8 experimental/cnv/inventory.py`；原版 27 关：`experimental/cnv/inventory_retail.py` |
| 其他各线（shell、units、story、music、render、simui） | `docs/<线>/handoff.md` |
| 关卡策划（11-29 设：把剧情、地图、任务、配音编排成玩家每一分钟看到/听到/做的；每关节拍分镜，游戏内截图验收） | `docs/level/handoff.md` |
| EA 已经给过的（说明书、SDK 文档、按地方成套的物件库、地面贴图表） | `docs/research/first-party.md` |
| 为什么这么定 | `docs/adr/README.md` |
| 总控 | `work/re/handoff-coord.md` |
| 每日汇报 | `python -X utf8 experimental/campaign/daily_report.py` |
