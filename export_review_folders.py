#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按运行版 actions.xml 生成每个动作的审核帧、拼图和动图。"""
import os
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.abspath(__file__))
ACTIONS_XML = os.path.join(BASE, "tools", "runner", "conf", "actions.xml")
RUNNER_IMG_DIR = os.path.join(BASE, "tools", "runner", "img", "DesktopPet")
REVIEW_DIR = os.path.join(BASE, "review_actions")
NS = {"m": "http://www.group-finity.com/Mascot"}

ACTION_FOLDERS = {
    "Stand": "站立",
    "Walk": "走路",
    "Dash": "冲刺",
    "Sit": "端坐",
    "SitAndLookUp": "端坐仰头",
    "SitAndLookAtMouse": "端坐看鼠标",
    "SitAndSpinHeadAction": "端坐转头",
    "LickFurAnim": "舔毛",
    "Sprawl": "趴卧",
    "Creep": "爬行",
    "GrabWall": "抓墙",
    "Falling": "坠落",
    "Bouncing": "落地回弹",
    "SitDownAnim": "坐下",
    "StandUpAnim": "坐姿起身",
    "LieDownAnim": "趴下",
    "RiseFromLie": "趴姿起身",
    "Tripping": "绊倒",
    "Pinched": "被拎",
    "Resisting": "挣扎",
    "SleepZzz": "睡觉",
    "ShowSign": "举牌",
}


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


def export_actions(review_dir, action_poses):
    used_imgs = set()
    summary_lines = [
        "# DesktopPet 按动作分类人工审核目录",
        "",
        "本目录由 `export_review_folders.py` 按运行版 `actions.xml` 和运行帧生成。每个动作独占一个文件夹。帧名前缀是该帧在动作配置中首次出现的位次。完整帧序保留重复项。",
        "",
        "按文件名中的 `shimeN` 找到 `sprites/<动作>/` 对应原图，再运行 `postprocess.py → make_props.py → fill_frames.py → export_review_folders.py` 更新审核图。",
        "",
        "| 审核文件夹 | 配置动作 | 完整帧序 |",
        "|---|---|---|",
    ]

    for action, poses in action_poses.items():
        folder = ACTION_FOLDERS.get(action, action)
        if Path(folder).name != folder or folder in {".", ".."}:
            raise ValueError(f"动作名无法用作审核目录：{action}")
        directory = review_dir / folder
        directory.mkdir()
        sheet_items = []
        exported = set()
        for index, (image_name, duration, _, _) in enumerate(poses, 1):
            if image_name in exported:
                continue
            exported.add(image_name)
            destination = directory / f"{index:02d}_{Path(image_name).name}"
            shutil.copy2(Path(RUNNER_IMG_DIR) / image_name, destination)
            sheet_items.append((f"#{index}: {image_name} ({duration}t)", destination))

        used_imgs.update(exported)
        make_contact_sheet(sheet_items).save(directory / "_拼图预览.png")
        make_gif(poses, directory / "_动图预览.gif")
        sequence = " → ".join(Path(image_name).stem for image_name, *_ in poses)
        summary_lines.append(f"| [{folder}/]({folder}/) | `{action}` | {sequence} |")

    sleep_base = Path(BASE) / "output" / "shime47.png"
    if sleep_base.is_file():
        directory = review_dir / "合成原料"
        directory.mkdir()
        shutil.copy2(sleep_base, directory / "01_shime47.png")
        summary_lines.append("| [合成原料/](合成原料/) | 睡觉合成底图 | shime47 |")

    unused = sorted(
        (source for source in Path(RUNNER_IMG_DIR).glob("shime*.png") if source.name not in used_imgs),
        key=lambda source: int(source.stem[5:]) if source.stem[5:].isdigit() else float("inf"),
    )
    if unused:
        directory = review_dir / "未引用帧"
        directory.mkdir()
        unused_items = []
        for index, source in enumerate(unused, 1):
            destination = directory / f"{index:02d}_{source.name}"
            shutil.copy2(source, destination)
            unused_items.append((source.name, destination))
        make_contact_sheet(unused_items, scale=2).save(directory / "_拼图预览.png")
        summary_lines.append(f"| [未引用帧/](未引用帧/) | {len(unused)} 张 | |")

    (review_dir / "README.md").write_bytes(("\n".join(summary_lines) + "\n").encode("utf-8"))
    return len(used_imgs), len(unused)


def main():
    action_poses = parse_actions()
    target = Path(REVIEW_DIR).absolute()
    if target.resolve() != target:
        raise ValueError(f"审核目录不能指向其他位置：{target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=f".{target.name}-", dir=target.parent) as temporary:
        staging = Path(temporary)
        generated = staging / "generated"
        generated.mkdir()
        used, unused = export_actions(generated, action_poses)

        previous = staging / "previous"
        if target.exists():
            target.rename(previous)
        try:
            generated.rename(target)
        except OSError:
            if previous.exists():
                previous.rename(target)
            raise

    print(f"Exported review folders to {target}")
    print(f"Used in actions.xml: {used} frames; Unused/Legacy: {unused} frames")


if __name__ == "__main__":
    main()
