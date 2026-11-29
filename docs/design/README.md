# 游戏设计（策划线）

这个文件夹管战役关卡的"游戏设计"这一层：玩家的体验是什么、每一段让玩家在什么之间取舍、设计师为什么这样排。用户 2026-10-27 开的策划线，关卡线以后按这里返工。

**从 [charter.md](charter.md) 读起**：一关好玩要具备的四个条件（自主、胜任、代入、节奏），以及从想法到成品的 7 步工作流和每一步的闸门。2026-10-28 起关卡按层批量产出（[ADR 0008](../adr/0008-levels-by-layer.md)）：第 1 层剧情与流程 → 第 2 层地图内容 → 第 3 层摆放与机制，每层 27 关做完、用户过了闸门再下一层。其余文件都挂在工作流的某一步上：

| 文件 | 是什么 | 工作流里的位置 |
|---|---|---|
| [question-handbook.md](question-handbook.md) | **出题手册**（[ADR 0010](../adr/0010-question-first.md)，2026-10-30 起关卡先出题）：题卡模板、"好题"自查清单、堵平推和拆源的六种结构、机制推论表、题型库（星际 2、指挥官挑战、心灵终结） | 第 2 步：题卡 |
| [curriculum.md](curriculum.md) | **课程表**初稿：9 个考点按教练合考排进 27 关，每关用途、一句话巧解、难度波浪 | 第 1 步：课程表 |
| [floor-rules.md](floor-rules.md)、[floorcheck.py](floorcheck.py) | **底线规则**（2026-11-04，草稿关）：只拦一定不好玩的七种情况，五条在攻略页上自动查 | 草稿关的检查 |
| [pressure-curves.md](pressure-curves.md) | 原版 4 关的压力曲线：每波什么时候、多少、什么兵、从哪来，时间压力从哪来；只当参照和诊断，不设达标线 | 草稿关的参照 |
| [difficulty.md](difficulty.md) | 原版第 6 关以后和起义时刻的**难度语言**（11-29）：七种施压手法各想制造什么感受，三档难度拧哪几只旋钮 | 难度卡的参照 |
| [draft-inventory.md](draft-inventory.md) | 27 关离草稿策划稿还差什么：好玩假设、旧策划稿对照、地图、机制分类、建议顺序 | 草稿关的盘点 |
| [cards/](cards/) | 候选题卡：A4、S1、J7 各 3 张，带评委挑出的漏洞和推荐顺序 | 第 2 步 |
| [charter.md](charter.md) | **设计总纲**：四个条件、工作流（三层、先横后纵）、问题归层。分层顺序已被 ADR 0010 取代，四个条件仍用 | 入口 |
| [story-questions.md](../archive/story-questions.md) | 第 1 层开工前要用户一次定的剧情问题：三个结局、三条背叛、地点和关名、自由号、新角色的名字，各带推荐 | 第 1 层 |
| [flow/](flow/README.md) | **流程剧本**：模板、角色表、机器检查 `flowcheck.py`，每关一份（简报、镜头、台词原文、目标原文、玩家靠什么知道下一步、胜负台词）；校准用的三关 A4、J7、S1 | 第 1 层 |
| [maps/](maps/README.md) | **地图内容稿**：每段发生在什么地方（场所、地标、第一眼、讲故事的布景、玩法要的地形），每样标状态（有 / 要改 / 要加 / 关卡摆 / 美术），机器检查 `mapcheck.py` 汇总给地图线、关卡线、美术的清单；先做 A4（ADR 0009） | 第 2 层 |
| [campaign.md](campaign.md) | 战役总表草稿：27 关的一句话概念、新花样、类型、出生布局、难度位置，标出重复、撞车、断档；最后是用户 2026-10-27 定下的 6 条，和 2026-10-28 定下的副指挥官（缩小版） | 第 0 步 |
| [principles.md](principles.md) | 36 条设计准则（P24～P28、P36 是地形和空军，P29、P30 是敌军构成和克制，P31 是关的规模跟着战役位置走，P32～P35 是用户给第 1 层的审核标准：故事和人物、解法、意外、保底），按四个条件归组，标明在哪一步检查；每条写准则、为什么、出处 | 第 0～5 步的检查清单 |
| [a4-redesign.md](a4-redesign.md) | A4 试点：走完第 1～3 步（概念、体验设计、纸面原型和推演），写好第 5 步的试玩问题和给关卡线的实现清单 | 第 1～5 步的样板 |
| [skirmish-ai.md](skirmish-ai.md) | 自己写遭遇战 AI：AI 数据能改到哪一层（开局、状态、队伍编成、地图旗标切换、头像、语音），拿来控难度、每段换敌人构成、做副指挥官；第一个要测的检查 | 第 2～4 步 |
| [plan-template.md](plan-template.md) | 策划案模板的增补建议，以及 plancheck 能查什么（只是建议，策划案和编译器归关卡线） | 第 3～4 步 |
| [playtest.md](playtest.md) | 给用户的试玩问题：玩哪两关原版，每关问什么；A4 的问题在试点里 | 第 5 步 |
| [toolbox-allied.md](toolbox-allied.md) | 盟军 A1–A9 工具箱成长表草案（11-22）：每关能造、给的、新东西、考什么，撞车和火力缺口 | 第 1 步：课程表 |
| [teardowns/](teardowns/) | 准则的证据：原版任务的拆解卡，加布局卡和测量数据 | 证据 |

