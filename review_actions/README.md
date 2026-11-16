# DesktopPet 按动作分类人工审核目录

本目录由 `export_review_folders.py` 从 `tools/runner/conf/actions.xml` + `tools/runner/img/DesktopPet/` 自动生成，仅供按动作分组审核。

> ⚠ **修改源提示**：审核发现问题后，请改原图真源 `sprites/<动作分类>/shimeN.png`（再跑 `postprocess.py → make_props.py → fill_frames.py → export_review_folders.py`），不要直接改本目录里的副本。

| 审核文件夹 | 包含动作 | 帧序列 |
|---|---|---|
| `01_站立_Stand/` | Stand(1拍) | shime1.png |
| `02_走路与冲刺_Walk_Dash/` | Walk(8拍), Dash(8拍) | shime38.png, shime39.png, shime40.png, shime41.png, shime60.png, shime61.png, shime62.png, shime63.png |
| `03_爬行_Creep/` | Creep(6拍) | shime20.png, shime109.png, shime53.png, shime56.png, shime110.png, shime57.png |
| `04_坠落落地_Fall_Bounce/` | Falling(7拍), Bouncing(5拍), Tripping(5拍) | shime64.png, shime99.png, shime100.png, shime101.png, shime65.png, shime66.png, shime98.png, shime18.png, shime19.png, shime111.png, shime69.png, shime1.png, shime20.png |
| `05_坐姿与转头_Sit_Spin/` | Sit(1拍), SitAndLookUp(1拍), SitAndLookAtMouse(2拍), SitAndSpinHeadAction(11拍), SitDownAnim(5拍), StandUpAnim(5拍) | shime11.png, shime26.png, shime88.png, shime15.png, shime90.png, shime91.png, shime1.png, shime102.png, shime70.png, shime103.png, shime104.png, shime71.png, shime105.png |
| `06_趴卧与起身_Sprawl_Lie/` | Sprawl(1拍), LieDownAnim(5拍), RiseFromLie(5拍) | shime21.png, shime11.png, shime96.png, shime106.png, shime72.png, shime73.png, shime107.png, shime108.png, shime1.png |
| `07_睡觉Zzz_Sleep/` | SleepZzz(6拍) | shime43.png, shime44.png, shime80.png, shime81.png, shime82.png, shime83.png |
| `08_舔毛_LickFur/` | LickFurAnim(6拍) | shime48.png, shime85.png, shime30.png, shime86.png |
| `09_举牌互动_PresentSign/` | ShowSign(1拍) | shime45.png |
| `10_被拎起与挣扎_Pinched_Resisting/` | Pinched(7拍), Resisting(37拍) | shime5.png, shime77.png, shime95.png, shime78.png, shime79.png, shime6.png, shime8.png, shime7.png, shime9.png |
| `11_左右边界抓墙_GrabWall/` | GrabWall(1拍) | shime13.png |
| `99_未引用或备用帧_Unused/` | 未被 actions.xml 引用 (0 张) |  |
