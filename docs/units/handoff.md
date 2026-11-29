# 单位线交接

## 2026-11-29 重开：建模线（每天用混元 3D 免费额度做模型）

用户 11-29 试玩 A1 白盒（楼是占位的，看不出旧金山）后重开这条线：地标、新单位、布景物件都要建模，每天用混元的免费额度做几个，积少成多。需求以关卡策划线的分镜（`docs/level/`）为准。

**混元 3D 网页版（11-29 实测）**：
- 每天 5 次免费生成（页面右上角"今日剩余生成次数"），只有"立即生成"扣次数；多视图（2–8 张：正、背、左、右、顶、底、左 45°、右 45°）、贴图、GLB 导出都含在免费里。只出整块网格（没有分部件）；会动的部件按零散小块切（`work/units/tripo_batch/split_turret.py`、`split_cyl.py`）。
- 11-29 改版成"3D Studio"：模型 V3.6，面数可选 2M / 1.5M / 1M / 500k / 50k；另有"图生低模""低模拓扑""组件拆分""UV 展开""纹理绘制"。**低模拓扑扣 1 次**（11-29 实测：提交即 4→3，约 1 分钟出结果；输入是右侧资产栏选中的高模，关掉"自适应面数"可填面数，选三角面；出的低模没有贴图、被重新居中，下载菜单 glb / fbx / stl / usdz）。图生低模、组件拆分等没试。旧地址 `/creation` 已 404，高模生成在 `/studio/creation/model/high`。
- 生成一次约 13 分钟（11-29 北京时间下午，2M 面）。第一次 13 分钟后报"服务器爆满，请稍后再试"、生成失败；当时次数显示扣了 1，刷新后退回 5，**失败不扣次数**。`hy_job.py` 遇到失败会截图退出，可以直接重跑；高峰期可能要避开（北京时间白天）。
- 每天能做几个：额度 5 个，一个地标要 1 次（失败重试不扣），实际卡在参考图审图和导进游戏，按每天 2–3 个地标 + 2 个备选版本排。
- 导出 GLB；导进游戏走旧路线：GLB → `tripo_unit.py <名>`（Blender 后台，`kind='prop'`：按占地宽度缩放、减面到预算、烘焙颜色和法线）→ `to_w3x.convert` 写 W3X 进 `Art/` → 物体 XML 引用模型 → 测试关截图。混元贴图偏白偏亮，进游戏前要按原版调色（`faction_grade.py` 的思路，地标没有阵营色）。
- 怎么跑：`sh work/units/tripo_batch/start_chrome.sh` 的同一个配置目录（调试端口 9333，用户在那个 Chrome 里登录过混元，登录还在）→ `python -I -X utf8 work/units/hunyuan/hy_job.py <名> <work/units 下的四视图目录或一张图> [面数]`（给图片文件就走"上传单图"，11-29 加）→ 同一个标签页不动，`hy_low.py <名> 15000 [--dry]` 做低模拓扑（输入是高模页里打勾选中的资产，点左侧"低模拓扑"带过去；新开的低模页点卡片、往隐藏上传框塞文件都不认；`--dry` 只设好不提交，截图核对后再真跑）。页面坐标是 CSS 像素，截图是设备像素（DPR 1.25，÷1.25）。页面没有"今日剩余生成次数"（没登录）就停下报总控。不注册、不登录、不付费、不点同意。
- 参考图：`work/units/hunyuan/concept_sf.py <名>`（Codex 调 GPT 出 2×2 四视图，`concept_gpt.views` 切成 front / left / right / back），每个地标出 a / b 两版挑优；风格提示要中等明度、不要纯白（游戏阳光下会发白）。

**清单（按优先级）**：
| # | 东西 | 用在哪 | 现状 |
|---|---|---|---|
| 1 | 科伊特塔（电报山顶白色凹槽圆柱塔 + 低矮门楼） | A1 | **11-29 进游戏了**（`CNCoitTower`，9000 面，见下一步 1）。高模 `work/units/coit/hunyuan/coit_hy1.glb`（99 万面）+ 混元低模拓扑 `coit_low1.glb`（16766 面） |
| 2 | 艺术宫（湖边圆顶 + 两翼弧形柱廊） | A1 | **11-29 进游戏了**（`CNFineArts`，9000 面，高 170 = 圆亭 49 米）：a 版右下 3/4 鸟瞰（`palace_a/gpt/v1_views/threequarter.png`，a 的四格不一致不能送多视图）→ 混元单图 1M（8 分钟，`palace/hunyuan/palace_hy1.glb` 99 万面）→ 低模拓扑 15000（20 秒，18451 面，`palace_low1.glb`）→ `tripo_unit.py palace` → `ice_kit.py CNFineArts`（亮度 ×1.14）。草坪和铺地一起删了，圆亭和两段柱廊立在地上 |
| 3 | 伦巴底街弯道花坛段 | A1 | 建议不建模：弯道是地形，花坛和树篱用原版灌木（`Civilian/*/Shrubbery`）摆，由地图工具做；分镜要特写时再说 |
| 4 | 保险车、游隼（设计见 `docs/story/units.md`） | A2 | **游隼 11-29 进游戏了**（`CNFalcon`，4668 面）：`tripo_unit.py falcon`（`kind='split'`，没有 `align` 时车体居中；宽 24，略小于守护者）→ `split_kit.py`（按盟军原版调色）。台上（一次性测试关 `work/units/falcon_hy/falcon_look.py` → `CampFalconLook`，守护者的副本穿它）：RTS 镜头和守护者并排认得出，开得动，开火从炮口出、铁锤中弹（`work/units/falcon/review/01_crops.jpeg`）。还没有 cnv 单位：游隼的机制在旧 `make_campnew27.py`，搬进 `experimental/cnv/units/` 归关卡线，搬时照 `chronolag.dress` 换模型。保险车待出四视图 |
| 5 | 布景 | 按分镜 | 原版 Civilian 38 套里没有旧金山；先查原版（纽约、圣莫尼卡、科德角的美式街景件），没有的再建模 |

