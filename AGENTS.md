# DesktopPet 项目规范(AI 必读)

**开发者:Lc-echo**

像素桌宠(角色 DesktopPet,苏格兰折耳猫形象)项目,双轨并行:
- **图包交付轨**(本文件主体):豆包生图 → 像素后处理 → 桌宠运行器运行(actions.xml 实际引用 66 帧,
  帧包 66 帧全部在用、无备用帧;2026-11-16 去跳跃 57→54,2026-11-17 补帧回 66);
- **自研运行器轨**:`pet/` 包(PyQt6,M3 特性轨,规范与铁律见 `交接卡-自研桌宠.md`,
  改 pet/ 后 `tests/run_all.py` 必须 27/27 全绿)。
**项目是 git 仓库**(`origin` = https://github.com/Lc-echo/DesktopPet,分支 `main`,
当前基线 `d103cc5`),但**只有一部分物料入仓**:原图、便携 JDK、备份目录都不在仓库里,
"改坏能不能回退"取决于改的是不是入仓文件,详见 §8「版本控制与仓库边界」。
（2026-11-14 品牌清洗轮:角色内部名与软件名统一为 DesktopPet,原内部名 foldcat 已全部改名;
引擎作者个人文件与历史备份已删除,项目对外干净交付,详见 progress.md 当轮记录。）

## 0. 每次改代码/改图/改配置之前

1. 读 `.workbuddy/memory/` 最新两天的记忆文档(全部根因分析与踩坑记录,
   当前为 2026-11-15.md 与 2026-11-16.md)和本文件。
2. 改任何文件前先备份:`cp 文件 文件.backup_<说明>_<日期>`(项目既有惯例,
   如 `actions.xml.backup3_20261113`)。脚本重构成效的验证方式见 §5。
3. 引擎行为拿不准时,**读引擎源码/实测**,不要猜。运行器内核为第三方开源桌宠引擎
   改名+本地补丁而成(来源声明见 README.md,许可见 `tools/runner/LICENSE.txt`),
   与本地 `tools/runner/DesktopPet.jar` 一致;补丁源码留档 `tools/runner/patched_src/`。

## 1. 数据流与真源(读写路径,别搞反方向)

```
sprites/<动作分类>/*.png(豆包原图 60 张,按动作分 10 个子目录;**不入仓**)
   └─ postprocess.py → output/*.png(67 张:66 个在用帧 + 1 张合成原料 shime47,去底/统一缩放/锁 16 色板)
   └─ make_props.py  → output/shime43~45,80~83.png(7 张程序合成道具帧:6 相位睡觉 Zzz、举牌)
        └─ fill_frames.py → img/DesktopPet/shimeN.png(66 帧,编号不连续 + 拼图)
             └─ 自动部署 → tools/runner/img/DesktopPet/(运行目录)
                             + 校验根 conf/ 镜像 + 提醒重启 javaw
             └─ export_review_folders.py → review_actions/(按动作分目录+拼图+GIF,仅供人工审核)
```

| 路径 | 角色 | 规则 |
|---|---|---|
| `tools/runner/` | 运行器(**唯一真源**:conf 在这里改) | 行为配置只改这里 |
| `conf/`(根) | 交付镜像 | **不要直接编辑**;用运行版覆盖,`fill_frames.py` 会自动校验一致性并打印同步命令,详见 `conf/README.md` |
| `img/DesktopPet/` | 角色帧(交付形态,66 帧) | 由 `fill_frames.py` 生成;含 6~9 切绳手术帧(见 §3) |
| `tools/runner/img/DesktopPet/` | 运行帧(66 帧) | 只能由部署写入,不要手改 |
| `review_actions/` | 按动作分类审核视图 | 由 `export_review_folders.py` 从运行版 `actions.xml`+运行帧生成,仅供目检 |
| `output/` | 后处理产物(67 张帧 PNG+拼图) | 由 `postprocess.py` 与 `make_props.py` 生成,可确定性复跑 |
| `sprites/` | 原图(60 张,按动作分 10 个子目录) | 只读;**不入仓**(见 §8);新批次放入对应动作子目录(文件名 shimeN 全局唯一,postprocess 递归读取) |
| `*_backup_*`、`*.backup_*` | 历史备份 | 只读,不要清理/重命名(2026-11-14、2026-11-15 用户两次拍板删除旧备份;此规则适用于之后新积累的备份) |

## 2. 脚本职责(改脚本前先看这里的边界)

