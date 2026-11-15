# DesktopPet 项目规范(AI 必读)

**开发者:Lc-echo**

像素桌宠(角色 DesktopPet,苏格兰折耳猫形象)项目,双轨并行:
- **图包交付轨**(本文件主体):豆包生图 → 像素后处理 → 桌宠运行器运行(95 帧图包交付,当前 conf 引用 61 帧);
- **自研运行器轨**:`pet/` 包(PyQt6,M3 特性轨,规范与铁律见 `交接卡-自研桌宠.md`,
  改 pet/ 后 `tests/run_all.py` 必须 27/27 全绿)。
**本项目不是 git 仓库**——改坏没有版本回退,一切防呆靠下面的规则。
（2026-11-14 品牌清洗轮:角色内部名与软件名统一为 DesktopPet,原内部名 foldcat 已全部改名;
引擎作者个人文件与历史备份已删除,项目对外干净交付,详见 progress.md 当轮记录。）

## 0. 每次改代码/改图/改配置之前

1. 读 `.workbuddy/memory/` 最新两天的记忆文档(全部根因分析与踩坑记录,
   当前为 2026-11-14.md 与 2026-11-15.md)和本文件。
2. 改任何文件前先备份:`cp 文件 文件.backup_<说明>_<日期>`(项目既有惯例,
   如 `actions.xml.backup3_20261113`)。脚本重构成效的验证方式见 §5。
3. 引擎行为拿不准时,**读引擎源码/实测**,不要猜。运行器内核为第三方开源桌宠引擎
   改名+本地补丁而成(来源声明见 README.md,许可见 `tools/runner/LICENSE.txt`),
   与本地 `tools/runner/DesktopPet.jar` 一致;补丁源码留档 `tools/runner/patched_src/`。

## 1. 数据流与真源(读写路径,别搞反方向)

```
sprites/*.png(豆包原图,74 张只进不出)
   └─ postprocess.py → output/*.png(74 核心/原料帧,去底/统一缩放/锁 16 色板)
   └─ make_props.py  → output/shime43~45,80~83.png(7 张程序合成道具帧:6 相位睡觉 Zzz、举牌)
        └─ fill_frames.py → img/DesktopPet/shime1~95.png(合成 95 帧 + 拼图)
             └─ 自动部署 → tools/runner/img/DesktopPet/(运行目录)
                             + 校验根 conf/ 镜像 + 提醒重启 javaw
             └─ export_review_folders.py → review_actions/(按动作分目录+拼图+GIF,仅供人工审核)
```

| 路径 | 角色 | 规则 |
|---|---|---|
| `tools/runner/` | 运行器(**唯一真源**:conf 在这里改) | 行为配置只改这里 |
| `conf/`(根) | 交付镜像 | **不要直接编辑**;用运行版覆盖,`fill_frames.py` 会自动校验一致性并打印同步命令,详见 `conf/README.md` |
| `img/DesktopPet/` | 角色帧(交付形态,95 帧) | 由 `fill_frames.py` 生成;含手工手术帧(见 §3) |
| `tools/runner/img/DesktopPet/` | 运行帧(95 帧) | 只能由部署写入,不要手改 |
| `review_actions/` | 按动作分类审核视图 | 由 `export_review_folders.py` 从运行版 `actions.xml`+运行帧生成,仅供目检 |
| `output/` | 后处理产物(81 张 PNG+拼图) | 由 `postprocess.py` 与 `make_props.py` 生成,可确定性复跑 |
| `sprites/` | 原图(当前 74 张) | 只读;新批次直接放这里(原 sprites_v2/ 暂存区已于 2026-11-14 删除并统一为直投 sprites/) |
| `*_backup_*`、`*.backup_*` | 历史备份 | 只读,不要清理/重命名(2026-11-14 用户拍板删除过全部旧备份;此规则适用于之后新积累的备份) |

## 2. 脚本职责(改脚本前先看这里的边界)