**下一步（按顺序）**：
0. **11-29 晚：两座地标一起等总控看图** `work/units/palace/review/04_bench_look.jpeg`（一次性测试关 `work/units/hunyuan/sf_look.py` → `CampSFLook`：科伊特塔、艺术宫、伊凡钟楼、守护者一排，RTS 默认镜头拉远 1.8）。这轮修的：①科伊特塔颜色改成只对齐亮度（石材地标 `STONE` 按亮的那 10% 对齐原版证交所，一个系数 ×1.33，保留烘焙自己的暖色；原来按通道 ×[1.62 1.82 2.35] 往蓝拉、发冷白）；②塔顶扇形明暗块 = 混元低模拓扑自带的洞（平顶的三角扇缺三块，透出塔内），`import_low` 先补 ≤16 条边的洞（科伊特 43 个、艺术宫 14 个）；③`strip_ground` 只删下半截的绿色面（艺术宫的铜绿圆顶被当草删了，烘焙成一团花）。低角度截图等 A 线查 `PITCH_CAMERA` 的结论。**今天混元次数剩 1**。另：11-29 晚编 `CampSFLook` 时别的线的游戏在跑，构建往 Mods 新写了 `CampSFLook`——违反了"游戏运行时不往 Mods 写"，下次先查进程再编。worktree 没有 `work` 联接时 `bench_client.py` 要在主仓库目录跑（worktree 里 bench_start 找不到启动目录）。
1. 科伊特塔：截图 `work/units/coit/review3/03_bench_camera.jpeg`（RTS 视角拉远 1.8：塔、门楼、两侧几丛树，旁边伊凡钟楼和守护者，一眼认得出）、`work/units/coit/review/03_bench_look.jpeg`（近景斜视，看得到凹槽和顶部拱窗）。流程：`tripo_unit.UNITS['coit']` 带 `low=`（混元低模拓扑）：`import_low` 按高模原始包围盒把低模挪回原位（服务把它重新居中了，差约 0.01–0.03），`drop_far` 删掉中心或任一顶点离去草坪后高模超过 1% 高度的面（草坪、远处的树；只看中心会留下一块烘焙成黑色的长三角），16766 → 15031 → 塌缩到 9000（干净网格塌得动）→ 烘焙 → `ice_kit.py CNCoitTower`。测试关是一次性脚本 `work/units/coit/coit_look.py`（不进仓库）。贴着楼的几丛树还在（高模里树和楼焊在一起，`strip_ground` 删不掉），游戏距离看是灌木，可接受。
   **镜头**：`PITCH_CAMERA(0.3, 0.5, 0, 0)` 在 6 秒执行后画面没变（前后两张一模一样），参数或用法不对，真正的低角度截图没拍成；`ZOOM_CAMERA` 在开场脚本里有效；岛图上 `MOVE_CAMERA_TO` 后楼会落在画面底边，用 `bench_camera(x, y)` 对准世界坐标才居中。**坑**：worktree 里 `CNV_SDK` 必须写成反斜杠路径（`C:\Users\…\sdk\RA3ModSDK3`），正斜杠会让编译器把产物写到 `BuiltMods/mod.*` 而不是 `BuiltMods/mods/<名>/data/`，拼装报找不到 `mod.manifest`；`CNV_SDK=work/extsdk` 也不对（那是逆向用的 SDK，11-29 误编过一次，留在它 `BuiltMods/` 根下的 `mod/`、`mod.*` 已逐个删掉）。
   以下是 11-29 卡住时的记录。已有：`strip=True` 先删草坪板、绿色面和小碎块 `strip_ground`；`height=215` 按高度缩放；预算 9000、贴图 1024；`ice_kit.prop` 按 `STONE` 把烘焙色往原版 `NY_NYStockExchange` 浅石色靠。比例依据：原版地标网格约 3.5 单位/米（伊凡钟楼 `KR_IVANGBELLTOWER.NEWSKIN` 高 274 / 81 米、7207 面；自由女神像顶 352 / 93 米、6072 面；XML 里的碰撞盒高度小得多，别拿它当尺寸）→ 科伊特塔 64 米 ≈ 215。产物 `work/units/coit/game/`（预览 `preview.png`、`preview_top.png`）。
   **问题**：混元网格塌缩减面卡住，楼被压成一团、塔和门楼间拉出斜片。假设表：
   | 假设 | 区分它的运行 | 结果 |
   |---|---|---|
   | 树和草坪吃掉面数预算 | 不删：99 万 → 停在 37683 | 删掉草坪板、树叶后仍停在 29810，楼仍是一团 → 不是主因 |
   | 逐面颜色删会把楼打碎 | 逐面删褐色 / 按块中位色删 | 都打碎了（塔身阴影算成褐色；焊上后楼和树连成一块）。现在只删严格绿色 + 焊接后小于 300 面的碎块，板子和大部分树能去掉 |
   | 网格拓扑乱（非流形）让塌缩卡住 | 减面前体素重建（Remesh VOXEL 0.5） | 降到 11814 面，但烘焙几乎全白（预览看不见塔），绿色判定放宽时又误删浅色石头；代码已撤回，原因没查 |
   | 混元自己的低模拓扑能绕开塌缩 | 网页低模拓扑 15000 三角面（扣 1 次）→ 用它烘焙 | **成了**：16766 面、布线干净，去草坪后塌到 9000 不成团，烘焙不发白（见上） |
   以后的地标照这条走：高模 → 网页低模拓扑（约 1 分钟，1 次）→ `UNITS` 里加 `low=`。没有 ra3bench MCP 时用 `bench_client.py` 跑 `bench_start / bench_camera / bench_look`，设 `RA3_BENCH_SPEED=1`。
   环境：这个工作区（`.claude/worktrees/units-models-b50716`）没有 `work` 联接，跑脚本要设 `CNV_WORK=<主仓库>/work`、`CNV_SDK`；在这里跑 `tests/guards/test_architecture.py` 有 9 条因找不到配音仓库失败，跟本线改动无关。
