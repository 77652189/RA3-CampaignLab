# SDK 底稿：上层现在碰了内核哪些地方

ADR 0045 第 2 条的盘点结果。2026-12-04 用 AST 和 grep 静态统计，没算 `getattr` / `importlib` 和字符串加载；从实例读字段的那部分是正则估计。用途：定 SDK 该暴露什么、先收哪里。内部改了，重新统计一遍再改本页，不往后追加。

内核 = `lab/core/engine/` 全包，加上顶层入口 `sim.py`、`simrecord`、`simbench*`、`simai_run`、`simproxy`、`simchecks`、`simcoverage`、`simshow`、`simstatic`（ADR 0036）。上层 = 其余全部代码，`tests/` 除外。

## 一、已经像公开接口的四个入口

| 入口 | 谁在用 | 现状 |
|---|---|---|
| `engine.ports.observe.Observe`（查询） | cnv 顶层工具、autoplay、simui、demo | 约 75 个只读方法，返回只读视图。最接近 SDK 的查询面 |
| `engine.ports.command`（`Command`、`queued`、`split`、`RunSwitch`；每局一个 `Commands`，含 `post` / `queue`） | simui、autoplay、cnv 顶层 | 命令面 |
| `sim.Sim(...)` + `.run(until, each)` / `.advance(frames)`，常量 `DT`、`UNTIL`、`QUIET`、`mmss` | demo、offline、playcheck、autoplay、simui、simproxy、graybox_cards | 跑局入口（推进只经这两个；`advance(1)` = 一拍）；常量散在 `sim` 模块上 |
| `engine.data.units` | cnv 顶层、proxy、mappage、autoplay、simui、docs 脚本 | 模板数据的实际入口。上层用公开的：`xml_chain`（沿继承链取 XML）、`module_blocks`（合并后的模块块）和各模板查询；读块的属性和子块用 `engine.ports.templates` 的 `blocks`、`attr`、`num`（12-08 起 `units` 不再转出 `_blocks` 等别名，引擎内各层也改走 `engine.ports.templates`）。12-06 上层已不调 `units` 的私有函数 |

声明式检查（`core/checks` 共 253 个文件）、`mapgen`、`campaign` 基本不直接碰内核：checks 只有 3 处，mapgen 和 campaign 是 0 处。它们走 `parts.Mission` 这种描述，由 `simchecks` 驱动。这正是 0045 想要的形状。

## 二、绕过入口的地方（按量排，收的时候从上往下）

| 上层 | 碰了什么 | 约几处 | 该走的接口 |
|---|---|---:|---|
| ~~`simui/game.py`、`demo/run_demo.py`、`autoplay/autoplay.py`~~ | 12-06 收完：读全走 `Observe`（新增 `first('threat'/'death')`、`known_at()`、`stalled(quiet)`），推进走跑局接口 `run(until, each)` / `advance(1)`，回放经命令端口 `Commands.queue`；三处只剩造局、`run` / `advance` 和 `commands` | 0 | — |
| ~~经 `Observe` 拿到物体后读字段（offline、graybox_cards、autoplay）~~ | `b.owner`、`hp`、`x`、`y`、`template`、`weapons`、`alive` 等 | 0 内部字段（12-11 收：见下"物体的公开字段"） | `Observe.FIELDS`；内部的走端口方法 |
| `mappage/garrison_cover.py`、`core/plans/plan.py` | `units._blocks`、`_attr`、`_chain`、`_xml`（私有） | 0（12-06 收完，原 4） | 已改走 `units.xml_chain` 和 `engine.ports.templates` |
| `core/audit/contain_audit.py` | `attach._native` 和 `TERROR`、`C4`、`DRONE` 等常量 | 0（12-06 收完，原 7） | 已改走 `attach.retail_shape(head, inner)`：答这块是哪种已建模的原版附着块 |
| `core/inventory*`、`simui` | `simcoverage` 的 `refined`、`name_state`、`status_modelled` 等 | 10（12-11 A592 定：不收） | 9 处在 `inventory*`：它们就是覆盖报告的生成器（按名字搜模拟器源码、拿探针局试脚本名），本来就得看内部，同 `simcoverage` 在 test_ports EXEMPT 里的理由，不是 SDK 调用方；1 处 simui 覆盖页要条目原文和"已登记"标记。SDK 调用方问"建模了没有、游戏里靠什么"走 `capability.table` / `Observe.capabilities`（已接受 census 条目），不再加转手 |
| ~~`core/analysis/offline.py`~~ | `sim.terrain_rules.ours(sim.HIGH_STEP)`，穿过 `sim` 取子模块 | 0（12-11 收：直接 import 读图层的 `terrain_rules`，`sim` 不再转出它） | — |

