# A1 换 plan04 时的驻军名字映射（关卡策划线草稿，12-01）

接 [a1-plan04-requests.md](a1-plan04-requests.md) 第 3 条。只写映射和换图时要改的清单，**正式计划、任务脚本、检查、测试都还没改**，等 plan04 换正式图那一轮一起改。
数据：plan04 `layout.json` 的 `garrison_placed`（第 6 轮，20 栋）、`_named.txt`（a1old 原楼）、`cover_table.md`（每栋新楼都罩得住原位置，射程 150）。st_p1–p7、p4_guard 不换，不在本表。

## 1. 名字映射：42 栋 → 20 栋
留下的 20 个名字照用；被并掉的 22 个名字并进离它最近的新楼（括号里是两楼中心距离）。

| 新楼（模板，坐标） | 并进来的旧名字 | 计划 / 脚本用到吗 |
|---|---|---|
| fwd_w_1（8 人变体，3663,2309） | fwd_w_4（67）、fwd_sw_1（106） | 否 |
| fwd_w_2（8 人变体，3663,2443） | fwd_w_5（16）、fwd_w_6（37）、fwd_w_7（89） | 否 |
| fwd_w_3（Store01，3784,2392） | — | 否，但位置有问题，见第 2 节① |
| fwd_e_1（8 人变体，3932,2242） | — | 否 |
| fwd_e_2（8 人变体，3944,2375） | fwd_e_4（16）、fwd_e_5（55） | 否 |
| fwd_e_3（Store01，4005,2347，营东墙外） | — | 否 |
| **fwd_n_2**（Store01，3788,2509） | fwd_n_1（72） | 是：开场 `garrison_fwd_w` 进这栋；`yard`、`opening` 检查 |
| **fwd_n_3**（Store01，3892,2509） | fwd_n_4（28）、fwd_e_6（46）、fwd_e_7（43） | 是：开场 `garrison_fwd_e` 进这栋；同上 |
| **fwd_cover**（Store01，3732,2340） | — | 是：测试读模板 |
| fwd_se_1（Store01，3857,2166） | spy_back_e_9（100） | 否 |
| spy_back_w_1（8 人变体，3601,1893） | — | 否 |
| spy_back_w_2（Store01，3668,1940） | spy_back_w_4（37） | 否，但位置有问题，见第 2 节② |
| spy_back_w_3（Store01，3674,2033） | spy_back_w_5（20）、w_6（43）、w_7（93）、spy_back_e_8（106） | 否 |
| spy_back_e_1（Store01，3692,1790） | — | 否 |
| spy_back_e_2（8 人变体，3722,1893） | spy_back_e_5（14） | 否 |
| spy_back_e_3（8 人变体，3772,1805） | — | 否 |
| spy_back_e_4（Store01，3810,1929） | spy_back_e_6（51）、spy_back_e_7（82） | 否 |
| **sq_e1**（8 人变体，3476,1517） | — | 是：计划摆楼 |
| **sq_e2**（8 人变体，3446,1650） | sq_e3（80） | 是：计划摆楼 |
| **wash_house**（8 人变体，3231,1512） | wash_guard（73） | 是：东码头每波第一人进这栋（`missions/a1.py`）；测试 |

读法：计划和脚本只认 7 个名字（加粗）；被并掉的名字里只有 `wash_guard`、`sq_e3` 被计划和测试直接引用，其余 20 个只在地图里，删了没人找。

## 2. 交城区线前要先解决的（plan04 的位置和计划摆的东西撞了）
生成器看不见计划自己摆的东西（前进兵营、间谍路线），这几栋按中心距算就压上去了：
- ① **fwd_w_3 压在前进兵营上**：离 `sov_forward`（3800,2440，计划在这里摆苏军兵营，点表 r 65、不许建）51，离 `barracks_door` 17。要挪出营内院，或者不放（第 4 轮它本来就没放下）。
- ② **spy_back_w_2 堵在间谍路上**：离 `spy_approach`（spy_start → spy_bend → spy_alley → … → barracks_door）中线 4，Store01 半宽约 35；spy_back_w_1（34，半宽 28）、spy_back_w_3（35，半宽 35）也贴着路。巷子两侧是驻军楼没问题（原设计就是夹道），路本身要留通——要么挪楼，要么 plan04 给出新的 `spy_approach` 点列沿新巷子走。
- ③ 开场两名驻军兵站位是 `fwd_n_2` 偏移 [-115, 0]、`fwd_n_3` 偏移 [115, 0]：新图上西边那个落在 (3673,2509)，正好在 fwd_w_2 占地角上。换图时按实际占地重挑，原则：离要进的楼 ≤ 120、在开场镜头里、不压营内院。
- ④ **8 人变体 `CNV_Garrison8_SA_House02` 正式代码里还没有定义**：只在 `work/mapgen_probe` 的脚本里出现，`experimental/mapgen/export.py` 只会生成 `CNV_NoGarrison_` 变体。换图前要有游戏侧定义（ContainMax 8），模拟器 `capacity()` 也要能读出 8，否则 sq_e1/e2、wash_house 等 10 栋在台上和模拟器里不是 8 人。

