# 用模拟器打一场小仗（入门）

不读模拟器代码，几分钟内摆兵、下令、推进时间、读结果。面向想拿模拟器算"这仗打得过吗"的会话（ADR 0045 的"算"那一半；接口盘点在 `sdk-surface.md`）。

## 最小例子（在仓库根目录运行，约 4 秒）

6 个维和步兵打一栋塞了 5 个动员兵的民房：

```python
import sys; sys.path.insert(0, 'experimental/cnv')        # 在仓库根目录运行
from simsmall import small_world, order, run_until
from engine.ports.observe import Observe
from glossary import template                              # 中文名 -> 原版模板名

PK, CON = template('维和步兵', '盟军'), template('动员兵', '苏联')
pks, cons = [f'pk{i}' for i in range(6)], [f'con{i}' for i in range(5)]
s = small_world([('house', 'AM_Apartments_01', 'PlyrCivilian', 2000.0, 2000.0)]        # (名字, 模板, 玩家, x, y)
                + [(n, CON, 'Soviet_1', 1950.0 + 25 * i, 2120.0) for i, n in enumerate(cons)]
                + [(n, PK, 'Player_1', 1500.0 + 25 * i, 1600.0) for i, n in enumerate(pks)], model=False)
obs = Observe(s)
house = obs.thing('house')

order(s, 'enter', cons, target='house')                        # 动员兵进楼（楼随之归 Soviet_1）
run_until(s, lambda: len(obs.contents(house)) == 5, max_s=20)
order(s, 'attack', pks, target='house')                        # 维和打楼
run_until(s, lambda: not obs.contents(house) or not any(obs.thing(n).alive for n in pks), max_s=180)
print(f'{s.t:.1f} 秒  楼 {house.hp:.0f}/{house.max_hp:.0f}  楼里 {len(obs.contents(house))} 人  '
      f'维和活着 {sum(obs.thing(n).alive for n in pks)}')
```

现在的输出：`24.5 秒  楼 2563/3000  楼里 5 人  维和活着 0`——6 个维和打不动满员民房。

## 在 A1 的 P4 打一场（坐标取自任务描述，ADR 0046 第 2 条）

位置写 `'关名:命名点'`（可再跟 `dx, dy` 偏移），坐标从那关计划指定的地图（`docs/story/plans/a1.md` 的 `地图` 行，现在是 `a1art` → `maps/a1art.py`，和下节命令行读的是同一张）的 `SITES` 取，地形一起载入；不再手写坐标。命名点上也能摆楼（如 `('wh', 'OD_Warehouse01', 'PlyrCivilian', 'a1:dock_e_house')`）：命名点只给坐标，楼的模板别猜，查 `mapcalc.py names a1art` 里同名那项的 `template`；要用图上那栋真楼（连周围地形、别的楼）就走下节命令行。A1 的图还在改，下面的数字会跟着变（测试只核对能跑、位置等于 `SITES`）：

```python
import sys; sys.path.insert(0, 'experimental/cnv')
from simsmall import small_world, order, run_until
from engine.ports.observe import Observe
from glossary import template

PK, CON = template('维和步兵', '盟军'), template('动员兵', '苏联')
pks, cons = [f'pk{i}' for i in range(6)], [f'con{i}' for i in range(5)]
s = small_world([(n, CON, 'Soviet_1', 'a1:st_p4', -50 + 25 * i, 120) for i, n in enumerate(cons)]
                + [(n, PK, 'Player_1', 'a1:st_p4', -75 + 30 * i, 450) for i, n in enumerate(pks)], model=False)
obs = Observe(s)
order(s, 'hunt', pks)
run_until(s, lambda: not any(obs.thing(n).alive for n in cons) or not any(obs.thing(n).alive for n in pks), max_s=120)
print(f'{s.t:.1f} 秒  动员兵活着 {sum(obs.thing(n).alive for n in cons)}  维和活着 {sum(obs.thing(n).alive for n in pks)}')
```

## 在真图上截一场仗（命令行，不写 Python）

`experimental/cnv/mapcalc.py battle` 读一张 `.map`（路径或关名，没提交的也行），引用图上现成的楼和命名点，临时加兵、下令，跑到一方死光或到时限，打印 JSON（约几秒）：

```
python -X utf8 experimental/cnv/mapcalc.py battle <图> --ours 单位:数@位置[/命令[/目标]] --theirs 单位:数@位置[/命令[/目标]] [--hold 楼名] [--max-s 180]
```