和其他文档的分工：
- [story/map-language.md](../story/map-language.md)、[story/plans/retail/](../story/plans/retail/)：原版**怎么做**（机制层，从脚本反推，带脚本名作证据）。拆解卡直接引用它们的事实，不重复抄。
- 这里：原版**为什么这样做**，以及我们该怎么做。

## 现状（2026-10-29）

- **现在做的：第 1 层（剧情与流程）**。[story-questions.md](../archive/story-questions.md) 的 5 题用户 2026-10-28 全按推荐定了（[campaign.md](campaign.md) 第六节）；流程剧本模板和校准用的三关（A4 护送、J7 突击、S1 基地对抗）写好了，示意图画在实际地图上（有地图的关）。2026-10-29 用户加了五条审核标准（故事和人物、地图不留空地、多种解法、意外、保底援军），模板照它们加了必填项（P32～P35，[flow/README.md](flow/README.md) 第 16～20 条），三关按新模板重写。同日 [ADR 0009](../adr/0009-one-level-through-all-layers-first.md) 改了顺序：**A4 先走完全部层**，流程稿过审后接着做 A4 的地图内容稿（第 2 层的模板也在 A4 上定），关卡线把它做进游戏；S1、J7 排在 A4 之后，其余 24 关等 A4 在游戏里过了再批量。A4 的流程稿把第 2、3、5 条写成了关卡线照着摆的 `摆放要求`（[flow/README.md](flow/README.md) 第 21 条）。A4 流程稿用户 2026-10-29 初看已过（"初看没有问题，可以这样做"），第 2 层的模板和 A4 的地图内容稿写好了（[maps/](maps/README.md)），等用户在查看器的"地图内容"里看。下面"在等别人的"属于第 3 层，按 ADR 0008 冻结，不再催。
- **做完的**：
  - 36 条准则；
  - 8 张拆解卡；
  - 4 份全原版实测：布局、地形、空军、敌军构成（[teardowns/data/](teardowns/data/)）；
  - A4 试点走完第 1～3 步，返工前的试玩已答（用户 2026-10-28："基本上可以平推"）。
- **在等别人的**：
  - 关卡线照 [a4-redesign.md](a4-redesign.md) 的实现清单改 a4.md（编译器的词都已经有了）；
  - 地图线照地块用途表改 festival。
  - 这两件做完，A4 返工后再试玩一次（12 个问题）。
- **用户 2026-10-28 定了**：副指挥官用缩小版，只放在剧情里有友军的关（目前只有 J5），不做合作联机（[campaign.md](campaign.md) 第五节）。
- **在等关卡线测的**：自己写的 AI 能不能用地图旗标切换状态、每段只派指定的兵（[skirmish-ai.md](skirmish-ai.md) 第五节）。通过了，P29 的每段换构成就能交给 AI 做。
- **以后各关返工**：照 A4 的样子补走第 1～3 步。每关第 2 步就写每段的敌军构成（P29），第 3 步写地块用途表（P24～P27）和空军（P28）。

## 拆解卡怎么拆

每张卡先写 MDA 三层（机制 → 动态 → 体验），再回答 8 个问题：

1. **体验目标**：一句话，设计师想让玩家感受到什么。
2. **关键决策**：每一段玩家在什么之间取舍，为什么是真取舍。
3. **新机制怎么教**：教、练、考、变各在哪里。
4. **张力曲线**：紧张和喘息怎么交替，按分钟画一条粗线（`█` 0～5 格）。
5. **信息**：玩家什么时候知道什么；后果看不看得见；失败了知不知道错在哪。
6. **剧情转折是不是正好就是玩法转折。**
7. **地图**：哪条路、哪块地在支撑这些决策；出生点在可玩区的什么位置、背后是什么、目标在哪个方向多远、有几条路、奖励摆在哪（实测见布局卡）。
8. **敌军构成和克制**（2026-10-28 加）：每段来哪几种兵、各专打什么；玩家那时手里有什么克制它们；构成怎么随段变；地形（驻军楼、高地）和微操怎么帮着克制；敌人之间有没有互相打、能不能借（实测见 [data/units.md](teardowns/data/units.md)）。

最后一节"可以借的 / 不该照搬的"把卡片连到准则编号上。

读法约定：
- 方括号里是原版脚本名（出自 `work/retailref/`，经 `plans/retail/` 的反推策划案转引），是事实的证据。
- "推断"：从脚本行为推出来的设计意图，原版设计师没说过。体验目标几乎都是推断，要靠试玩验证。试玩推翻了的推断直接改掉，写明是哪次试玩改的，不和新结论并存（伊贺卡 2026-10-28 就是这样改的）。
- 非红警的关（星际 2）用公开资料，每条事实注明出处网址。