**物体的公开字段（12-11，A592）。** `Observe.FIELDS` 是一个物体能被上层直接读的字段：`name template owner serial alive x y z angle hp max_hp health speed vision radius surface kinds scenery weapons upgrades team goal target status`——游戏适配器能给的（名字、位置、血量、状态）或从模板数据能静态算出的（kinds、weapons、speed、radius）。其余（`path`、`engaged`、`close_since`、`died_at`、`life_end`、`deleted`、`ready_at`、`guessed` 等）是模拟器的簿记，算内部：上层要用改问端口方法——`destination(b)`（路的终点，站着为 None）、`fighting(b)`、`killed(b)`（打死的：不是删除、不是寿命到期）、`ready_at(b, power)`（能力冷却到哪一帧）；实在只有模拟器有的，走声明过的内部门 `state(b)`。游戏适配器的 `GameThing`（`testbench/gameport.py`）读的和标"没读"的字段都得在 `FIELDS` 里。

验收（`tests/guards/test_ports.py`）：① 端口外、走端口的读者（READERS、READER_PARTS 所在文件、mapcalc、gameport），在一个函数里从 `.living()` / `.things()` / `.thing(` / `.contents(` 拿到的变量上读 `FIELDS` 以外的属性（端口方法名除外），守卫红；种一处 `b.path` 必红。② `GameThing` 的字段 ⊆ `FIELDS`。只认这四种取法、同一函数内绑定，传参进别的函数后读的看不到（启发式，挡新代码的常见写法）。

模块级引用合计约 96 处。按区域分：cnv 顶层 33、simui 17、proxy 12、inventory 8、demo 8、autoplay 8、mappage 5、checks 3、units 1、docs 1。

## 三、能力来源（原生 / 注入 / 退路）：能力表和注册口

12-11 起建（0045 第 3、4 条），第一个注册样例是 D 线接进 a1 的"同速"（CNVSync）。之前只有零散几块：`Mission.ext` 一位开关写 `ra3ext.allow`（`core/modkit/model.py`、`core/modkit/package.py`），`simcoverage` / `Observe.unmodeled()` 只答"模拟器建模了没有"。

**设计**（`engine/ports/capability.py`，内核端口旁，不另起 SDK 包）：

- **一项能力 = `Capability(name, game, sim, fallback, uses)`。** `game` 是游戏里怎么实现：`native`（原版引擎本来做得到）或 `inject`（要经启动器注入，0028）；`sim` 是模拟器建模没有；`fallback` 是没注入时游戏里的替代做法，空 = 不可用；`uses(mission)` 答这关用没用到它（只读任务描述，不跑局）。
- **注册口 = `register(cap)`。** 原版没有的新功能各注册一项；名字重复或 `game` 不是两种之一当场报错。注册表在端口模块里，上层不在自己代码里写死"这里有注入"。
- **问"现在靠哪种" = `source(cap, mission, launched)`。** 原生答 `native`；注入的，任务开了 `ext` 且经启动器（`launched`）答 `inject`，否则有退路答 `fallback`、没有答 `none`。
- **合成一张表 = `table(mission, unmodeled, launched)`。** 行 = 这关用到的注册能力 + 建模缺口（`(类, 名)`，来源记 `native`、`sim` 记否），每行 `name / game / sim / fallback`。缺口可以给一局的 `w.unmodeled`，也可以给 `simcoverage.census` 的条目，两边同一种行。
- **查询 = `Observe.capabilities(launched=True)`**：这局任务 + 这局遇到的缺口。

**同速（第一个样例）**：`game=inject`、`sim=False`（模拟器没有 CNVSync，`formation.py` 只是数据半边）、`fallback='按钮藏、功能缺席'`（不经启动器 `package.UICELL_APT` 的两个按钮默认藏）；`uses` = 任务开了 `ext` 且 `ext_logs` 有 `uicell*` 词（`capability.panel_cell`，`package.ext_big_files` 打包按钮用的是同一个函数），或摆了带 `ModuleTag_CNVSync` 的宿主（台子）。