- `<图>`：`.map` 路径，或关名 / 地图模块名（A1 现在的图是 `a1art`，文件 `experimental/cnv/maps/a1art-game.map`）。
- 单位写中文名（`glossary.names()` 里的）或模板名；位置写 `x,y`、图上的命名点或楼名——写楼名 = 这队先进楼驻守。楼名和命名点：`mapcalc.py names <图>` 列出图上每个具名物体（模板、归属、坐标、`enterable` = 步兵能不能进）和路点；各名字的用途看那关计划（`docs/story/plans/a1.md`，如东 / 西码头仓库 `dock_e_house` / `dock_w_house`）。坐标以 `names` 的为准，别从计划里的偏移自己推（偏移是摆楼时的，图改过就不准）。`--ours` 是 Player_1，`--theirs` 是和它敌对的一方；两项都能写多次。
- 位置还能写 `名字,dx,dy`：从命名点或楼往外偏，如 `dock_e_house,300,300`（`route` / `arrive` 的起止点同样能写）。
- 命令同下面"常用命令"的 `attack` / `move` / `attack_move` / `enter`；不写就照没下令那样自己打。要先放切换技能就在命令前加 `/toggle:<按钮>`，开局先按再下令，例：维和开防暴盾清东码头仓库
  `--ours 维和步兵:6@dock_e_house,300,300/toggle:Command_ToggleRiotShieldSpecialPower/enter/dock_e_house --theirs 动员兵:5@dock_e_house --hold dock_e_house`
  （现在约 15 秒清完、剩 1 个维和在楼里、楼归 Player_1）。开盾在按的那一帧就生效，不用等，紧接着下 `enter` 就行（模拟器如此；游戏里切换按钮当帧生效台上读过，维和盾单独没读）。按钮名不对会报 `not a toggle of his`。
- 结果：`first_shot`（第一枪，秒）、`fight`（第一枪到结束）、`ours` / `theirs`（按单位 `[阵亡, 总数]`）、`*_left`；给了 `--hold` 还报这栋楼开打时 / 结束时归谁、`lost`、能不能重新驻军。归属里 `CalcFoe` 是 `--theirs` 那方；"楼拿下了"看 `hold.end.held_by` 是不是 `Player_1`——变成 `PlyrCivilian` 是清空了但没人占（`lost` 也是 true）。
- 另两个动作：`route`（能不能走到、卡在哪）、`arrive`（多久到、第一枪在哪），`-h` 看参数；Python 里同名函数 `mapcalc.battle(...)`。

## 要知道的几件事

| 事 | 怎么做 |
|---|---|
| 摆兵 | `small_world(objects, model=False)`：岛图，没有地图脚本、没有预摆物体，只有你给的。`model=False` 不用私有引擎模型（没有脚本时结果一样）。`(1180, 2375)` 周围约 1100 内是空地（例子的坐标都在里面），仗在这儿打 |
| 模板名 | `glossary.template('中文名', '阵营')`（阵营：盟军 / 苏联 / 帝国），全表 `glossary.names()`；民房 `AM_Apartments_01`（3000 血、5 人、只收步兵） |
| 玩家 | `Player_1` 是人类玩家；敌人 `Soviet_1`（还有空闲的 `Soviet_2`–`Soviet_6`，都和 Player_1 敌对）；`PlyrCivilian` 平民、`PlyrNeutral` 中立。名单在 `experimental/cnv/maps/island.py` 的 `PLAYERS` / `NEUTRAL` |
| 下令 | `order(s, kind, units, target=, pos=, force=)` → `(成功, 原因)`；`units` 一个名字或名字列表，哪一方的兵都能下。失败不抛异常，看返回值 |
| 推进 | `run_until(s, 条件, max_s)`：一帧一帧跑到 `条件()` 成立（返回 True）或超时（False），看返回值别当它一定成立；`s.advance(帧数)` 跑固定帧数。15 帧 = 1 秒，`s.t` 是开局起的秒数（例子里含进楼那 1.5 秒） |
| 读 | `obs = Observe(s)`；`obs.thing(名字)` 的 `hp`、`max_hp`、`alive`、`x`、`y`、`owner`、`template`；`obs.contents(楼)` 楼里 / 车里的人名；`obs.inside(兵)` 它所在的楼（物体，取名字用 `.name`；不在楼里是 None）——这两个都要传 `obs.thing(...)` 拿到的物体，不收名字；`obs.living()` 全部活物 |
| 楼打到 1/3 血 | 民房里的人一次全出来（满血、站在楼中心），楼变回平民，打楼的攻击令随即结束——"打下楼"的条件写 `not obs.contents(楼)`；还要拆楼得再下 `force=True` 的 `attack` |
| 闲着的兵 | 出楼后会不会自己开火，游戏里还没读过：仗没打完就给活着的兵下 `hunt` 或 `attack` |
| 地图脚本打驻军楼 | 游戏里脚本的 NAMED_ATTACK_NAMED 对楼里有活人的楼不起作用（已对拍，满血、37% 都一样），兵原地不动；`order(..., 'attack')` 是玩家下令那条路，游戏里接不接还没读过 |
| 清楼 | 维和开防暴盾（`order` 不管，用 `s.commands.do(Command('toggle', 'test', units=..., args=(('button', 'Command_ToggleRiotShieldSpecialPower'),)))`）后 `enter` 敌占的楼：每进一个，和楼里一个人同归于尽（已对拍）。6 个盾维和清掉 5 人的民房，剩 1 个进楼。开盾当帧生效，紧接着下 `enter`，不用等；命令行写法见上节 `/toggle:` |
| 开局就在楼里 | 先 `order(..., 'enter', ...)` 再 `run_until` 等进满（例子那样），兵离门近一两秒就进去 |