2. **金门大桥塔（A1 分镜 1a 的焦点"雾里的大桥塔"）参考图已审过，等混元**：`concept_sf.py ggtower_a|ggtower_b`（一座塔 + 一小截桥面，不画缆）。a、b 的 v1 都错了：主缆朝左右张开（应顺着桥面前后方向），且细缆进混元会碎；b 加注"不画缆、桥面前后方向"重出 **`work/units/ggtower_b/gpt/v2.png` 通过**（四张能对上，中等明度国际橘）。11-29 送混元多视图时 `hy_job.py ggtower work/units/ggtower_b/gpt/v2_views` 没把图传上去（截图 `work/units/ggtower/hunyuan/ggtower_ready.png`：多视图列表空、"立即生成"灰），30 秒超时，没扣次数；页面显示当天剩 1 次（没刷新），一座要 2 次（高模 + 低模拓扑）就没再试。下次先查多视图上传那步（v2_views 里多一张 `threequarter.png`，可能超了或选择器变了），或改走单图（`threequarter.png`，艺术宫就是单图）。高约 227 米 → 按 3.5 单位/米约 800，太高，进游戏时按分镜远景定缩放。
3. 保险车出四视图。另外切好的混元车（钻地车、钩爪坦克；缩小射线车 11-23 已砍，面板盒见共享笔记 `tripo-to-units-1117.md` 第 3 节）照游隼在 `UNITS` 加 `kind='split'` 条目、`split_kit.MODELS` 加一行即可（苏军的按 `soviet` 调色）。

分支 `claude/units-models-b50716`，做完一件报总控，由总控验收后合进 main。工具代码在 `experimental/units/`，大文件在 `work/units/`、`work/reference/`（不进 git）。

## 硬约束

- 接入规矩（总控定的，`docs/architecture.md`「各线负责的文件」）：单位线管 `experimental/units/`、`docs/units/` 和 `experimental/cnv/units/` 里的外观接线；只换外观（模型、贴图、按钮头像、残骸、死亡特效），尺寸、血量、速度、机制归关卡线。每个外观函数都能用 `model=None` / `texture=None` / `cargo=None` 关掉。
- 时滞炮车的 `experimental/cnv/units/chronolag.py` 是总控特许单位线写的一次例外：机制照 `make_campnew35.py` 原样搬；合进 main 以后机制归关卡线，单位线只管 `dress()` 和外观。
- 要动关卡线的文件（`experimental/cnv/devices/`、`experimental/cnv/missions/`、`experimental/cnv/parts.py`、`experimental/cnv/build.py` 等），先在报告里说或者先问关卡线，不要等合并时才被发现；共用文件只加需要的那几行，用 Edit 改，不顺手重构。

## 现状