## 拆了哪些

| 卡片 | 原版 | 类型 | 对照我们的 |
|---|---|---|---|
| [iga](teardowns/iga.md) | 起义时刻 盟军 1 伊贺国 | 护送 → 建基地 → 限时找人 | A4（护送 + 新单位教学） |
| [odessa](teardowns/odessa.md) | 红警 3 帝国 3 敖德萨 | 护航 → 英雄单位 → 拆基地 | A4、S2 |
| [stalingrad](teardowns/stalingrad.md) | 红警 3 帝国 2 斯大林格勒 | 建 → 攻 → 守护送路线 | A4、S6、J5 |
| [miyako](teardowns/miyako.md) | 起义时刻 盟军 3 宫古岛 | 基地对抗（会逃跑的首领） | A7 |
| [yokohama](teardowns/yokohama.md) | 红警 3 帝国 7 横滨 | 英雄开路 → 占点 → 守倒计时 → 限时拆 | S6、J7、J5 |
| [facility](teardowns/facility.md) | 起义时刻 百合子 1 研究所 | 突击队 | J3、A5、J7、S5 |
| [zero-hour](teardowns/zero-hour.md) | 星际 2 自由之翼 零点 | 守点 + 限时 | S6、J5 |
| [devils-playground](teardowns/devils-playground.md) | 星际 2 自由之翼 魔鬼的游乐场 | 机关式（环境周期） | A3、J2、S8、A8 |
| [layout](teardowns/layout.md) | **全部 40 张原版战役图** + 我们 11 关 | 空间布局：出生点、可玩区、目标方向、路线、奖励摆放 | 全部 |
| [scale](teardowns/data/scale.md) | **全部 40 张原版战役图** | 关的规模随战役位置怎么变：主目标、段、地图变化、局面变化、动词、基地、英雄、倒计时，前期 / 中期 / 后期的中位数和下四分位（P31 的证据，由 [scale_measure.py](teardowns/data/scale_measure.py) 生成） | 第 0 步、第 1 层 |
| [telling](teardowns/telling.md) | **全部 40 张原版战役图** | 怎么告诉玩家现在该做什么：简报、开场、谁说话、目标原文、提醒、反派、胜负台词，各用了多少、多长；流程剧本模板的证据 | 第 1 层 |
| [retail-review](teardowns/data/retail-review.md) | **全部 40 张原版战役图**的脚本 | 用户五条审核标准在原版里的做法：怎么扩图、兵少时补援（只有深海一处）、背叛和科技兵力限制怎么演、奖励给什么；脚本能不能数玩家的兵（P33～P35 的证据） | 第 1 层 |
| [mental-omega](teardowns/data/mental-omega.md)、[mental-omega-missions](teardowns/data/mental-omega-missions.md) | 心灵终结（红警 2 mod） | 前一份是总体印象和玩家批评；后一份是关卡级做法：分几步放权、背叛的三层预警、增援挂在进度上、拆源头的奖励、一关里的人物（P31～P35 的证据之一，难度要减） | 第 1 层 |
| [terrain](teardowns/terrain.md) | **全部 40 张原版战役图** + 我们 11 关 | 地形复杂度（层、坡道、水、驻军楼、墙、隘口、俯瞰）和地图利用率（按阶段，只算走得到的地面）；末尾是给关卡线的生成器缺口 | 全部 |

布局卡的原始测量在 [teardowns/data/layout.md](teardowns/data/layout.md)（每关一行），由 [layout_measure.py](teardowns/data/layout_measure.py)（只读原版存档和 Mods 里我们编好的地图）和 [layout_table.py](teardowns/data/layout_table.py) 生成，改了地图可以重跑。玩家视角的时间线（每个时刻玩家看见什么）在 [teardowns/data/timeline.md](teardowns/data/timeline.md)，由 [timeline_measure.py](teardowns/data/timeline_measure.py) 生成，验收表在它开头。地形和利用率在 [teardowns/data/terrain.md](teardowns/data/terrain.md)，由 [terrain_measure.py](teardowns/data/terrain_measure.py) 生成（每张约 1 秒，`TERRAIN_PNG=<文件夹>` 出核对用的图）。玩家能不能造飞机、敌方据点有没有防空在 [teardowns/data/air.md](teardowns/data/air.md)，由 [air_measure.py](teardowns/data/air_measure.py) 生成。每段的敌军构成和玩家手里的克制在 [teardowns/data/units.md](teardowns/data/units.md)，由 [units_measure.py](teardowns/data/units_measure.py) 生成。

[teardowns/data/](teardowns/data/) 里另外几份是子 Agent 整理的原始事实（横滨、研究所的脚本时间线，星际 2 和设计理论的公开资料网址），拆解卡引用它们；横滨、研究所的关键几条已对照原版脚本原文核过。

读原版导出时注意：`work/retailref/*.txt` 里条件行末的后缀 `+0100000001000000` 表示这个条件**取反**（横滨 56 处、研究所 25 处）。不看后缀会把规则读反。`plans/retail/` 里更早的几份反推策划案有没有读反，还没复查。