## 常用命令

| kind | 参数 | 意思 |
|---|---|---|
| `attack` | `target='名字'`；`force=True` 打自己人 / 中立 | 打一个目标，打死为止 |
| `move` | `pos=(x, y)` | 走过去，路上不还手 |
| `attack_move` | `pos=(x, y)` | 边走边打，遇敌就打 |
| `attack_ground` | `pos=(x, y)` | 对地面那一点一直开火 |
| `face` | `pos=(x, y)` | 原地转向那一点 |
| `stop` | — | 停下 |
| `hunt` | — | 找最近的敌人打，打完再找下一个 |
| `enter` | `target='楼或运输车'` | 进楼驻军 / 上车 |
| `exit` | `units` 写楼或车的名字 | 里面的人全出来 |
| `sell` | — | 卖建筑 |

其余种类（造兵 `build`、放技能 `power`、站姿 `stance` ……）要带额外参数，见 `experimental/cnv/engine/ports/command.py` 开头的说明和 `KINDS`。

## 结果能信到什么程度

模拟器对着原版游戏一项一项量过（"已对拍" = 台上读数写进数据、测试核对相符；"推断" = 照数据写、没上台）。全表：`python -I -X utf8 experimental/cnv/inventory.py` 生成 `docs/engine/inventory.md`，按模块名搜。和这类步兵打楼有关的：

| 方面 | 状态 | 要注意 |
|---|---|---|
| 驻军（民房 `ContestableGarrisonContain`、进出楼、楼里开火） | 已对拍 | 整局对比（A1 码头守楼）模拟器偏强约 10 个百分点：台上楼剩 48%，模拟器 58% |
| 出楼位置 | 没建模 | 1/3 血全员出楼时模拟器放在楼中心，原版从出口出来：出楼后的那一阵交火会有偏差 |
| 驻军座位 | 不对拍 | 游戏里座位是随机的、逐局不同，模拟器固定取第一个空位：哪扇窗先开火会差几秒 |
| 索敌 | 已对拍 | 射程里同时有敌占的楼和步兵时，所有人先打中心更近的楼，挨打也不还手（原版如此） |
| 散弹、压制（维和的 `MetaImpactNugget`、`SuppressionUpdate`） | 已对拍 | — |
| 步兵、坦克地面移动和寻路 | 大部分已对拍 | 飞机起步加速、队形移动还有已知偏差（`docs/engine/pathing.md`） |
| 攻击站位（走近目标停在哪） | 已知差异 | 模拟器停在射程内 10 处（`ATTACK_SLACK`），台上停在射程边上的格点（数据算余量 0–1.5），站得近约 9；改小会让在 10 上对齐的交火读数变坏，维持（12-12，`work/re/a/a596/README.md`） |
| 脚本动作 / 条件、AI | 原版用到的按用量 100% 已对拍 | `small_world` 不带地图脚本和电脑 AI；要整关请走关卡的 `simchecks` |

一句话：同一摆法反复跑结果确定；和游戏比，已知的整局对比（A1 码头）剩血差约一成。拿它比方案（"6 个打不动，几个打得动"），别拿它当精确秒数；要精确就上台（`docs/engine/know-how.md`）。
