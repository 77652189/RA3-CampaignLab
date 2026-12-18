# RA3-CampaignLab 共同工作约定
开工按下表读本线交接，先处理「待答问题」中的新答复。任务范围按用户最新指示，旧工单只供参考。

## 红线
- 公开仓库不放逆向产物，地址和反编译说明只放私库 `work/re/`。不抄 EA 或 Uprising 代码。
- 不改远端可见性、系统或安全设置，不输入密码或密钥，不把个人信息写进文件或发往外部。
- 禁止递归删除含目录联接的文件夹。清理前核实范围与授权，区分原件和可再生成产物，原件须先确认私库备份。联接说明见 `docs/map.md`。
- 不改 Steam 目录。用户游玩时不碰游戏和 Mods，不写正在使用的模组。上台用本工作区的 `lab/testbench/run_queue.py` 排队。
- 不安装、更新或覆盖 `Mods\CampShell`、`CampShellEn`。验证用独立构建名，模组和构建名最多 15 个字符，不含下划线。

## 提交
- 仅按用户明确授权提交或推送，只暂存自己的改动。不 stash、不覆盖他人改动，不因交接、清理或上下文不足自动推送。
- 引擎分线改公开代码用独立工作区。私库各线共用，默认只改自己的交接。协作细节见 `docs/map.md`。

## 干活
- **架构判断**　重写系统、新增玩法或改模块边界时，先读职责段，查实现、调用方和测试。能答清以下四点就停止追读，只补查缺项。
  动手前用一句进度说明或派工交代「复用什么、谁写状态、谁通过什么接口调用、如何验收」。新增模块说明复用为何不够，收尾核对构建和依赖方向。
- 先复用再新增，小步验证。源码和运行产物分开，一次性调查脚本留在本地。游戏研究新方向先查 `docs/research/first-party.md`。
- 公开改动运行 `python -X utf8 lab/testbench/affected_tests.py --cmd` 给出的命令，私库按 `work/re/README.md` 归位，跑对应模块测试。复审实际改动并说明未验证项。
- 交接开头用独立标题 `## 待答问题`。改写当前状态、下一步和风险，旧记录归档。限 100 行、1 万字、单行 800 字，用 `work/re/scripts/handoff_size.py` 检查私库交接。

## 地图
| 任务 | 入口 |
|---|---|
| 公开模块、各线交接、工作区和清单 | `docs/map.md`，决策见 `docs/adr/README.md` |
| 独立引擎与重编译研究 | `work/re/engine/HANDOFF.md` → `work/re/engine/README.md` 的“谁负责什么” |
| 总控和分工 | `work/re/handoff-coord.md`，日报用 `lab/campaign/daily_report.py` |
| 模拟器、AI、测试台 | `work/re/handoff.md`、`work/re/handoff-b.md`、`work/re/handoff-d.md` |
| 测试与上台条件 | `docs/engine/testing.md`、`docs/engine/know-how.md`，模拟器长尾按 ADR 0051 |
| 战役和关卡策划 | `docs/story/handoff-phase4.md`、`docs/level/handoff.md` |