**脚本扩展层（Lua，D256 只读调查，12-12）**：原版 1.13 自带 Lua 4 脚本引擎，**加载地图时会读地图同目录的 `Scripts.lua` 和 `ScriptEvents.xml`**（我们的关即 `data\maps\official\<图>\`）。**S1 上台已验（12-12，D256）：能**——放进 mod big 的地图目录 `Scripts.lua` 在加载地图时执行，覆盖原版同名事件函数生效，不经启动器；`ExecuteAction` 带玩家 / 物体参数（按名字或 self）的动作生效（改钱、杀指定单位，WB 条件看得到）；但 **`SET_COUNTER` / `INCREMENT_COUNTER` / `SET_FLAG` 从 Lua 调不到地图的计数器和旗标**，`EvaluateCondition` 试过的条件也都不返回真，所以 Lua → WB 交接走物体（杀 / 刷一个具名哑物件，WB 用 `NAMED_DESTROYED` 等条件接）。Lua 由单位事件驱动（单位模板挂 `LUAEventListBehavior`，事件有出生、死亡、受伤、进出区域、到达路径终点、通用事件等），能用 `ExecuteAction` / `EvaluateCondition` 调任意 WorldBuilder 动作和条件，另有约 40 个对象函数；没有每帧事件，WB 脚本也不能直接调 Lua（刷一个挂事件表的物件代替）。所以**不经启动器就有一层原生 Lua**（`game=native`）；注入再往同一个 VM 注册新函数（界面按钮、头顶文字等，`game=inject`，退路 = Lua 里判断函数是否存在）、把按钮点击和全局出生 / 死亡回调进 Lua。注意模拟器不跑 Lua：用它写的逻辑对拍不了，建议只放界面 / 表现层，胜负和刷兵留在 WB 脚本；读档后 Lua 全局状态大概率不保留，关键状态放在 WB 那边（旗标 / 计数器由 WB 脚本按物体变化来写）。下一步：打包接口（每关可选 `Scripts.lua`）；计数器 / 旗标要直通得靠注入注册函数。

**验收**（`tests/modules/test_capability.py`，能抓变异的最少几条）：① a1（`formation.panel` 之后）的表里有同速，经启动器答 `inject`、不经答 `fallback`；去掉 `uicell` 词的任务表里没有它；② 没退路的注入能力不经启动器答 `none`；③ 重复注册、`game` 写错报错；④ 缺口行来源 `native`、`sim` 否。改掉 `source` 的分支、`uses` 的条件或 `table` 漏缺口，都有一条红。

## 四、建议的先后

1. 新代码起就守 0045 第 2 条；改到上表里的文件时顺手收。
2. 最先收的两处：`Observe` 补事件记录和单步推进（12-06 已收，simui、demo、autoplay 改过去）；`units` 分出公开的模板查询（B 在做）。
3. 能力表 12-11 已建（第三节），同速是第一个注册样例；以后每个原版没有的功能注册一项。

## 五、"算"的三个动作（ADR 0047）：需求和验收

调用方是地图施工脚本（Codex）和以后的检查台。三个动作放在同一个上层模块里（不进 `engine/`），每个都能用 Python 调，也能用命令行调、打印 JSON。

- **读图**：输入是任意一张 `.map` 的路径（包括还没提交的）或关名。读图只走地图读写层（`lab/mapio/`：mapfile、mapscript、mapterrain、mapxml、mapcache、maplight、terrain_rules、refpack_lz、sagehash；12-09 从 `lab/campaign/` 搬来，旧位置留两行转手，照旧 `import mapscript`）的两个入口：`mapscript.load(src)`（`.map` 路径、mod 名或 `.big`、原版关名、`archive.big::内部路径`、字节 → MapFile；写回用 `mapscript.save(m, path)`，任意 `.map` 块级逐字节往返，WorldBuilder 存的也是，`tests/tools/test_mapfile.py`）和 `mapterrain.terrain(m)`（地面事实）。不另写读图代码；`maprender.load` 只是转手。
- **结果指回地图**：每个结论都带坐标、最近的命名点（路点或角色）和格子号，可以直接叠画到预览图上。
- **查路**：输入地图、单位模板或编队（模板加人数）、起点、终点。"路能走""终点能站""整队能过"三项分开报。走不通时报第一个卡点：位置和原因（没有路、站不下、队形宽度过不去、桥面没接上）。走得通时报路线和按移动速度算的时间。
- **量抵达和接战**：输入出兵点、编成、命令（走 / 攻击移动 / 攻击）和目标。报第一个单位抵达、过半数抵达、第一次开火的时间，各带位置。
- **在原图上截一场仗**：引用图上现成的楼、驻军位和街口，临时加部队和命令，跑到分出结果或到时限。报交战时长、双方战损、据点是否失守、楼还能不能重新驻军。临时输入不写进正式任务描述。
- **验收**：每个动作至少一条测试读写到临时目录的 `.map`（证明"没提交也能读"）。查路要复现 A1 桥面那次问题：桥面不铺进可走格子时，收费站到逃逸点报"桥面没接上"，卡点在桥上；修好后报能走。最后按 ADR 0047 验收：Codex 下一张图交付前能从命令行调用。
- **先后**：查路 → 量抵达 → 截仗，一个动作一个切片。
- **查路已做（12-09）**：`python -X utf8 lab/core/analysis/mapcalc.py route <.map 或关名> <模板或中文单位名> <起点> <终点> [--count N]`，起止点写命名点或 `x,y`，打印 JSON；Python 里 `mapcalc.route(...)`。地图开成一局不跑的模拟（`open_world`，读图只在这一处），路线是模拟器自己下 move 令算的，楼的占地算在里面；约 3 秒，照布局生成的图要先写临时 .map，约 7 秒。"整队能过"是推断：游戏里每个单位各自找路、多窄都过，报不过只说明队伍要拉成单列。测试 `tests/modules/test_mapcalc.py`。
- **量抵达已做（12-09）**：`mapcalc.py arrive <图> <出兵点> <move|attack_move|attack 或 走/攻击移动/攻击> <目标> --unit 灰熊坦克:3 [--unit …] [--foe 动员兵:5@<点> …] [--max-s 180]`；Python 里 `mapcalc.arrive(...)`。编成全摆在出兵点、一道命令，逐帧跑到全员抵达（有敌时还要开过火）、全灭或到时限。报 `first` / `half`（第一个、过半数那个抵达：秒数从下令算、谁、位置）、`fire`（我方第一枪：谁、在哪、打谁、目标在哪）、`fired_on`（对方第一枪）。抵达 = 走 / 攻击移动到自己那格站位两格内（整队下令时每人分到一格）；攻击 = 开始朝目标开火。`--foe` 摆的敌人归 `CalcFoe`（`open_world` 让它和玩家互为敌对，草稿图没有敌方），名字 foe0、foe1…，攻击的目标可以写它们。没按真实开局散开摆兵（全叠在一点）。**看到的问题（没修，模拟器的）**：A1 美术版收费站往逃逸点"攻击"崖上的锤子坦克，守护者（射程 150）停在低处离目标 183（高差 211）一直不开火、被打死；同高度的攻击正常。
- **列名字（12-11，ADR 0046 验收的卡点）**：`mapcalc.py names <图>` 打印具名物体（`name template owner x y enterable`）和路点，其余三个动作的位置写这些名字。验收记录：没读过仓库的会话只看 `sim-quickstart.md`，约 76 秒算完"6 维和打 5 动员兵守的东码头仓库"和"开盾清楼"两问；最耗时的是找楼名和坐标（白跑一局），即此动作。没补的：命令行不能先放技能（开盾清楼要 Python）。
- **截仗已做（12-09）**：`mapcalc.py battle <图> --ours 维和步兵:6@<点>/attack/<楼> [--ours …] --theirs 动员兵:5@<楼> [--theirs …] [--hold <楼>] [--max-s 180]`；Python 里 `mapcalc.battle(...)`。每行 `单位:数@位置[/命令[/目标]]`，位置写楼名 = 这队先进楼（开打前最多等 30 秒），命令同 arrive，不写命令就照没下令那样自己打。跑到一方死光或到时限。报 `first_shot`（第一枪，从开打算）、`fight`（第一枪到结束）、`ours` / `theirs`（按模板 [阵亡, 总数]）、`*_left`；`--hold` 给出据点的开打时 / 结束时归谁、楼里几人、`lost`（开打时守它的一方不再守住）、`regarrison`（玩家的步兵现在能不能派进去，用 `Observe.garrisons` 判断）。临时输入只在这一局里，不写进任务描述。例子（A1 美术版西码头仓库）：6 个维和打 5 个动员兵守的仓库，28 秒全灭、楼没丢；4 辆守护者打楼，动员兵被打出楼、楼失守、可重新驻军，但出楼的动员兵和坦克谁也不打谁，跑满时限（模拟器的行为，照实报）。
