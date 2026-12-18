# 项目地图：每块是干什么的、从哪进、谁管

给第一次进来的 agent 或人看。先读 `AGENTS.md`（红线 + 分工），再读这页找路。
本页只写目录的**用途和入口**；文件清单用 `git ls-files` 现查，不写进来。
目录改名、搬家时同步改这页。

## 一张图

```
RA3Modding/                         外层文件夹（不是 git 仓库）
├─ RA3-CampaignLab/                 公开仓库：mod 本体、引擎模拟器、工具、文档、测试
│  └─ work/                         本地工作区（不进 git）；work/re 是私有仓库
├─ RA3-EngineModel/                 私有仓库：原版算法的可执行复刻（ADR 0018），公开仓库按钉版引用
├─ RA3-ChineseVoice/                配音 mod，独立仓库，有自己的 CLAUDE.md / HANDOFF.md
├─ envs/  sdk/  tools/  refs/       Python 环境、EA Mod SDK、Ghidra、《将军》参考源码
├─ shared/                          跨仓库的锁（台子、GPU、CPU、SDK 构建）和总控状态
└─ RA3-CampaignLab-<名>/ 等         各线各任务的 git 工作区（见文末）
```

## 公开仓库 `RA3-CampaignLab`

| 位置 | 干什么 | 从哪进 |
|---|---|---|
| `cnv.py` | 日常一条命令：build、map、bench、install、status | `python cnv.py -h` |
| `lab/core/` | **核心**：关卡编译、模拟器、台上检查、构建、清单 | `build.py list`、`build.py <关> --check <检>`、`sim.py`、`inventory.py` |
| `lab/core/engine/` | 模拟器内核（ADR 0029 分层：kernel、ai、combat、objects、orders、script、world、ports） | `lab/core/engine/ports/observe.py`（只读查询）、`lab/core/engine/ports/capability.py`（能力表） |
| `lab/core/missions/`、`lab/core/maps/` | 每关的任务描述和地图模块（a1–a9 + 台子关） | `lab/core/missions/a1.py`、`lab/core/maps/<名>.py` |
| `lab/core/checks/`、`lab/core/benches/` | 台上检查和对拍读数（读数是数据，ADR 0035） | `lab/core/benches/<域>/<组>/checks.py` + 同目录 `readings.toml` |
| `lab/core/units/`、`devices/` | 单位数值和关卡机关 | — |
| `lab/core/plays/`、`proxy/` | 自动玩法和代理玩家 | — |
| `lab/core/gameside/play.py`、`launcher.py` | 玩家启动器（注入、查新旧、补丁装卸） | `pythonw play.py gui` |
| `lab/testbench/` | 真游戏测试台：排队、驱动游戏、截图、受影响测试、golden、找元凶 | `run_queue.py`、`harness.py`、`affected_tests.py --cmd`、`doctor.py` |
| `lab/mapio/` | `.map` 等格式读写（最底层） | `mapfile.py` |
| `lab/campaign/` | 早期构建器和地图工具（`make_campnew*`、渲染、路径） | `labpaths.py`、`maprender.py` |
| `lab/mapgen/`、`mappage/` | agent 出图工具（ADR 0038）、本地地图页 | `mapgen/build.py`、`mappage/serve.py` |
| `lab/units/`、`music/` | 新单位模型管线、自制配乐 | `check_model.py`、`mus.py` |
| `lab/outsource/` | 派活给 Codex | `codex_task.py` |
| `lab/simui/`、`autoplay/` | 浏览器里玩模拟器、自动玩家 | `simui/serve.py a4` |
| `ra3voice/` | big / csf 等格式小库（和配音线共用） | — |
| `tests/` | 分层测试，见 `docs/engine/testing.md` | `affected_tests.py --cmd` 挑要跑的 |
| `docs/` | 文档，见下表 | — |
| `.claude/` | 钩子（拦危险的行内编辑、上下文提醒）、map-design skill | — |

**想做某事 → 先看哪**：

| 想做 | 看 |
|---|---|
| 构建一关 / 一个台子 | `lab/core/modkit/build.py`（`build.py list`、`build.py <关> --check <检>`） |
| 构建产物写到哪 | `lab/core/modkit/package.py` 的 `mod_folder()` 默认写 `Documents\Red Alert 3\Mods\<构建名>`，占用时转 `work\staging`。显式 `CNV_OUT_DIR` 优先 |
| 改一关的玩法 | 策划案 `docs/story/plans/<关>.md` → `lab/core/plans/plan.py` 读它；手写的关在 `lab/core/missions/` |
| 加一条台上读数 | `lab/core/benches/<域>/<组>/checks.py` + 同目录 `readings.toml`（`checks/` 只减不增）；规范 `docs/engine/testing.md` |
| 伤害、护甲怎么算 | `lab/core/engine/combat/host.py` 的 `deal()`；各弹头在 `engine/combat/` |
| 某条规则在模拟器哪 | `docs/adr/0036-simulator-package-layout.md` 包表 → `lab/core/engine/<包>/` |
| 跑模拟器、录逐帧、对拍 | `lab/core/simhost/`（`sim.py`、`simrecord.py`、`simbench.py`） |
| 清单和 27 关缺口 | 脚本都在 `lab/core/audit/`。总表用 `inventory.py`，分关用 `inventory_levels.py --write` 和 `inventory_ai.py levels --write`，原版 27 关用 `inventory_retail.py`。看项数和分母，百分比会取整。清单页按需生成，不提交（ADR 0030） |
| 改了代码跑哪些测试 | `lab/testbench/affected_tests.py --cmd` |
| 和真游戏打交道（启动器、注入） | `lab/core/gameside/` |