| 单位 | 外观从哪来 | 接进 `experimental/cnv` |
|---|---|---|
| 时滞炮车 `CNChrono` | GPT 四格图 → Tripo（分部件）→ `tripo_unit.py chronolag` → `chrono_kit.py`；按钮、头像 `ui_kit.py` | `chronolag.py`（`dress()` 默认穿：模型、按钮、头像、名字、展开时的青色光）；检查 `chronolag hit` / `packed` 在测试台上 PASS |
| 时滞炮车展开形态 `CNChronoDep`（2026-11-17 接） | Tripo 线交的混元模型，已切成 Hull + Turret（`work/units/chronolag_dep/split/`）→ `tripo_unit.py chronolag_dep`（`kind='split'`：转轴放到收拢模型的 `Bone_Turret` 上，炮管只转向、仰角固定；阵营色按 `panels` 里三块预留面板的盒子选，`mark_panels` + `panel_mask`）→ `chrono_kit.py` | `chronolag.dress` 把带 USER_1 的三个模型状态（展开、展开受损、展开重伤）换成它；`tests/test_chronolag_look.py`；`chronolag hit` PASS，台上看过：展开后换成新模型，炮管跟着目标转。炮塔下那块方形蓝板和侧面蓝块不在三块里，保持蓝色 |
| 冰幕工兵：冰墙 `CNIceWall` / 长条 `CNIceBar`、冰核 `CNIceSeed`、碎冰 `CNIceRubble`、工兵贴图 `CNIceEngineer` | 原版冰岛冰川 `IL_GLACIER*` 拼装（`ice_kit.py`），工兵只换贴图；按钮、头像是原版工程师的改色加雪花（`ice_kit.engineer_icons` → `ui_kit.py CNIceEngineer`） | `icewall.py` 默认穿（`dress_engineer` 贴图；名字、按钮、头像、冻冰按钮走 `look.py`）；`ice_block`、`ice_build` PASS，`a4 --check hold` PASS（2026-10-29） |
| 冰雕 `CNIceSculpt`（冰龙） | GPT 四格图 → Tripo 多视图 → `tripo_unit.py` 道具分支 → `ice_kit.prop` | `festival.sculpture` 默认穿 |
| 加固冰雕 `CNIceSculptHard`（A4 的 2、3 号广场，打不碎） | 同一条冰龙的烘焙图，压暗偏灰、放大 1.15 倍（`ice_kit.VARIANTS`） | `festival.reinforced`；`devices/ice_plazas.py` 给 `无敌` 的广场摆它（关卡线文件，改了两行）；`a4 --check hold` PASS |
| 雪堆 `CNSnowBank` | 高度场直接生成（`ice_kit.bank`，原版没有雪堆），贴图 `CNSnow` 程序生成 | `festival.bank` 默认穿；现在没有任务用雪堆（广场的墙是抬高的地形），只在 `ice_look.py` 里 |
| 车队运输车 `CNConvoyCargo` | 原版矿车，矿石模块换成原版雪地货柜（`convoy_kit.py`） | `convoy.py` 默认穿；A4 `stop`、`win` PASS |
| 自由号 `CNLiberty` + 女神像 `CNLibStatue` + 陀螺环 `CNLibRings` + 跃迁充能 `CNLibCharge` | 用户定的"飞起来的自由岛"（场景图 `work/units/libertyisle/gpt/h6.png`）→ 三视图 v4 → Tripo（整块）→ `tripo_unit.py libertyisle` → `liberty_kit.py`（女神像用原版纽约 `NY_LIBERTY`）；宽 280 是用户选的 | `liberty.py` 默认穿（`liberty.dress`）；敌方自由号报警时 `devices/carrier.py` 用 `liberty.charging` 点亮充能（总控放行的一行） |

**名字、技能按钮、生产按钮和头像**（用户 2026-10-29："新单位至少要把技能图标和名称改掉，模型先不改也可以"）：全部新单位都走 `experimental/cnv/units/look.py`。表 `LOOKS` 按单位写名字、类型、说明，每个技能的名称、说明和图标键；各单位函数上一行 `@look.named('<种类>')`，同一个函数造好几样东西时（冰墙的建筑也是冰雕、雪堆、闸门）调用处传 `look_as=`。RA3 的按钮挂在命令上，所以原版命令要复制成我们自己的 `Command_<单位>_<键>`，单位发布的 abilities 跟着换，脚本照旧按 abilities 按按钮。
- 技能图标 `CNA_<键>`（82×82）：`ability_icons.py gen` 每个阵营让 GPT 照三张原版技能图标出一张图标格，`write` 切开写进 `Art/CN/`。冰、建筑类道具（冰墙、冰核、冰雕、雪堆、闸门）没有按钮（`EmptyCommandSet`，原来显示地堡的"全部撤出"）。
- 生产按钮、头像：自由号用 Tripo 模型的渲染图（`button_icon.py compose`）；借原版模型的单位用原版图加自己的技能图标角标（`ability_icons.py badges`），和同一个工厂里的原版单位分得开；都由 `ui_kit.py` 写进 `Art/`。
- 冰、冰雕的头像：冰雕、加固冰雕用 Tripo 渲染图（`ice_kit.prop_icons`）；雪堆、船闸闸门（它是一道长条冰墙）用自己模型的透明底斜视渲染图（`retail_sheet.py` 多出的 `<模型>_icon.png` → `ice_kit.kit_icons`）；冰墙、冰核用冻冰墙的技能图标放大。
- 自由号炮塔（无人机，原版无人机都没有头像）用自由号的图；物体上没有 `ButtonImage` / `SelectPortrait` 时 `look.icons` 会补上。
- 单位面板只有一个技能格，命令集里排第一的技能占它（2026-10-30 测试台：把冲撞排到分离前面，冲撞出来了，子机开进去以后就没有分离按钮）。所以合体机甲母机只显示分离，冲撞看不到；分离是核心玩法，顺序没改。要不要把冲撞从母机上拿掉，归关卡线定。
- 测试台核对（2026-10-30，`names_look.py` 的 `CampNamesLook` 把全部新单位摆在一起，逐个点选）：名字、头像、生产按钮、技能图标都是我们的；开关类技能按下去，第二个状态的图标和说明也是我们的（干扰车试过）。
- 还是原版的：通用的卸载、撤出按钮（钻地运兵车；合体机甲母机的"全部撤出"是我们的分离）；纸鹤侦察机的双刃直升机撤出按钮——纸鹤还留着双刃的运输舱，能隐身载兵，按钮得留着（去掉会把装进去的兵困住），它该不该载人是机制，归关卡线定（生产按钮是双刃的图加纸鹤角标）；车队运输车、克隆体的头像（玩家造不了，`tests/test_look.py` 的头像检查把它俩列为例外）。

