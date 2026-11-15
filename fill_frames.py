#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
按 pose_prompts.md「偷懒做法」把 output/ 里的核心帧合成标准 46 帧图包：
  1~33   直接取自 output/（postprocess.py 的产物）
  34~37  老 IE 彩蛋，复用站立/走路/跳跃帧
  38~46  额外槽位占位，复用站立帧（43~45 除外：make_props.py 的合成道具帧）
输出 img/DesktopPet/shime1~46.png，并自动部署到运行目录（逐文件 md5 校验），
最后校验根 conf/ 交付镜像是否与运行版 conf 一致。

⚠ 重跑须知（见 .workbuddy/memory/2026-11-13.md）：
  - img/DesktopPet/shime2、shime3 上做过手工像素手术（后腿抬脚、抬头低头对齐背线），
    shime6~10 于 2026-11-14 切除原图误画的头顶吊绳。手术只存在于 img/DesktopPet，
    output/ 里没有。本脚本默认**保留**这些帧现状不覆盖（SURGERY_PRESERVE）；
    确要从 output/ 刷新时加 --refresh-surgery，刷新后必须按记忆文档重新手术/切绳。
  - 43~45 由 make_props.py 生成（睡觉 Zzz 两相位、举牌木牌），先跑 make_props.py
    再跑本脚本；牌面文案定制：python make_props.py --sign-text 文案。
  - 部署终点是运行目录 img/DesktopPet（02:25 事故：只更新了 img/ 没拷进运行器，
    "验证"验证的是旧图）。部署后需重启 javaw（start_DesktopPet.bat）才生效。