| 脚本 | 职责 | 不要做的事 |
|---|---|---|
| `postprocess.py` | sprites→output:去白底、halo 收边、**统一缩放比**(以 shime1 站立高度为基准)、V_GAP 垂直对齐、全组统一 k-means 16 色板;`FRAME_SCALE` 仅对体型离群的新帧乘校正系数拉回基准高度带 | 别改回"每帧独立缩放/独立色板";别动已核定的 `V_GAP`;`FRAME_SCALE` 系数须按实测目标/当前高度填,别滥用 |
| `make_props.py` | 程序合成道具帧:shime43/44/80~83(趴+Zzz 6 相位)、shime45(端坐+木牌,`--sign-text` 定制文案=加价项);确定性、猫像素零改动、Zzz 只用猫板色、牌子用 4 个独立道具色 | 别把牌子道具色混进 postprocess 的 k-means 池;别覆盖猫像素 |
| `fill_frames.py` | output→img/DesktopPet 66 帧(**切绳帧默认保留**,见 §3)、拼图、**自动部署+逐文件 md5 校验**、conf 镜像校验 | 别绕过它手拷帧(02:25 事故根源) |
| `export_review_folders.py` | 读取 `tools/runner/conf/actions.xml` 将 `tools/runner/img/DesktopPet/` 按动作分类导出到 `review_actions/`(附 `_拼图预览.png` 与 `_动图预览.gif`) | 别直接修改 `review_actions/` 里的图片副本 |
| `sheet.py` | 共享棋盘拼图模块,多脚本共用 | 拼图参数改动会使旧拼图不可比 |
| `tools/watch_climb.py` | 边缘/爬墙验证(DPI aware 窗口轮询) | |
| `tools/verify_features.py` | 行为验证:轮询 javaw 窗口+截图+静止段归并 | tasklist 输出是 GBK,别用 text=True |
| `start_DesktopPet.bat` | 双击启动(内部调 `tools\runner\DesktopPet.exe`,运行期用仓库自带的 `tools\runner\runtime`) | GBK+CRLF 编码(见 2026-11-12 23:40) |

新帧并入流程 = 原图放 `sprites/<动作分类>/` → 跑 `postprocess.py` → 更新 `make_props.py`(若受色板漂移影响)/`fill_frames.py`
的 `KEPT_FRAMES`(及 `PROPS_FRAMES`/`SURGERY_PRESERVE`)→ 跑 `fill_frames.py` → 跑 `export_review_folders.py` → 重启。

## 3. 高危区:手术帧与重跑

- `img/DesktopPet/shime6~9`(被拎帧)于 2026-11-14 切除原图误画的
  **头顶吊绳**(用户说的"提起来抠图不干净"真凶,非抠图算法问题)。
  切绳改动只存在于 img/DesktopPet(及部署到运行目录),`output/` 里是带绳原图。
  (旧的 shime2/3 手工手术帧已于 2026-11-15 随未引用帧一并删除。)
- **fill_frames.py 已内置切绳帧保留模式**(`SURGERY_PRESERVE={6,7,8,9}`,2026-11-15 收缩):
  重跑默认保留 img 现存切绳帧不覆盖;只有 `--refresh-surgery` 才从 output/ 带绳版刷新,
  刷新后**必须**重新切绳。
- 切绳属"删"不是"改形",已脚本化:行宽 ≤8 判绳、遇猫身即停;shime5 的疑似绳
  实为头顶轮廓,勿切。(旧 shime2/3 的手工改形脚本化曾评估暂缓——像素 diff 反推
  边界有歧义,差几个像素就会悄悄改猫;这两帧已删,不再适用。)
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
- 色板每次全量重算 → 新帧并入或帧集合变化会让全组颜色轻微漂移,属设计行为,勿"修复"。
  注意:保留模式下 6~9 切绳帧不随全组重算漂移,色差属已知例外。

## 4. 图与 conf 的耦合(单改一边必出事)

- `postprocess.py` 的 `V_GAP` 与 `tools/runner/conf/actions.xml` 的
  左右边界抓墙(`GrabWall`,锚点 `36,128`)**几何绑定**。改其一必复核另一个。
- **2026-11-15 行为口径**:已移除自主爬墙与爬天花板行为,仅保留被扔/坠落到屏幕左右边缘时触发 `GrabWall` 停驻后经 `FallFromWall` 自行跳回地面;同时允许猫在**任务栏上方**(`workArea.bottom`)与**任务栏内部**(`screen.bottom`)双层落地与行走。
- **窗口 y<0 时整窗不渲染**(引擎缺陷):任何边界动作必须保证窗口 top≥0。
- 改动作序列里的帧号**禁止整块字符串替换**(1→2 会把 `1,2,1,3` 变成
  `2,2,2,3`),要按 Pose 位置逐一替换。