**测试分层**：`modules/`（规则写对没有）、`conformance/`（和真游戏对得上没有，`test_readings.py`）、`golden/`（重构改没改行为）、`guards/`（结构守卫：文档限长、架构分层、无程序地址）、`content/`（我们的关能不能玩）、`tools/`。根下约 200 个平铺的 `test_*.py` 是分层前的老测试。

**容易找错地方的**：
- 模拟器代码：`lab/core/engine/` 放实现；`lab/core/simhost/` 的 `sim*.py` 是命令入口（ADR 0036 第 2 条）；`lab/core/simparts/` 是 Sim 门面的方法分组。找规则先去 `engine/`，Sim 自己的方法在 `simparts/`。哪块规则在哪个子包：看 `docs/adr/0036-simulator-package-layout.md` 的包表（如射程 `combat/range`、追击 `orders/order`、武器数据 `data/weapons`），再 `git grep` 规则名。
- 读数表：新的放在台子旁边 `lab/core/benches/<域>/<组>/readings.toml`；旧的在 `lab/core/checks/<台子>.readings.toml`。两处一致性跑器都读。

**术语**：
- **台子**：在真游戏里摆好场景、读计数器的小关（检查名 `engine_X`，`build.py <构建名> --check <检查名>` 上台），对照模拟器用。
- **读数**：台子上量出的数，写进读数表，带"模拟器对不对得上"的结论。
- **已对拍**：读数入库、一致性跑器（`tests/conformance/test_readings.py`）核对相符（ADR 0035）。
- **mismatch**：读数表里标"已知对不上"的条目，写两边的数和原因。
- **私模 / 钉版**：私有仓库 `RA3-EngineModel` 里的原版算法；公开仓库按 `lab/core/inventory_model.rev` 记的那个提交（钉版）引用它，没有私模时相关测试跳过。
- **golden**：固定任务逐帧录下来，重构前后比，查有没有改了行为（`tests/golden/`）。
- **构建名**：台子或关卡打包成的 mod 名，≤ 15 字符、不带下划线（AGENTS.md 红线）。
- **引擎分工**见 `work/re/handoff-coord.md`。查旧武器、物体模块、分层重构时分别看 `work/re/handoff-c.md`、`work/re/handoff-e.md`、`work/re/handoff-r.md`。历史线名不能用来判断当前负责人。
- **总控**：分派各线、跑全量测试的那个会话，交接 `work/re/handoff-coord.md`。

**文档**：

| 位置 | 内容 |
|---|---|
| `docs/adr/` | 为什么这么定（全部决策记录），先看 README 索引 |
| `docs/engine/` | 引擎和模拟器：`know-how.md`（台子怎么跑、坑）、`testing.md`、`sdk-surface.md`、`launcher.md` |
| `docs/research/first-party.md` | EA 已经给过的资料，开新方向前先查 |
| `docs/design/`、`story/`、`level/` | 玩法设计、剧情和地图语言、关卡分镜 |
| `docs/<线>/handoff.md` | shell、units、music、render、simui 各线交接。战役看 [第四阶段](story/handoff-phase4.md)，关卡策划看 [关卡交接](level/handoff.md) |
| `docs/plan.md`、`architecture.md`、`requirements.md`、`issues.md` | 计划、架构边界、需求、问题清单 |

## 本地 `work/`（不进 git）

- `work/re/`：**私有仓库**，各线共用。交接（`handoff*.md`）、逐轮调查笔记（`<线><轮>_*.md`）、`scripts/`（探针和工具，含 `handoff_size.py`）、`ext/`（注入 dll）、`video/`、`llm_exp/`、`sim_split/`、`out/`（反编译输出）。逆向产物只能放这里。
- `work/logs/`：长输出；`work/testbench/`：台子用的游戏副本；`work/staging/`：游戏开着时构建落这里。
- **目录联接**需逐个核实。`work/extsdk` 下的 SageXML、Art、Audio 指向共享 SDK。仅在已授权清理该副本时用 `python work/re/scripts/extsdk_setup.py --unlink` 拆这三处，再复查。各工作区的 `work` 和 `.claude/worktrees/RA3-ChineseVoice` 也可能是联接，该脚本不处理它们。
- 临时目录可能包含唯一的原始读数或存档。按根目录红线处理备份与授权，不能凭目录名判断可删。

## 外层工作区的命名

| 名字 | 是什么 |
|---|---|
| `RA3-CampaignLab-<线名>` | 公开仓库的独立工作区，先用 `git worktree list` 核实位置和分支 |
| `RA3-CampaignLab-full` / `-golden` | 总控跑全量、golden 用 |
| `RA3-EngineModel-a` / `-b` / `-r` / `-bold` | 各线的模型工作区；共用的 `RA3-EngineModel` 由总控跟钉版 |
| `RA3-CampaignLab-cx-NNN-*` | 每次 Codex 任务一个，用完即弃 |
| `RA3-RE-*`、其余带日期或编号的 | 一次性工作区，大多已过期 |

从当前工作区调用测试台。`lab/campaign/labpaths.py` 决定工作目录，`CNV_WORK` 优先。同级分线工作区没有本地 `work` 或只有日志时可复用主仓库的工作目录，无需创建联接。

按授权范围提交时先核对暂存区和净增减，解释较大的新增。需要同步时，先提交自己的改动，再在干净工作区用 `git pull --rebase`，不用 `--autostash`。跨线答复写进自己的私库分线目录，从本线交接引用。