## 3. 换图那一轮要改的（关卡线做）
- `docs/story/plans/a1.md`：`地图:` 换成新图模块；开局 `部队` 里删 `wash_guard`、`sq_e3` 两行；`sq_e1`、`sq_e2` 从 `wash_sq` 偏移改成 `在: sq_e1` / `在: sq_e2`（要新图点表里有这两个点，坐标和楼完全一样——`missions/a1.py` 的据点替换要求计划摆的位置等于地图楼的位置，浮点偏移凑不准）；`fwd_n_2`/`fwd_n_3`/`wash_house` 的点要跟着新楼坐标；第 2 节③的驻军兵偏移；`朝向` 编译时取地图楼的，不用改。
- `experimental/cnv/missions/a1.py`：`wash_house` 名字不变，不用改；`a1old` 专门的那段（门塞模板、`gate_main` 镜头偏移）按新图模块名改判断。
- `experimental/cnv/checks/a1.py`：`fwd_n_2`、`fwd_n_3` 名字不变；`yard` 的院子区从 P7 量到 `barracks_door`，新图营内院缩到 y 2300–2470，区要重核。
- `tests/content/test_a1_plan.py`：整条测试是"白盒 a1mc → a1old"的对照（第 64–145 行，读 `a1old.STRONGPOINTS`），换图后要改成对照新图；第 134–138 行写死 `HB_House04` 和 `wash_guard`、要求 `wash_house` 模板以 `SA_` 开头——8 人变体以 `CNV_` 开头，要改断言。
- `docs/design/flow/a1.md` 第 154 行提到 fwd_n_2、fwd_n_3、fwd_cover，名字都留着，不用改。
- 换图后重跑（读数都是旧图的）：`a1:split`、`a1:hold`（P1、P5 周边的楼变了；`wash_house` 离 P1 从约 200 近到约 163，东码头第一人更早贴 P1）、码头院口表、支线 `bribe_p1`（`wash_house` 从 3 人变 8 人，燃烧瓶清楼要更久）、`a1:yard`/`branch`（间谍路线、院子区）、`a1:opening`（进楼 2）；`a1.readings.toml` 里台上读数按新图重录。

## 4. 城区线第 10 轮的答复（12-01，取代第 9 轮的名单；来源：side-session-notes 里的 `plan-handoff.md` 第 10 轮"给关卡线"）
上面第 1、2 节是按第 6 轮图写的；第 10 轮图（18 栋 / 131 人）换图时以这里为准，**现在不改，留到换图那一轮**：
- 名字：fwd_w_3、spy_back_w_3 不放，分别并进 fwd_w_1、spy_back_w_2（第 2 节① 解决；② 所有命名楼离间谍路中线 ≥ 33，也解决）。计划和检查都没引用这两个名字。
- `tests/content/test_a1_plan.py:134` 的楼型断言：fwd_n_2 / fwd_n_3 / fwd_cover 换图后是 `CNV_Garrison8_SA_Store01` / `SA_House03` / `SA_House03`（不再是 HB_House04）；`:137` 断言 wash_house 模板以 `SA_` 开头，新图是 `CNV_Garrison8_SA_House02`，判据要改。
- 开场两名驻军兵（`docs/story/plans/a1.md:55-56`）：城区线核过**原偏移可用**（西 (3581,2516)，东 (3939,2536) 不在楼里），第 2 节③ 不用重挑；但东边那个从默认镜头看被 fwd_e_3 挡住、只露一点红——**用户 12-01 定直接修**：换图时把东兵偏移改成 `fwd_n_3` + (+115, +40)（原 [115, 0]），城区线在 plan04 台上核这个位置。fwd_n_3 新图只有 3 人（SA_House03）。
- 第 2 节④ 仍要做：两种 8 人变体（House02 变体、Store01 变体）只在城区线工作区（`units/unsellable.py` 的 `garrison8()`、`mapgen/export.py`），换图时必须一起进正式代码。
- `checks/a1.py` 只按名字读，不用改。
- 换图后重量 P1 时注意：`wash_house` 离 P1 更近（约 163）、变成 8 人楼，见交接里"近楼 + 燃烧瓶"那条——这个组合在新图上会更狠。
