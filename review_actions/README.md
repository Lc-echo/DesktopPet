# DesktopPet 按动作分类人工审核目录

本目录由 `export_review_folders.py` 从 `tools/runner/conf/actions.xml` + `tools/runner/img/DesktopPet/` 自动生成，仅供按动作分组审核。

> ⚠ **修改源提示**：审核发现问题后，请改原图真源 `sprites/shimeN.png`（再跑 `postprocess.py → make_props.py → fill_frames.py → export_review_folders.py`），不要直接改本目录里的副本。

| 审核文件夹 | 包含动作 | 帧序列 |
|---|---|---|
| `01_站立_Stand/` | Stand(1拍) | shime1.png |
| `02_走路与冲刺_Walk_Dash/` | Walk(8拍), Dash(8拍) | shime60.png, shime61.png, shime62.png, shime63.png, shime38.png, shime39.png, shime40.png, shime41.png |
| `03_爬行_Creep/` | Creep(4拍) | shime20.png, shime53.png, shime56.png, shime57.png |
| `04_跳跃坠落落地_Jump_Fall_Bounce/` | Jumping(3拍), Falling(4拍), Bouncing(4拍), Tripping(5拍) | shime67.png, shime22.png, shime68.png, shime64.png, shime4.png, shime65.png, shime66.png, shime18.png, shime19.png, shime69.png, shime1.png, shime20.png |
| `05_坐姿与转头晃腿_Sit_Spin_Dangle/` | Sit(1拍), SitAndLookUp(1拍), SitAndLookAtMouse(2拍), SitAndSpinHeadAction(11拍), SitWithLegsUp(1拍), SitWithLegsDown(1拍), SitAndDangleLegs(6拍), SitDownAnim(3拍), StandUpAnim(3拍) | shime11.png, shime26.png, shime88.png, shime15.png, shime90.png, shime91.png, shime31.png, shime33.png, shime84.png, shime1.png, shime70.png, shime71.png |
| `06_趴卧与起身_Sprawl_Lie/` | Sprawl(1拍), LieDownAnim(3拍), RiseFromLie(3拍) | shime21.png, shime11.png, shime72.png, shime73.png, shime1.png |
| `07_睡觉Zzz_Sleep/` | SleepZzz(6拍) | shime43.png, shime44.png, shime80.png, shime81.png, shime82.png, shime83.png |
| `08_舔毛_LickFur/` | LickFurAnim(6拍) | shime48.png, shime85.png, shime30.png, shime86.png |
| `09_举牌互动_PresentSign/` | ShowSign(1拍) | shime45.png |
| `10_被拎起与挣扎_Pinched_Resisting/` | Pinched(7拍), Resisting(37拍) | shime9.png, shime7.png, shime92.png, shime5.png, shime93.png, shime8.png, shime94.png, shime77.png, shime95.png, shime78.png, shime79.png, shime6.png |
| `11_左右边界抓墙_GrabWall/` | GrabWall(1拍) | shime13.png |
| `99_未引用或备用帧_Unused/` | 未被 actions.xml 引用 (34 张) | shime2.png, shime3.png, shime10.png, shime12.png, shime14.png, shime16.png, shime17.png, shime23.png, shime24.png, shime25.png, shime27.png, shime28.png, shime29.png, shime32.png, shime34.png, shime35.png, shime36.png, shime37.png, shime42.png, shime46.png, shime47.png, shime49.png, shime50.png, shime51.png, shime52.png, shime54.png, shime55.png, shime58.png, shime59.png, shime74.png, shime75.png, shime76.png, shime87.png, shime89.png |