| 脚本 | 职责 | 不要做的事 |
|---|---|---|
| `postprocess.py` | sprites→output:去白底、halo 收边、**统一缩放比**(以 shime1 站立高度为基准)、V_GAP 垂直对齐、全组统一 k-means 16 色板;`FRAME_SCALE` 仅对体型离群的新帧乘校正系数拉回基准高度带 | 别改回"每帧独立缩放/独立色板";别动已核定的 `V_GAP`;`FRAME_SCALE` 系数须按实测目标/当前高度填,别滥用 |
| `make_props.py` | 程序合成道具帧:shime43/44/80~83(趴+Zzz 6 相位)、shime45(端坐+木牌,`--sign-text` 定制文案=加价项);确定性、猫像素零改动、Zzz 只用猫板色、牌子用 4 个独立道具色 | 别把牌子道具色混进 postprocess 的 k-means 池;别覆盖猫像素 |
| `fill_frames.py` | output→img/DesktopPet 95 帧(**手术帧默认保留**,见 §3)、拼图、**自动部署+逐文件 md5 校验**、conf 镜像校验 | 别绕过它手拷帧(02:25 事故根源) |
| `export_review_folders.py` | 读取 `tools/runner/conf/actions.xml` 将 `tools/runner/img/DesktopPet/` 按动作分类导出到 `review_actions/`(附 `_拼图预览.png` 与 `_动图预览.gif`) | 别直接修改 `review_actions/` 里的图片副本 |
| `sheet.py` | 共享棋盘拼图模块,多脚本共用 | 拼图参数改动会使旧拼图不可比 |
| `tools/watch_climb.py` | 边缘/爬墙验证(DPI aware 窗口轮询) | |
| `tools/verify_features.py` | 行为验证:轮询 javaw 窗口+截图+静止段归并 | tasklist 输出是 GBK,别用 text=True |
| `start_DesktopPet.bat` | 便携 JDK 启动 javaw | GBK+CRLF 编码(见 2026-11-12 23:40) |

新帧并入流程 = 原图放 `sprites/` → 跑 `postprocess.py` → 更新 `make_props.py`(若受色板漂移影响)/`fill_frames.py`
的帧映射(TOTAL_FRAMES/CORE_FRAMES/PROPS_FRAMES/IE_EASTER_EGGS/PLACEHOLDERS)→ 跑 `fill_frames.py` → 跑 `export_review_folders.py` → 重启。

## 3. 高危区:手术帧与重跑

- `img/DesktopPet/shime2.png`、`shime3.png` 上做过**手工像素手术**(后腿抬脚、
  抬头/低头对齐背线);`shime6~10`(被拎帧)于 2026-11-14 切除原图误画的
  **头顶吊绳**(用户说的"提起来抠图不干净"真凶,非抠图算法问题)。
  这些改动只存在于 img/DesktopPet,`output/` 里没有。
- **fill_frames.py 已内置手术帧保留模式**(`SURGERY_PRESERVE={2,3,6~10}`,2026-11-14):
  重跑默认保留 img 现存手术/切绳帧不覆盖;只有 `--refresh-surgery` 才从 output/ 刷新,
  刷新后**必须**按记忆文档 02:25/02:45 节重新手术、重新切绳。
- 手术脚本化已评估、暂缓:像素 diff 反推的矩形边界(头背条 x40-45、填充带)有歧义,
  脚本差几个像素就会悄悄改猫的样子,比保留模式更危险。若未来重新生成 2/3 再议。
  (切绳属"删"不是"改形",已脚本化:行宽 ≤8 判绳、遇猫身即停;shime5 的疑似绳
  实为头顶轮廓,勿切。当时的切绳备份已随 2026-11-14 品牌清洗轮删除。)
- 手术铁律(手工手术时仍适用):平移贴片必须用 **alpha 蒙版粘贴**(只贴 alpha>32
  像素),直接 paste 会把腹部打洞;**向下平移绝不跑 walk-fill**(会把背景带填成毛)。
- **引擎 jar 有补丁**(2026-11-14~11-15,源码在 `tools/runner/patched_src/`;
  补丁打在 `DesktopPet.jar` 内,补丁源码留档可随时重编译):
  ① `TrayMenu` —— `ShowTrayIcon=false` 时**完全不显示托盘图标**(原版会弹可见
  JFrame 后备窗,关掉即退出整个程序);退出/暂停走猫身右键菜单。
  ② `Mascot` —— 构造器加 `setFocusableWindowState(false)` + 每帧 `toFront()`
  (**保持猫窗在 topmost 带内位于任务栏之上**),并新增 `clampDraggedToScreen()` 对拖动施加顶/底全屏边界钳位。
  ③ `Dragged` / `Regist` —— 拖动与挣扎切帧时调用 `getMascot().clampDraggedToScreen()`,防止拖住猫向下扯出屏幕最底沿或触发出屏重刷。
  ④ `MascotEnvironment` —— 修正 `getFloor(boolean ignoreSeparator)`:`Fall.tick()` 的 `-80..0` 探地期间保持 `currentWorkArea`,避免在任务栏内(`workArea.bottom` 与 `screen.bottom` 之间)下落的猫被吸回任务栏上沿。
  **重编译方法**:`javac -encoding UTF-8 -cp "DesktopPet.jar;lib/*" patched_src/<文件>.java` 后用 python zipfile 替换 jar 内对应 `*.class` 条目,改前必须备份 jar。
