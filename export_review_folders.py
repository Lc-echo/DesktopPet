#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
按动作分文件夹导出人工审核视图（review_actions/）：
  - 以 tools/runner/conf/actions.xml 为唯一真源解析各动作实际引用的帧序；
  - 将 tools/runner/img/DesktopPet/shime*.png 按动作分类复制到 review_actions/<动作目录>/；
  - 为每个多帧动作自动生成 3 倍缩放棋盘底对比拼图（_拼图预览.png）与 1:1 实速动图（_动图预览.gif）；
  - 未被 actions.xml 引用的旧帧/占位帧单独归入 99_未引用或备用帧_Unused/。

说明：底层管线与双端运行器（DesktopPet.jar / pet/assets.py）仍要求扁平 shime1~87.png，
本脚本在不破坏任何现有接口的前提下，把人工审核视图按动作完全解耦。
"""
import os
import shutil
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.abspath(__file__))
ACTIONS_XML = os.path.join(BASE, "tools", "runner", "conf", "actions.xml")
RUNNER_IMG_DIR = os.path.join(BASE, "tools", "runner", "img", "DesktopPet")
REVIEW_DIR = os.path.join(BASE, "review_actions")
NS = {"m": "http://www.group-finity.com/Mascot"}

# 动作名 → 人工审核子文件夹
CATEGORIES = [
    ("01_站立_Stand", ["Stand"]),
    ("02_走路与冲刺_Walk_Dash", ["Walk", "Dash"]),
    ("03_爬行_Creep", ["Creep"]),
    ("04_跳跃坠落落地_Jump_Fall_Bounce", ["Jumping", "Falling", "Bouncing", "Tripping"]),
    ("05_坐姿与转头晃腿_Sit_Spin_Dangle", [
        "Sit", "SitAndLookUp", "SitAndLookAtMouse", "SitAndSpinHeadAction",
        "SitWithLegsUp", "SitWithLegsDown", "SitAndDangleLegs", "SitDownAnim", "StandUpAnim",
    ]),
    ("06_趴卧与起身_Sprawl_Lie", ["Sprawl", "LieDownAnim", "RiseFromLie"]),
    ("07_睡觉Zzz_Sleep", ["SleepZzz"]),
    ("08_舔毛_LickFur", ["LickFurAnim"]),
    ("09_举牌互动_PresentSign", ["ShowSign"]),
    ("10_被拎起与挣扎_Pinched_Resisting", ["Pinched", "Resisting"]),
    ("11_左右边界抓墙_GrabWall", ["GrabWall"]),
]


def parse_actions():
    tree = ET.parse(ACTIONS_XML)
    root = tree.getroot()
    action_poses = {}
    for act in root.findall(".//m:Action[@Name]", NS):
        name = act.attrib["Name"]
        poses = []
        for pose in act.findall(".//m:Pose", NS):
            img = pose.attrib.get("Image", "").lstrip("/")
            if not img:
                continue
            dur = int(pose.attrib.get("Duration", "4"))
            anchor = pose.attrib.get("ImageAnchor", "")
            vel = pose.attrib.get("Velocity", "")
            poses.append((img, dur, anchor, vel))
        if poses:
            action_poses[name] = poses
    return action_poses


def make_contact_sheet(title_items, scale=3):
    cw, ch = 128 * scale, 128 * scale + 28
    cols = min(4, max(1, len(title_items)))
    rows = (len(title_items) + cols - 1) // cols
    canvas = Image.new("RGBA", (cols * cw, rows * ch), (242, 242, 242, 255))
    draw = ImageDraw.Draw(canvas)
    for idx, (label, path) in enumerate(title_items):
        r, c = divmod(idx, cols)
        ox, oy = c * cw, r * ch + 28
        for y in range(0, 128 * scale, 24):
            for x in range(0, 128 * scale, 24):
                col = (228, 228, 228, 255) if ((x // 24 + y // 24) % 2 == 0) else (255, 255, 255, 255)
                draw.rectangle([ox + x, oy + y, ox + x + 23, oy + y + 23], fill=col)
        im = Image.open(path).convert("RGBA").resize((128 * scale, 128 * scale), Image.NEAREST)
        canvas.alpha_composite(im, (ox, oy))
        draw.text((ox + 6, oy - 20), label, fill=(20, 20, 20, 255))
    return canvas


def make_gif(poses, out_path):
    frames = []
    durations = []
    for img_name, dur, _, _ in poses:
        src = os.path.join(RUNNER_IMG_DIR, img_name)
        im = Image.open(src).convert("RGBA")
        bg = Image.new("RGBA", (128, 128), (255, 255, 255, 255))
        bg.alpha_composite(im)
        frames.append(bg.resize((256, 256), Image.NEAREST).convert("P", palette=Image.ADAPTIVE))
        # Shimeji tick = 40ms; clamp stay poses (250 ticks) to 600ms in preview GIF
        durations.append(min(600, max(60, dur * 40)))
    if len(frames) >= 2:
        frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=durations, loop=0)


def main():
    action_poses = parse_actions()
    if os.path.isdir(REVIEW_DIR):
        shutil.rmtree(REVIEW_DIR)
    os.makedirs(REVIEW_DIR, exist_ok=True)

    used_imgs = set()
    summary_lines = [
        "# DesktopPet 按动作分类人工审核目录",
        "",
        "本目录由 `export_review_folders.py` 从 `tools/runner/conf/actions.xml` + `tools/runner/img/DesktopPet/` 自动生成，仅供按动作分组审核。",
        "",
        "> ⚠ **修改源提示**：审核发现问题后，请改原图真源 `sprites/shimeN.png`（再跑 `postprocess.py → make_props.py → fill_frames.py → export_review_folders.py`），不要直接改本目录里的副本。",
        "",
        "| 审核文件夹 | 包含动作 | 帧序列 |",
        "|---|---|---|",
    ]

    for folder, act_names in CATEGORIES:
        fdir = os.path.join(REVIEW_DIR, folder)
        os.makedirs(fdir, exist_ok=True)
        sheet_items = []
        folder_desc = []
        gif_source = None

        for act in act_names:
            poses = action_poses.get(act, [])
            if not poses:
                continue
            folder_desc.append(f"{act}({len(poses)}拍)")
            if gif_source is None and len(poses) >= 2:
                gif_source = (act, poses)
            # Deduplicate identical consecutive/repeated names in file copy while preserving order
            for idx, (img_name, dur, anchor, vel) in enumerate(poses, 1):
                used_imgs.add(img_name)
                src = os.path.join(RUNNER_IMG_DIR, img_name)
                dst_name = f"{act}_{idx:02d}_{img_name}"
                dst = os.path.join(fdir, dst_name)
                shutil.copy2(src, dst)
                sheet_items.append((f"{act} #{idx}: {img_name} ({dur}t)", dst))

            if len(poses) >= 2:
                make_gif(poses, os.path.join(fdir, f"_{act}_动图预览.gif"))

        if sheet_items:
            sheet = make_contact_sheet(sheet_items, scale=3)
            sheet.save(os.path.join(fdir, "_拼图预览.png"))

        # Compact unique frame list for README
        uniq = []
        for act in act_names:
            for img_name, _, _, _ in action_poses.get(act, []):
                if img_name not in uniq:
                    uniq.append(img_name)
        summary_lines.append(f"| `{folder}/` | {', '.join(folder_desc)} | {', '.join(uniq)} |")

    # Put sleep base frame shime47.png in 07_睡觉Zzz_Sleep if present
    sleep_base = os.path.join(BASE, "output", "shime47.png")
    if os.path.isfile(sleep_base):
        shutil.copy2(sleep_base, os.path.join(REVIEW_DIR, "07_睡觉Zzz_Sleep", "_底图无Zzz_output_shime47.png"))

    # Collect unused frames in runner img dir
    all_runner_pngs = sorted(
        (f for f in os.listdir(RUNNER_IMG_DIR) if f.startswith("shime") and f.endswith(".png")),
        key=lambda x: int(x[5:-4]) if x[5:-4].isdigit() else 999,
    )
    unused = [f for f in all_runner_pngs if f not in used_imgs]
    udir = os.path.join(REVIEW_DIR, "99_未引用或备用帧_Unused")
    os.makedirs(udir, exist_ok=True)
    unused_items = []
    for f in unused:
        src = os.path.join(RUNNER_IMG_DIR, f)
        dst = os.path.join(udir, f)
        shutil.copy2(src, dst)
        unused_items.append((f, dst))
    if unused_items:
        make_contact_sheet(unused_items, scale=2).save(os.path.join(udir, "_拼图预览.png"))
    summary_lines.append(f"| `99_未引用或备用帧_Unused/` | 未被 actions.xml 引用 ({len(unused)} 张) | {', '.join(unused)} |")

    with open(os.path.join(REVIEW_DIR, "README.md"), "w", encoding="utf-8") as fp:
        fp.write("\n".join(summary_lines) + "\n")

    print(f"Exported review folders to {REVIEW_DIR}")
    print(f"Used in actions.xml: {len(used_imgs)} frames; Unused/Legacy: {len(unused)} frames")


if __name__ == "__main__":
    main()