各单位外观的写法、参数和测试台上看出来的问题，写在对应脚本的开头说明和注释里（`liberty_kit.py`、`ice_kit.py`、`chronolag.py`、`liberty.py`）。截图在 `work/units/<单位>/review/`。

**构建依赖**：这些模型和图写在 SDK 共享的 `Art/` 里，不进 git。换机器或清过 SDK 要重跑：
- 只靠原版就能重建：冰墙、长条冰墙、冰核、碎冰、工兵贴图、工兵按钮和头像、雪堆、雪堆和闸门的头像（`ice_kit.py`，按钮头像还要再跑 `ui_kit.py CNIceEngineer CNSnowBank CNLockGate`），货柜（`convoy_kit.py`），女神像（`liberty_kit.py` 的一部分）。
- 技能图标：`work/units/abilities/<阵营>.png` 在就只跑 `ability_icons.py write`、`badges`，再 `ui_kit.py`；图标格丢了要重新 `gen`（GPT 每次画得不一样）。
- 只能从 `work/` 里的原件重建（gitignore，丢了要从 Tripo 账号重新导出）：冰雕和加固冰雕（`work/units/icesculpture/tripo/icesculpture_v1.glb` → Blender 跑 `tripo_unit.py icesculpture` → `ice_kit.py CNIceSculpt CNIceSculptHard`），时滞炮车（`tripo_unit.py chronolag` → `make_campchrono.py`；按钮、头像的图在 `work/units/chronolag/game/` → `ui_kit.py`），自由号平台（`work/units/libertyisle/tripo/libertyisle_v1.glb` → `tripo_unit.py libertyisle` → `liberty_kit.py`）。`ice_kit.py` 缺冰雕原件时跳过它、照做其余，并打印怎么补。
- 2026-11-10 照上面重建过一次（work/ 被清空后，三个原件从用户的 Downloads 放回），顺序和补的几步：三个 `tripo_unit.py`（Blender 共约 6 分钟）→ `ice_kit.py CNIceSculpt CNIceSculptHard` → `liberty_kit.py` → 自由号和时滞炮车的按钮、头像要先 `button_icon.py compose button|portrait work/units/<单位>/game/icon.png work/units/<单位>/game/<Button_…/Portrait_….tga>`（文件名见 `ui_kit.UNITS`）→ `ui_kit.py CNChrono CNLiberty CNIceSculpt CNIceSculptHard` → `make_campchrono.py`。按钮、头像的底板 `work/reference/<kind>_frame.png` 是从原版图算出来的，缺了 `compose` 会自己重建。`make_campchrono.py` 写完 `CNChrono` 模型后，拼样例 mod CampChrono1 那步因为缺试验目录 `work/units/shrinkvehicle` 的按钮报错，不影响战役（`chronolag.py` 只用 Art 里的模型和按钮）；`chronolag hit` PASS。worktree 里跑 `tests/test_look.py` 也要设 `CNV_SDK`。

- 2026-11-22 技能图标、加角标的按钮头像、冰工兵 / 雪堆 / 闸门的按钮头像又丢了一次（11-10 那次没人发现），按上面重做：三个阵营各出三版图标格，都用 v3（对比图在私有区 `work/logs/icons_1122/`）→ `write` → `badges` → `ice_kit.py CNSnowBank CNIceBar` → `ui_kit.py`；`CampNamesLook` 台上点选，名字、头像、技能图标、单位卡都是新图（列车点不中，没看到）。顺手修了两处：图标格按等分网格切会带进邻格的边框，改成每格取最大的连通块；四角的灰底改成透明（原版是透明的）。`compose` 里高的物体（冰龙）不再竖向超出，龙头不被裁。仍缺的模型（编出来是未解析引用）：冰墙 `CNIceWall`、碎冰、货柜，要跑 `ice_kit.py`、`convoy_kit.py`。

花费：GPT 出图约 20 张（订阅额度内）；Tripo 用了 180 积分（时滞炮车 80、冰雕 50、自由号 50），剩 3025。

Tripo 订阅：用户买的是包月（专业版，推测），2026-10-20 04:00（北京时间）开始，月度积分到 2026-11-20 04:00 重置、不累计。用户的计划：策划和关卡线做完再批量做新单位，避免返工；用户购买当天就在支付宝关了自动续费，所以 2026-11-20 04:00 到期后不再续；做新单位之前先问用户订阅还在不在，不在就请用户买一个月（每个单位约 80 积分，一个月 3000 积分够做三十多个），把要做的单位一次做完。

