# DesktopPet · 像素桌宠

**开发者：Lc-echo**

一只 living 在桌面上的像素猫：会走路、舔毛、睡觉打呼噜（Zzz）、举牌、追鼠标、被扔到屏幕左右边缘抓壁再跳下，以及在任务栏上方和任务栏内部自由活动。

## 快速开始

| 轨道 | 启动方式 | 说明 |
|---|---|---|
| 图包轨（推荐） | 双击桌面 **DesktopPet** 快捷方式（或 `start_DesktopPet.bat`） | 便携版，无需安装 Java：克隆后即可直接运行（`tools/runner/runtime` 为仓库自带的 jlink 运行期）；已配像素猫窗图标 |
| 自研运行器轨 | `python -m pet.main` | PyQt6 实现，回归测试 `python tests/run_all.py`（27 项） |

退出/暂停：右键点击猫身菜单（无托盘图标设计）。

## 目录结构

```
sprites/            源图（只读，当前 74 张）
output/             后处理与合成中间产物（postprocess.py / make_props.py 生成）
img/DesktopPet/     87 帧角色包（fill_frames.py 合成，含手工手术帧；当前 conf 引用 57 帧）
review_actions/     按动作分类的人工审核目录（export_review_folders.py 生成，含拼图与动图预览）
conf/               行为配置交付镜像（真源在 tools/runner/conf/）
tools/runner/       运行器（DesktopPet.jar + DesktopPet.ico 图标 + 便携 JDK25）
pet/                自研桌宠运行器（PyQt6，托盘用 pet/icon.png）
tests/              27 项回归测试
```

## 引擎来源与许可

运行器基于开源引擎 **Shimeji-ee**（Group Finity / 社区分支，zlib 许可），
本仓库对其做了本地补丁（托盘图标隐藏、窗口置顶、拖拽全屏边界钳位、任务栏上方/内部双层落地支持），
补丁源码存档于 `tools/runner/patched_src/`。引擎许可证全文见
`tools/runner/LICENSE.txt`，来源声明依许可要求保留。

## 开发规范

AI/开发者请先读 [AGENTS.md](./AGENTS.md)（数据流真源、手术帧铁律、验证规范）。