- 色板每次全量重算 → 新帧并入会让全组颜色轻微漂移,属设计行为,勿"修复"。
  注意:保留模式下 shime2/3 不随全组重算漂移,色差属已知例外。

## 4. 图与 conf 的耦合(单改一边必出事)

- `postprocess.py` 的 `V_GAP` 与 `tools/runner/conf/actions.xml` 的
  左右边界抓墙(`GrabWall`,锚点 `36,128`)/IE 顶边动作**几何绑定**。改其一必复核另一个。
- **2026-11-15 行为口径**:已移除自主爬墙与爬天花板行为,仅保留被扔/坠落到屏幕左右边缘时触发 `GrabWall` 停驻后经 `FallFromWall` 自行跳回地面;同时允许猫在**任务栏上方**(`workArea.bottom`)与**任务栏内部**(`screen.bottom`)双层落地与行走。
- **窗口 y<0 时整窗不渲染**(引擎缺陷):任何边界动作/IE 顶边必须保证窗口 top≥0。
- 改动作序列里的帧号**禁止整块字符串替换**(1→2 会把 `1,2,1,3` 变成
  `2,2,2,3`),要按 Pose 位置逐一替换。
- 改 conf 后同步根镜像:`cp tools/runner/conf/{actions,behaviors}.xml conf/`
  (或等 `fill_frames.py` 的警告里给出的命令)。

## 5. 重构与验证规范

- `postprocess.py` 是确定性的(SEED=0、kmeans 定长迭代、PNG 编码稳定):
  **纯重构的验收标准 = 重跑前后 output/ 全部文件 md5 逐字节一致**(含核心帧 + 拼图)。
- `fill_frames.py` **不许在真实 img/DesktopPet 上试跑**。测试方法:临时目录里
  `import fill_frames as ff`,覆盖 `ff.CHAR_DIR / ff.RUNNER_IMG_DIR / ff.SHEET_PATH`,
  并**预置现网 95 帧**(模拟真实重跑,手术帧保留分支只在目标帧已存在时触发)后再调
  `ff.main()`,预期非道具帧与现网一致、道具帧切换正确、shime2/3/6~10 手术帧不变。
- 行为调频验证法:临时把新行为 Frequency 调到 300~600 → 重启 javaw →
  `python tools/verify_features.py 120 output/_check` 截图目检 → **改回正式频率**
  → 重启。正式频率见 behaviors.xml(现 Sleep 60/LickFur 40/PresentSign 30/ChaseMouse 15/FallFromWall 80)。
- 运行期验证的事实约束:
  - 合成鼠标点击**抓不到猫**(引擎 alpha 命中走 Java 层 contains,Win32 全穿透);
    真实鼠标可拖。自动化拖拽验证走不通。
  - "窗口移动"区分不了走路与拖拽;走路判定 = 光标静止 + 窗口水平移动 + 贴地。
  - 窗口轮询必须 DPI aware(`SetProcessDpiAwareness(2)`,本机逻辑=物理×1.5,
    128 帧窗口 = 192 物理 px)。
  - 截图分层窗口需带 CAPTUREBLT(PIL ImageGrab 默认可捕获;自写 GDI 加 0x40000000)。
- 声称"修好了"之前必须有部署后证据(md5 校验通过 + 运行器里的图是新版 +
  重启 javaw 后实测)。02:25 事故正是"验证"了旧图。

## 6. 帧号速查(95 帧,角色朝左,引擎自动镜像向右;当前 conf 引用 61 帧)

