# DesktopPet 按动作分类人工审核目录

本目录由 `export_review_folders.py` 按运行版 `actions.xml` 和运行帧生成。每个动作独占一个文件夹。帧名前缀是该帧在动作配置中首次出现的位次。完整帧序保留重复项。

按文件名中的 `shimeN` 找到 `sprites/<动作>/` 对应原图，再运行 `postprocess.py → make_props.py → fill_frames.py → export_review_folders.py` 更新审核图。

| 审核文件夹 | 配置动作 | 完整帧序 |
|---|---|---|
| [站立/](站立/) | `Stand` | shime1 |
| [走路/](走路/) | `Walk` | shime38 → shime39 → shime40 → shime41 |
| [冲刺/](冲刺/) | `Dash` | shime38 → shime39 → shime40 → shime41 |
| [端坐/](端坐/) | `Sit` | shime11 |
| [端坐仰头/](端坐仰头/) | `SitAndLookUp` | shime26 |
| [端坐看鼠标/](端坐看鼠标/) | `SitAndLookAtMouse` | shime26 → shime11 |
| [端坐转头/](端坐转头/) | `SitAndSpinHeadAction` | shime11 → shime88 → shime15 → shime90 → shime91 → shime26 → shime91 → shime90 → shime15 → shime88 → shime11 |
| [舔毛/](舔毛/) | `LickFurAnim` | shime48 → shime85 → shime30 → shime86 → shime30 → shime85 |
| [趴卧/](趴卧/) | `Sprawl` | shime21 |
| [爬行/](爬行/) | `Creep` | shime20 → shime109 → shime53 → shime56 → shime110 → shime57 |
| [抓墙/](抓墙/) | `GrabWall` | shime13 |
| [坠落/](坠落/) | `Falling` | shime64 → shime99 → shime65 → shime66 → shime98 |
| [落地回弹/](落地回弹/) | `Bouncing` | shime18 → shime19 → shime69 → shime1 |
| [坐下/](坐下/) | `SitDownAnim` | shime1 → shime102 → shime70 → shime103 → shime11 |
| [坐姿起身/](坐姿起身/) | `StandUpAnim` | shime11 → shime104 → shime71 → shime1 |
| [趴下/](趴下/) | `LieDownAnim` | shime11 → shime96 → shime106 → shime21 |
| [趴姿起身/](趴姿起身/) | `RiseFromLie` | shime21 → shime73 → shime107 → shime108 → shime1 |
| [绊倒/](绊倒/) | `Tripping` | shime19 → shime18 → shime20 → shime20 → shime19 |
| [被拎/](被拎/) | `Pinched` | shime5 → shime5 → shime5 → shime5 → shime5 → shime5 → shime5 |
| [挣扎/](挣扎/) | `Resisting` | shime77 → shime5 → shime95 → shime78 → shime79 → shime78 → shime6 → shime8 → shime6 → shime5 → shime7 → shime9 → shime7 → shime5 → shime95 → shime78 → shime79 → shime78 → shime6 → shime5 → shime5 → shime6 → shime5 → shime6 → shime7 → shime5 → shime6 → shime8 → shime6 → shime5 → shime6 → shime5 → shime6 → shime5 → shime6 → shime5 → shime6 |
| [睡觉/](睡觉/) | `SleepZzz` | shime43 → shime44 → shime80 → shime81 → shime82 → shime83 |
| [举牌/](举牌/) | `ShowSign` | shime45 |
| [合成原料/](合成原料/) | 睡觉合成底图 | shime47 |