- 改 conf 后同步根镜像:`cp tools/runner/conf/{actions,behaviors}.xml conf/`
  (或等 `fill_frames.py` 的警告里给出的命令)。

## 5. 重构与验证规范

- `postprocess.py` 是确定性的(SEED=0、kmeans 定长迭代、PNG 编码稳定):
  **纯重构的验收标准 = 重跑前后 output/ 全部文件 md5 逐字节一致**(含核心帧 + 拼图)。
- `fill_frames.py` **不许在真实 img/DesktopPet 上试跑**。测试方法:临时目录里
  `import fill_frames as ff`,覆盖 `ff.CHAR_DIR / ff.RUNNER_IMG_DIR / ff.SHEET_PATH`,
  并**预置现网 66 帧**(模拟真实重跑,切绳帧保留分支只在目标帧已存在时触发)后再调
  `ff.main()`,预期非道具帧与现网一致、道具帧切换正确、shime6~9 切绳帧不变。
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

## 6. 帧号速查(当前在用 66 帧,角色朝左,引擎自动镜像向右;编号不连续)

> Walk/Dash 用分组序 `38→39→40→41→60→61→62→63`(交错穿插两套四拍会让腿横跳);
> 坐姿逃逸走路走 StandUpAndWalkAlongFloor(先站起再走)。

> ⚠ **本表为历史全量含义参考**：表中标注"未引用/备用/占位/IE 彩蛋/退出引用"的帧
> （2/3/10/12/14/16/17/23~25/27~29/31~37/42/46/49~52/54/55/58/59/74~76/84/87/89/92~94/97 等）
> 已于 2026-11-15 物理删除；22/67/68（跳跃帧）于 2026-11-16 随跳跃功能删除。
> 2026-11-17 丝滑补帧存入 96/98~111（坐趴/坠地/潜行等新相位），现已**全部在用**，帧包 66 帧。
> 当前实际存在的帧以 `fill_frames.py` 的 `KEPT_FRAMES`（66 帧）为准。
> 下表保留是为了说明各编号原本的内容含义。

| 帧 | 内容 | 帧 | 内容 |
|---|---|---|---|
| 1 | 站立(尺度基准) | 18/19 | 落地压扁/回弹 |
| 2/3 | 旧走路两相(手术帧保留,未引用) | 20/21 | 潜行/趴 |
| 4 | 坠落 | 22 | 跳跃(2026-11-16 已删) |
| 5/6 | 被拎 | 23~25 | 原倒挂(顶部对齐,未引用) |
| 7~10 | 被拎摆动(10 本轮退出引用) | 15~17、26~29 | 坐姿/站立转头(27/29 退出引用;15 复用为转头 30° 槽位) |
| 11 | 端坐 | 30 | 舔毛 |
| 12~14 | 扒墙(13 用于左右边界 GrabWall,锚点 36,128) | 31~33 | 原晃腿帧(功能已删,备用未引用) |
| 34~37 | 老 IE 彩蛋(2026-11-16 随 IE 系统删除) | 38~41 | 走路前四拍(2026-11-15 整套重画,入 Walk/Dash) |
| 42 | 占位(复用 1) | 47 | 闭眼趴睡底图(合成原料) |
| 43/44/80~83 | 睡觉 Zzz 6 相位循环(make_props 合成) | 45、46 | 45=举牌(make_props 合成,文案可定制)、46=占位(复用 1) |
| 48~52 | 舔毛组(48 入 LickFurAnim,49~52 备用) | 53/54 | 爬行迈步相(53 入 Creep,54 备用) |
| 55 | 爬墙收腿(未引用) | 56/57 | 爬行落地承重/蹬地推进(入 Creep) |
| 58/59 | 爬墙上伸/上提(未引用) | 60~63 | 走路后四拍(与 38~41 组成八拍,同套重画) |
| 64~66 | 坠落多相(初坠/加速/收腿,gap16) | 67/68 | 起跳蹬地/腾空最高点(2026-11-16 已删) |
| 69 | 落地回弹直立过渡 | 70~73 | 坐下/站起/趴下/趴起过渡相 |
| 74~76 | 爬行收腹/爬墙放爪/上墙起身(备用未引用) | 77~79 | 被拎绷直/前爪扒抓/后腿蹬踢(入 Resisting) |
| 84 | 原晃腿高抬爪(功能已删,备用未引用) | 85/86 | 舔毛高低微摆(入 LickFurAnim) |
| 87 | 爬墙右爪下拉过渡(未引用) | 88/90/91 | 坐姿转头 15/45/60°(入 SitAndSpinHeadAction,锚点 64,128);89 零引用 legacy |
| 92~94 | 被拎钟摆左摆/右摆/大右摆(入 Pinched;93 锚点 63,137) | 95 | 悬垂→蜷身挣扎过渡(入 Resisting);完整分类视图见 `review_actions/README.md` |
| 96 | 坐趴半蹲过渡(入 LieDownAnim,V_GAP0) | 97 | 被拎大左摆(入 Pinched 最左档,与 94 对称,V_GAP4) |
| 98 | 长坠半展缓冲(入 Falling 末尾,V_GAP16) | | |

