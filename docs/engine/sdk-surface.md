# SDK 底稿：上层现在碰了内核哪些地方

ADR 0045 第 2 条的盘点结果。2026-12-04 用 AST 和 grep 静态统计，没算 `getattr` / `importlib` 和字符串加载；从实例读字段的那部分是正则估计。用途：定 SDK 该暴露什么、先收哪里。内部改了，重新统计一遍再改本页，不往后追加。

内核 = `experimental/cnv/engine/` 全包，加上顶层入口 `sim.py`、`simrecord`、`simbench*`、`simai_run`、`simproxy`、`simchecks`、`simcoverage`、`simshow`、`simstatic`（ADR 0036）。上层 = 其余全部代码，`tests/` 除外。

## 一、已经像公开接口的四个入口

| 入口 | 谁在用 | 现状 |
|---|---|---|
| `engine.ports.observe.Observe`（查询） | cnv 顶层工具、autoplay、simui、demo | 约 75 个只读方法，返回只读视图。最接近 SDK 的查询面 |
| `engine.ports.command`（`Command`、`queued`、`split`、`RunSwitch`；每局一个 `Commands`，含 `post` / `queue`） | simui、autoplay、cnv 顶层 | 命令面 |
| `sim.Sim(...)` + `.run(until, each)` / `.advance(frames)`，常量 `DT`、`UNTIL`、`QUIET`、`mmss` | demo、offline、playcheck、autoplay、simui、simproxy、graybox_cards | 跑局入口（推进只经这两个；`advance(1)` = 一拍）；常量散在 `sim` 模块上 |
| `engine.data.units` | cnv 顶层、proxy、mappage、autoplay、simui、docs 脚本 | 模板数据的实际入口。上层用公开的：`xml_chain`（沿继承链取 XML）、`module_blocks`（合并后的模块块）和各模板查询；读块的属性和子块用 `engine.ports.templates` 的 `blocks`、`attr`、`num`（12-08 起 `units` 不再转出 `_blocks` 等别名，引擎内各层也改走 `engine.ports.templates`）。12-06 上层已不调 `units` 的私有函数 |

声明式检查（`cnv/checks` 共 253 个文件）、`mapgen`、`campaign` 基本不直接碰内核：checks 只有 3 处，mapgen 和 campaign 是 0 处。它们走 `parts.Mission` 这种描述，由 `simchecks` 驱动。这正是 0045 想要的形状。

## 二、绕过入口的地方（按量排，收的时候从上往下）

| 上层 | 碰了什么 | 约几处 | 该走的接口 |
|---|---|---:|---|
| ~~`simui/game.py`、`demo/run_demo.py`、`autoplay/autoplay.py`~~ | 12-06 收完：读全走 `Observe`（新增 `first('threat'/'death')`、`known_at()`、`stalled(quiet)`），推进走跑局接口 `run(until, each)` / `advance(1)`，回放经命令端口 `Commands.queue`；三处只剩造局、`run` / `advance` 和 `commands` | 0 | — |
| 经 `Observe` 拿到物体后读字段（offline、graybox_cards、autoplay） | `b.owner`、`hp`、`x`、`y`、`template`、`weapons`、`alive` 等 | 几十 | 物体视图定一组公开字段，其余算内部 |
| `mappage/garrison_cover.py`、`cnv/plan.py` | `units._blocks`、`_attr`、`_chain`、`_xml`（私有） | 0（12-06 收完，原 4） | 已改走 `units.xml_chain` 和 `engine.ports.templates` |
| `cnv/contain_audit.py` | `attach._native` 和 `TERROR`、`C4`、`DRONE` 等常量 | 0（12-06 收完，原 7） | 已改走 `attach.retail_shape(head, inner)`：答这块是哪种已建模的原版附着块 |
| `cnv/inventory*`、`simui` | `simcoverage` 的 `refined`、`name_state`、`status_modelled` 等 | 10 | 这是"建模覆盖度"查询，归到第三节的能力查询里 |
| `cnv/offline.py` | `sim.terrain_rules.ours(sim.HIGH_STEP)`，穿过 `sim` 取子模块 | 1 | 地形规则给查询函数 |

模块级引用合计约 96 处。按区域分：cnv 顶层 33、simui 17、proxy 12、inventory 8、demo 8、autoplay 8、mappage 5、checks 3、units 1、docs 1。

## 三、能力来源（原生 / 注入 / 退路）：现在没有，要新建

现有的只是零散的几块：

- **注入开关只有一位。** `Mission.ext` 在构建时写 `ra3ext.allow`（`cnv/model.py`、`cnv/package.py`），注入读取在 `cnv/inject.py`（ADR 0027、0028）。没有"这项能力靠哪种方式实现"。
- **`simcoverage` 回答的是"模拟器建模了没有"。** 它不分原生、注入、退路。`Observe.gaps()`、`Observe.unmodeled()` 同理。
- **没有"没注入时走退路"的运行时分支或测试。**

0045 第 3、4 条要的"能力表 + 注册口"得新建。最自然的位置：和 `simcoverage` 的建模覆盖度合成一张能力表，每项写明两件事——模拟器建模没有、游戏里靠什么实现，并由 `Observe` 暴露查询。

## 四、建议的先后

1. 新代码起就守 0045 第 2 条；改到上表里的文件时顺手收。
2. 最先收的两处：`Observe` 补事件记录和单步推进（12-06 已收，simui、demo、autoplay 改过去）；`units` 分出公开的模板查询（B 在做）。
3. 能力表等引擎缺口收完、第一个"原版没有"的功能要上的时候再建，用那个功能当第一个注册样例。