**单位语音**（配音线做，单位线接线）：线已接好，`icewall.py` 的 `voice_engineer`（事件名表 `VOICES`，配音线 2026-10-31 定稿），开关 `VOICE` 2026-10-31 已打开（关卡线把包装进了 A4：plan 顶上 `语音: [A4, ICEENG]`）。没装包的构建（`ice_build` 等测试关）照样编得过、没有未解析引用：编译器把不存在的事件引用丢掉，工兵只是不出声。A4 编出来报 10 个未解析引用（`4053c714:…`），用 `sagehash` 算过正好是这 10 个事件：事件在拼进去的语音层（`static.12`）里，地图层的链接检查看不到。游戏里能不能找到，还没上测试台验证。接法照原版：`AudioArrayVoice` 的 `AudioEntry` 按 `AudioType` 换；水上那套覆盖（原版是 Land/Water 两个 Multisound）也指向同一组事件，配音线不用出 Multisound；占领、修理是具名条目 `VoiceCaptureBuilding` / `VoiceEngineerRepair`；冻冰墙在技能上写 `NameOfVoiceNameToUseAsInitiateIntendToDoVoice="VoiceIceWall"`，单位加 `NamedEntry Name="VoiceIceWall"`（原版苏联工程师造地堡就是这样接的）。死亡惨叫和医疗帐篷那条仍用原版。

## 下一步

现状（2026-10-30）：A4 的单位外观和全部新单位的名字、技能图标、按钮头像都已合进 main（bb14687），手头没有进行中的活。

0. **上测试台听冰幕工兵**（开关已开，本分支，还没合进 main）：`build.py a4 --check hold --plan` 编出 `CampA4Hold`，后台跑 `listen.record_game` 静音录游戏声音，`bench_start(hold=false)`，工兵在出生点附近（约 570, 2570），选中、右键移动、冻墙各做几次；再把录音和 `RA3-ChineseVoice/work/campaign/zh/ICEENG/CNV_ICEENG_*.wav` 做互相关，能对上就说明播出来了。2026-10-31 凌晨试的时候游戏报 DirectX 建不了设备（屏幕锁了），没听成。听到了就合进 main；没声音就查运行时语音层的事件能不能被地图层的单位引用到（实在不行，把这 10 个事件编进地图层）。
0. 名字和图标的尾巴：2026-10-30 收完了（闸门、雪堆有自己的头像，自由号炮塔有头像，冲撞按钮的原因查清，见上面"名字、技能按钮"一节）。等关卡线定的两件：母机的冲撞要不要拿掉；纸鹤要不要载人。新单位加进来时，在 `look.py` 的 `LOOKS` 加一行、单位函数上加 `@look.named`，图标在 `ability_icons.ICONS` 加一行再 `gen <阵营>`，`tests/test_look.py` 会查漏。
1. 自由号剧情说法，等用户定：提案是"她本来就是灯塔 + 埃菲尔铁骨是超时空天线"（设计规律和说明在 `concept_gpt.py` 的 `libertyisle`）。
2. 自由号可选：玩家自己跃迁时的闪光要给跃迁加约 1 秒准备时间（机制，归关卡线定）；跃迁取消时让充能立刻熄灭，可以把 `carrier.py` 改用 `liberty.discharged`（要关卡线同意）；五个炮塔座骨骼 `TURRET01..05` 还没接线（总控：炮塔仍是跟着飘的无人机）。
3. 时滞炮车可以改进：UV 小块太多、概念图没画展开支腿、履带没有滚动贴图。A3 时停区机关和它是不是一回事，等策划线定。
4. 雪堆还偏光滑，像枕头，可以加脚印、铲痕。
5. Tripo 线 11-17 交的其余模型，等用到的那一关再接（清单、文件路径在共享笔记 `tripo-to-units-1117.md` 和 `docs/units/tripo-plan.md`）：超级要塞海上 `gfsea_v5`、空中 `gfair_v1`，巨石阵 `stonehenge_v1`（地标，走 `kind='prop'`），巨人手臂 `giant_arm_v2` 和刀 `giant_sword_hy1`；另有三台已切好、面板盒已按 `panels` 格式给好的混元重做车（同笔记第 3 节，取代 `falcon_v2`、`burrower_v1`、`shrinkray_v2`）：游隼、钻地车（Hull + Drill）、缩小射线车，照 `chronolag_dep` 加 `kind='split'` 条目即可；钩爪坦克用 `hooktank_hy1`（`hooktank_v2` 从上看像铁锤），已切好 `work/units/hooktank/split/hooktank_hy1_split.glb`（Hull + Turret，转轴 Z 过 (0, 0.12, 0.28)，面板盒同笔记第 3 节），游戏距离下橄榄绿偏浅偏灰，烘焙时往原版苏军橄榄绿拉。阵营色都走 `panels`（按预留面板），盒子先用 `chronolag_dep` 那种探针找（面朝上 + 偏蓝的连片区域的包围盒），再渲一张阵营色涂品红的图核对。

## 流程和工具