## 7. 文档索引

- `README.md` — 项目门面(开发者 Lc-echo、快速开始、引擎来源声明)
- `.workbuddy/memory/2026-11-13.md` — **最重要**:早期根因分析、修复记录、踩坑
- `.workbuddy/memory/2026-11-14.md` — 功能包(睡觉/舔毛/举牌/追鼠标)、手术帧保留模式、代码质量优化轮
- `.workbuddy/memory/2026-11-15.md` — 74~87 补帧、审核分目录解耦、去爬墙留抓边、拖动边界钳位、拎起静态化、去跑步、图片治理(分目录+删帧收缩到 57)
- `.workbuddy/memory/2026-11-16.md` — 删除跳跃功能与整套 IE 窗口彩蛋(JumpAround/Jumping、IE 行为动作、22/67/68 三帧,57→54)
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
- `引擎行为诊断.md` — 引擎(第三方 Java 轨)行为排查结论:转向链路、Move/Pose 取反、探地、任务栏分层落地,
  代码层事实带反编译/实测依据(不入 §6 帧表,讲的是引擎而不是素材)
- 绿色包验证报告与清理记录 — **不在仓库内**,在同级目录 `Desktop\DesktopPet_交付包\`
  (`验证报告-绿色包可分发-20261117.md`、`清理记录-删除冗余文件-20261117.md`)

## 8. 版本控制与仓库边界(2026-11-17 起)

- 远程:`https://github.com/Lc-echo/DesktopPet`(origin),主分支 `main`。
  **提交策略(用户 2026-11-17 明确要求)**:没有明确要求时,**一律提交到分支**,不要直接提交或推送 `main`;
  只有用户明说"提交到 main"才允许进主分支。提交后把分支名和提交号报给用户,由用户决定合并。
- **入仓**(clone 下来就能跑):`postprocess.py` / `make_props.py` / `fill_frames.py` / `export_review_folders.py` / `sheet.py`,
  `tools/`(除 `jdk25/` 的全部:脚本、`runner` 运行器与 jar、`patched_src/*.java`、`runner/conf`、`runner/img`、
  **`runner/runtime`(jlink 运行期 ~48MB,`app/DesktopPet.cfg` 的 `app.runtime` 指向它)**),
  `conf/` 根镜像、`img/DesktopPet/`(66 帧)、`output/`(67 帧 + 拼图)、`review_actions/`,以及文档。
- **不入仓**(`.gitignore` 已覆盖,只在本机;删了/换机就没了):
  `tools/jdk25/`(便携 JDK ~290MB,**只用于开发与重新打包**:jlink 裁 runtime、jpackage 出 exe;跑桌宠本身不需要它)、
  `sprites/`(豆包原图 60 张 ~68MB)、`动物素材图片/`、
  `backup_*/` 与 `*.backup*`(备份惯例产物)、
  `.workbuddy/` `.agents/` `.claude/` `.codebuddy/` `.zcode/`(AI 客户端目录与记忆文档)、
  运行日志与 `*.log.lck`、`patched_src/*.class`、`output/_check*/`(行为验证截图)、`img/DesktopPet_sheet*.png`(拼图预览)。
- **克隆后的能力边界(重要)**:
  - 能跑:双击 `start_DesktopPet.bat` 即可启动桌宠(自带 runtime,无需装 Java);改代码/改 conf/跑 `fill_frames.py`
    `export_review_folders.py`、跑 `python -m pet.main` 都没问题。
  - 不能:① `postprocess.py` 重跑(缺 `sprites/` 原图);② 重新打包(`build_package.ps1` 依赖 `tools/jdk25/` 的 jlink/jpackage)。
    要完整重建得自备原图与 JDK 25,clone 后从作者本机拷这两份。
- 仓库能回退的只有**入仓文件**;`sprites/`、`jdk25/`、备份目录不在版本管理里,
  §0 的"改前先备份"规则对它们仍然有效。提交前一律 `git status` 自查,别把备份/日志/截图提交上去。