"""
import argparse
import hashlib
import os
import shutil
import sys

from PIL import Image

from sheet import checkerboard_sheet

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "output")     # postprocess.py 的产物
CHAR_NAME = "DesktopPet"               # 角色名（img/ 下的子目录名，= settings.properties 的 ActiveShimeji）
CHAR_DIR = os.path.join(BASE, "img", CHAR_NAME)
RUNNER_IMG_DIR = os.path.join(BASE, "tools", "runner", "img", CHAR_NAME)

CONF_MIRROR_DIR = os.path.join(BASE, "conf")                    # 交付镜像（见 conf/README.md）
RUNNER_CONF_DIR = os.path.join(BASE, "tools", "runner", "conf")  # 运行版（唯一真源）
CONF_FILES = ("actions.xml", "behaviors.xml")

TOTAL_FRAMES = 95
CORE_FRAMES = set(range(1, 34)) | {38, 39, 40, 41} | set(range(48, 80)) | {84, 85, 86, 87} | set(range(88, 96))  # 核心帧（含步态/坠落/跳跃/落地/晃腿/舔毛/爬墙/转头与被拎过渡补帧）
PROPS_FRAMES = {43, 44, 45, 80, 81, 82, 83}  # make_props.py 合成帧（睡觉 Zzz 六相位循环、举牌）

# 手术/切绳帧：img/ 里现存的是手术后的真源（shime2/3 步态手术、shime6~10 切除原图
# 误画的头顶吊绳，2026-11-14），output/ 里没有这些改动，重跑默认保留不覆盖
SURGERY_PRESERVE = {2, 3, 6, 7, 8, 9, 10}

# 老 IE 彩蛋：目标帧 -> 复用源帧
IE_EASTER_EGGS = {34: 1, 35: 2, 36: 3, 37: 22}
# 额外槽位占位（繁殖等行为已禁用；43~45 让位给道具帧；38~41 已入 CORE）
PLACEHOLDERS = {n: 1 for n in range(38, TOTAL_FRAMES + 1)
                if n not in PROPS_FRAMES and n not in CORE_FRAMES}

# 拼图参数：10 列、缩到 64px、小棋盘格
SHEET_COLS, SHEET_CELL, SHEET_GAP, SHEET_BLOCK = 10, 64, 4, 8
SHEET_LIGHT, SHEET_DARK = 235, 205


def log(*a):
    print(*a, flush=True)


def frame_path(directory, n):
    return os.path.join(directory, f"shime{n}.png")


def build_frames(refresh_surgery=False):
    """按映射把 46 帧全部落到 img/<角色名>/（手术帧默认保留现状）。"""
    os.makedirs(CHAR_DIR, exist_ok=True)
    for n in CORE_FRAMES:
        dst = frame_path(CHAR_DIR, n)
        if n in SURGERY_PRESERVE and os.path.isfile(dst) and not refresh_surgery:
            log(f"shime{n}：保留 img 现存手术帧（--refresh-surgery 可从 output/ 刷新）")
            continue
        shutil.copy2(frame_path(SRC, n), dst)
    for n in PROPS_FRAMES:
        shutil.copy2(frame_path(SRC, n), frame_path(CHAR_DIR, n))
    for dst, src in IE_EASTER_EGGS.items():
        # 源优先取本目录刚就位的帧：shime2/3 是手术帧（output/ 里是术前旧图，
        # 走 SRC 会把 35/36 退回手术前的点头旧图），核心帧循环之后 CHAR_DIR 必有源帧
        src_path = frame_path(CHAR_DIR, src)
        if not os.path.isfile(src_path):
            src_path = frame_path(SRC, src)
        shutil.copy2(src_path, frame_path(CHAR_DIR, dst))
    for dst, src in PLACEHOLDERS.items():
        shutil.copy2(frame_path(SRC, src), frame_path(CHAR_DIR, dst))


def verify_frames():
    missing = [n for n in range(1, TOTAL_FRAMES + 1)
               if not os.path.isfile(frame_path(CHAR_DIR, n))]
    log(f"{TOTAL_FRAMES} 帧完整性：{'缺失 ' + str(missing) if missing else '齐全'}")
    return not missing


def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def deploy_to_runner():
    """拷贝 46 帧到运行目录并逐文件 md5 校验（02:25 事故的固定动作）。

    校验失败 / 运行目录缺失 = 部署未完成 → 退出码 1（静默成功会让调用方
    把失败当成功，02:25 事故的同类风险）。
    """
    if not os.path.isdir(RUNNER_IMG_DIR):
        log(f"部署终止：运行目录不存在 {RUNNER_IMG_DIR}")
        raise SystemExit(1)
    for n in range(1, TOTAL_FRAMES + 1):
        shutil.copy2(frame_path(CHAR_DIR, n), frame_path(RUNNER_IMG_DIR, n))
    mismatch = [n for n in range(1, TOTAL_FRAMES + 1)
                if md5(frame_path(CHAR_DIR, n)) != md5(frame_path(RUNNER_IMG_DIR, n))]
    if mismatch:
        log(f"部署校验失败，以下帧不一致：{mismatch}")
        raise SystemExit(1)
    log(f"部署完成并校验一致：{TOTAL_FRAMES} 帧 -> {RUNNER_IMG_DIR}")
    log("若桌宠正在运行，重启桌宠（start_DesktopPet.bat）后生效")


SHEET_PATH = os.path.join(BASE, "img", f"{CHAR_NAME}_sheet55.png")


def build_sheet():
    images = [Image.open(frame_path(CHAR_DIR, n)).convert("RGBA")
              for n in range(1, TOTAL_FRAMES + 1)]
    sheet = checkerboard_sheet(images, cell=SHEET_CELL, cols=SHEET_COLS,
                               gap=SHEET_GAP, block=SHEET_BLOCK,
                               light=SHEET_LIGHT, dark=SHEET_DARK)
    sheet.save(SHEET_PATH)
    log(f"{TOTAL_FRAMES} 帧拼图：{SHEET_PATH}")


def check_conf_mirror():
    """校验根 conf/ 交付镜像与运行版 conf 是否一致（防镜像悄悄过期）。"""
    if not os.path.isdir(CONF_MIRROR_DIR):
        return
    stale = []
    for name in CONF_FILES:
        mirror = os.path.join(CONF_MIRROR_DIR, name)
        runner = os.path.join(RUNNER_CONF_DIR, name)
        if not os.path.isfile(mirror) or not os.path.isfile(runner) \
                or md5(mirror) != md5(runner):
            stale.append(name)
    if stale:
        log(f"警告：根 conf 交付镜像与运行版不一致（{', '.join(stale)}），"
            f"运行版 {RUNNER_CONF_DIR} 是唯一真源（见 conf/README.md）。同步命令：")
        for name in stale:
            log(f"  cp tools/runner/conf/{name} conf/")
    else:
        log("根 conf 交付镜像与运行版一致")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh-surgery", action="store_true",
                    help="从 output/ 刷新 shime2/3（刷新后须按记忆文档重新手术）")
    args = ap.parse_args()
    build_frames(refresh_surgery=args.refresh_surgery)
    if not verify_frames():
        log("帧完整性校验未通过，终止（不进入拼图/部署）")
        raise SystemExit(1)
    build_sheet()
    deploy_to_runner()
    check_conf_mirror()


if __name__ == "__main__":
    main()