| 步骤 | 工具 |
|---|---|
| 原版参考 | `retail_mesh.py`（解码原版网格；读静态资源流和世界编辑器资源流 `WBData.big`，地图道具只在后者）、`retail_texture.py`、`retail_sheet.py`（渲 2×2 四格图到 `work/reference/sheets/`） |
| 概念图 | `concept_gpt.py <单位> [--hero] [--from 图]`：Codex 命令行调 GPT 图像模型，全自动；画风 `STYLE`、版式 `LAYOUT`、单位说明 `BRIEFS` 都在脚本里；大单位先出场景图（`--hero`）定设计，再用 `--from` 照它出四格图 |
| 3D | Tripo 网页（见下）→ `tripo_unit.py <单位>`：车辆分车体、炮塔、炮管；`kind='prop'` 道具（一整块）；`kind='platform'` 大平台（骨骼按基洛夫的名字） |
| 原版拼装、生成 | `ice_kit.py`（冰、雪堆、冰雕上色）、`convoy_kit.py`（货柜）、`liberty_kit.py`（自由号的平台、女神像、陀螺环、充能） |
| 按钮和头像 | `button_icon.py compose button|portrait` 出图 → `ui_kit.py`（写进 `Art/`，新单位在 `ui_kit.UNITS` 加一行，`dress()` 照 `chronolag.dress` 引用） |
| 写 W3X | `to_w3x.py`（车辆，含亮度、冷色、发光参数）、`campaign/w3x.py` 的 `rig_model`、`lathe`、`write_texture` |
| 离线检查 | `check_model.py <w3x> [单位 xml] [--budget N]`（`tests/test_check_model.py` 证明每项都能抓到问题） |
| 风格统一（11-15） | `faction_grade.py`：按阵营把 Tripo 烘焙贴图往原版同阵营车辆靠（亮度按分位数对齐、颜色按亮度段移到原版中位色、保留各自的点缀色；阵营色区提亮到原版亮度——我们的只有原版一半亮，游戏里阵营色发灰看不出）。`to_w3x.convert(..., retail_maps=True, faction='soviet')` 调用；`faction_grade.py check <贴图> <SPM> <阵营>` 查亮度、饱和度、阵营色亮度是否落在原版范围（`tests/test_faction_grade.py`）；`measure` 从 `work/reference` 重算参数表。台上对比：`grade_look.py models` 再 `grade_look.py` 编 `CampGradeLook`（原版锤子、牛蛙、天启和调色前后的磁钩坦克、钻地车一排），图 `work/units/grade/soviet_ingame_1115.png` |
| 看外观 | 测试关 `ice_look.py`（`CampIceLook`）、`convoy_look.py`（`CampConvoyLook`）、`liberty_look.py`（`CampLibLook`：充能再跃迁）、`build.py chronolag --check hit`（`CampLagHit`） |

出图标准（`concept_gpt.py`）：一张方图分四格（正、侧、背三张同比例正交视图 + 一张斜视图），同一次生成，背景 `#D0D0D0`，不要文字；阵营色画成饱和蓝色、只在凸起的顶部装甲上。

## Tripo 怎么用