| 帧 | 内容 | 帧 | 内容 |
|---|---|---|---|
| 1 | 站立(尺度基准) | 18/19 | 落地压扁/回弹 |
| 2/3 | 旧走路两相(手术帧保留,未引用) | 20/21 | 潜行/趴 |
| 4 | 坠落 | 22 | 跳跃 |
| 5/6 | 被拎 | 23~25 | 原倒挂(顶部对齐,未引用) |
| 7~10 | 被拎摆动(10 本轮退出引用) | 15~17、26~29 | 坐姿/站立转头(27/29 退出引用;15 复用为转头 30° 槽位) |
| 11 | 端坐 | 30 | 舔毛 |
| 12~14 | 扒墙(13 用于左右边界 GrabWall,锚点 36,128) | 31~33 | 坐姿晃腿 |
| 34~37 | 老 IE 彩蛋(复用 1/2/3/22,未引用) | 38~41 | 四拍真猫步(入 Walk/Dash) |
| 42 | 占位(复用 1) | 47 | 闭眼趴睡底图(合成原料) |
| 43/44/80~83 | 睡觉 Zzz 6 相位循环(make_props 合成) | 45、46 | 45=举牌(make_props 合成,文案可定制)、46=占位(复用 1) |
| 48~52 | 舔毛组(48 入 LickFurAnim,49~52 备用) | 53/54 | 爬行迈步相(53 入 Creep,54 备用) |
| 55 | 爬墙收腿(未引用) | 56/57 | 爬行落地承重/蹬地推进(入 Creep) |
| 58/59 | 爬墙上伸/上提(未引用) | 60~63 | 步态过渡相(与 38~41 组成八拍) |
| 64~66 | 坠落多相(初坠/加速/收腿,gap16) | 67/68 | 起跳蹬地/腾空最高点(gap0/24) |
| 69 | 落地回弹直立过渡 | 70~73 | 坐下/站起/趴下/趴起过渡相 |
| 74~76 | 爬行收腹/爬墙放爪/上墙起身(备用未引用) | 77~79 | 被拎绷直/前爪扒抓/后腿蹬踢(入 Resisting) |
| 84 | 坐姿晃腿高抬爪(入 SitAndDangleLegs) | 85/86 | 舔毛高低微摆(入 LickFurAnim) |
| 87 | 爬墙右爪下拉过渡(未引用) | 88/90/91 | 坐姿转头 15/45/60°(入 SitAndSpinHeadAction,锚点 64,128);89 零引用 legacy |
| 92~94 | 被拎钟摆左摆/右摆/大右摆(入 Pinched) | 95 | 悬垂→蜷身挣扎过渡(入 Resisting);完整分类视图见 `review_actions/README.md` |

## 7. 文档索引

- `README.md` — 项目门面(开发者 Lc-echo、快速开始、引擎来源声明)
- `.workbuddy/memory/2026-11-13.md` — **最重要**:早期根因分析、修复记录、踩坑
- `.workbuddy/memory/2026-11-14.md` — 功能包(睡觉/舔毛/举牌/追鼠标)、手术帧保留模式、代码质量优化轮
- `.workbuddy/memory/2026-11-15.md` — 74~87 补帧、审核分目录解耦、去爬墙留抓边、拖动边界钳位与任务栏双栖适配
- `.workbuddy/memory/MEMORY.md` / `2026-11-12.md` — 长期笔记(双轨状态+环境备忘) / 早期闭环跑通笔记
- `review_actions/README.md` — 按动作分类人工审核目录索引(自动生成)
- `task_plan.md` / `findings.md` / `progress.md` — 跨 Agent 共用工作台账（`planning-with-files`）
- `CLAUDE.md` — Claude Code 入口（通过 `@AGENTS.md` 同步引用本文件）
- ~~`handoff.md` / `交接卡-补帧.md`~~ — 已删除（过期;商业化路线/创意池迁移至 MEMORY.md）
- `交接卡-自研桌宠.md` — **自研运行器轨入口**(pet/ 27 项回归、铁律、R31+ 待办)
- `设计-自研桌宠动作系统v2.md` / `打磨日志50轮.md` — 自研轨总设计与逐轮打磨记录
- `pose_prompts.md` / `补帧提示词.md` / `补帧提示词_第八批_爬行爬墙.md` — 生图提示词(铁律:只换【动作】句)
- `素材需求总清单.md` — **全量图片需求与换猫清单**(46帧状态表/待补帧优先级/pet/轨五批~231张/槽位冲突注记/图标三件套/彩蛋池17帧/换猫checklist)
- `功能动作彩蛋总清单.md` — **功能/动作/彩蛋/卡顿唯一汇总目录**(97动作+60行为全清单、彩蛋已接线5+候选池17、卡顿矩阵与素材需求映射、100 轮审核记录:R1~12综合+R13~58逐帧+R59~73 pet动作+R74~100专题)
- `conf/README.md` — conf 镜像规则与交付注意