- 网址是 `studio.tripo3d.com`（`.ai` 是另一个版本）。多视图是上传方式的第二个图标（四格），第三个是"最多 10 张"。
- 内置浏览器没有上传文件的工具，每个单位要请用户：登录 Tripo（这个浏览器面板的登录会保持），把 `v<N>_views/` 的 front、left、right、back 拖进四格（左上前、右上左侧、左下右侧、右下后）。其余步骤 Claude 来做。
- 面板窄时开关在可视区外：先 `resize_window` 到 1280×800。打开"去光处理"。
- 打开"分部件生成"会自动关掉"贴图生成"，生成完再用"贴图生成"补；分部件开关点"生成"后可能被页面复位（自由号那次扣了 30 却没分部件），生成前再看一眼。
- 生成后进"贴图生成"页，参考图会自动带过来（刷新生成页反而会丢）；贴图 20 积分。
- 导出对话框在截图里看不见，用页面脚本读、改文件名、点"导出"；按钮变灰就是在打包，两百万面约一分钟，先落成 `.tmp` 再改名 `.glb`，到 `Downloads`；核对 glTF 头里的长度。模型太大时视口可能加载失败（QUIC 报错），刷新再点一次资产卡片。
- 全自动的办法查过，用户 2026-10-28 定了暂不用，继续走网页：
  - Claude in Chrome 扩展：用户的学校账号没有权限，用不了。
  - Tripo 官方终端 `tripo-cli`（`npm install -g tripo-cli`，`tripo login --region cn` 授权）：支持本地多图出模型和 `mesh segment` 分部件，`tripo mcp` 能当 MCP 跑，已在本机装好登录过。但它走 API 积分，**网页订阅积分不能用**（帮助中心原话"网页端积分不等于 API 积分"），API 账户余额是 0。
  - API 价格（[定价页](https://developers.tripo3d.com/zh/pricing)）：1 积分 = ¥0.07，订阅折下来约 ¥0.0225，贵约 3 倍。四视图出模型 20（带贴图 30），分部件 +20，高清贴图 +10；一个带贴图、分部件的单位约 50 到 60 积分，约 ¥3.5 到 4.2。失败的任务不扣费。
  - 官方 Blender 插件只做单张图出模型，官方 MCP（`tripo-mcp`，alpha）只做文字或单图加 Blender 操作，都不支持四视图和分部件，没用。
  - 内置浏览器没有上传文件的工具，也拦截网页访问 127.0.0.1，本机起服务器喂图走不通；DCC Bridge 只能把模型推进 Blender，帮不了上传。

## 坑

- **游戏美术**：
  - 游戏阳光下白色、浅色会发白一片：原版冰川贴图要压暗偏青（`ice_kit.DARK`），雪也一样（`ice_kit.SNOW_RGB`）；原版地图道具偏黄（女神像的铜绿要每通道压一点红、低高光，`liberty_kit.COPPER`）。
  - 时滞炮车的亮度系数封顶在 1，设的值低于烘焙贴图的中位亮度时只会压暗。
  - 原版碎冰物体是中立方，会染成红色。
  - Blender 预览里的位置、颜色和游戏里有差别，以测试台为准。
  - 几百单位宽的模型，`tripo_unit.renders` 的相机要加大裁剪距离（默认 100 会渲出空图）。
  - 大单位先看在 RTS 镜头里的尺寸和能看见的面：镜头从上往下看，平台底下的东西（自由号原来放在龙骨下的光圈）完全看不见；细于约 1 单位的部件在正常缩放下像头发丝。
  - 程序生成的起伏要用几种不成倍数的波长叠加，波长对齐会一节一节等距鼓起（雪堆第一版像白毛毛虫）。
  - 只在某个模型状态下出现的部件：默认状态写 `<Model Name="" />`；没亮的部件可以用动画平移藏到地图下面。
  - 原版青色超时空粒子都是一次性的，要一直亮的光效就复制一个会循环的粒子再改颜色（`chronolag.dress` 的展开光）。我们的模型没有原版要的骨骼时（比如 `FX_Laser`），粒子会冒在模型原点。
- **XML**：`FXListBehavior` 不能变空（编译器报内容不完整），要换特效而不是删掉。
- **脚本、能力**：
  - 脚本设模型状态用 `UNIT_SET_MODELCONDITION_GENERIC(单位, 状态, 秒数)`，秒数 0 表示一直保持，用 `UNIT_CLEAR_MODELCONDITION` 清掉。
  - 能力的 `ActiveModelCondition` 在没有准备时间的能力上看不到（自由号跃迁试过）。
- **测试台**：
  - 场景别放在 `west field` 西边（x < −100 是浅水，工兵会骑水上摩托过去），也别压着别的单位摆。
  - 暂停状态下 `bench_look` 可能拍到菜单，先 `bench_wait 0.5`。
  - 拍近景（2026-11-06 演示截图摸出来的）：MCP 没有缩放。要用 `bench_start(hold=false)`，再给游戏窗口发 `WM_MOUSEWHEEL`，写法照 `run_bench.ps1` 的 `Wheel`，正数是拉近，约 20 格到底；拉到底单位约 120 像素宽。拉近后 `bench_click` 的地图坐标会点偏，要改用 `world=false` 的屏幕坐标。截图从存档帧裁 16:9、Lanczos 放大，避开四角的界面。旧单位的 mod 要从 `experimental/archive/campaign` 临时复制回 `experimental/campaign` 才编得过（相对路径），编完删掉；游隼特写用 `CNV_CLOSEUP=1 make_campnew25.py`。
  - 暂停模式（`hold=true`）下脚本计时器和带时长的模型状态照样按真实时间走，两次调用之间的空档也会算进去。要按秒对时间的效果，用 `bench_start(hold=false)` 连续跑，或者只用一次 `bench_watch`。
  - 脚本化检查（`build.py --check`、`bench_client`）默认 8 倍速（ADR 0007）；用脚本化检查看动画、特效时设 `RA3_BENCH_SPEED=1`。手动驾驶（`bench_start`）仍是 1 倍。
  - `cnv_check` 用的是主仓库的代码。要测本分支的改动，先在本工作目录跑 `build.py <名> --check <项> --plan`（编译并装进 Mods），再 `cnv_check(build=false)`；主仓库还没有这个检查时，手动 `bench_start` + `bench_watch(lines=n)` + `bench_counters`，再用本分支的 `build.py <名> --check <项> --no-build --judge "<计数文本>"` 判定。
- **环境**：
  - 查游戏进程用 PowerShell `Get-Process | ? ProcessName -match ra3`（Git Bash 的 tasklist 会漏）。上测试台前单独查一次，再看 `python -I ra3voice/reslock.py status`（在主仓库目录跑）；测试台有两个位置，另一个被占时可以用空的那个。
  - worktree 里找配音仓库靠 `.claude\worktrees\RA3-ChineseVoice`（指向 `Documents\RA3Modding\RA3-ChineseVoice` 的目录链接，2026-10-31 建；没有它 A4 的测试 34 个报 FileNotFoundError）。
  - worktree 里构建要设 `CNV_SDK=C:\Users\63097\Documents\RA3Modding\sdk\RA3ModSDK3`；本分支的 `work` 是指向主仓库 `work/` 的目录链接。跑命令别 `cd` 出工作目录，用绝对路径或子 shell。
  - 编译器报错的详细信息在 `SDK/_build_<mod>Map.log`，"找不到原版美术文件"那几行是正常的。
- **原版网格**：坐标是相对骨骼的，要按网格自带的骨骼编号对照表套骨架（`retail_mesh.py` 开头）；地图道具没有骨骼编号，整块在模型空间。编译后的 UV 是 V 朝下，写进我们的 W3X 要 `1 - v`。
