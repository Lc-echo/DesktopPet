#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 output/ 里实际在用的帧合成图包并部署：
  按 KEPT_FRAMES（actions.xml 实际引用的 54 帧）从 output/ 取图，输出
  img/DesktopPet/，自动部署到运行目录（逐文件 md5 校验），并校验根 conf 镜像。

2026-11-15 精简：帧包从 98 帧（含 41 备用）收缩到实际在用的 57 帧；未引用帧
  已从各目录删除，output/shime47.png 作为 make_props 合成睡觉帧的原料单独保留。

⚠ 重跑须知：
  - img/DesktopPet/shime6~9 是切除头顶吊绳后的版本（切绳只存在于 img/DesktopPet，
    output/ 里是带绳原图），本脚本默认保留不覆盖（SURGERY_PRESERVE）；
    --refresh-surgery 会用 output 带绳版覆盖，之后必须重新切绳。
  - 43/44/45/80~83 由 make_props.py 生成，先跑 make_props 再跑本脚本；
    牌面文案定制：python make_props.py --sign-text 文案。
  - 部署后需重启（start_DesktopPet.bat）才生效。
"""
import argparse
import hashlib
import os
import shutil

from PIL import Image

from sheet import checkerboard_sheet

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "output")     # postprocess.py + make_props.py 的产物
CHAR_NAME = "DesktopPet"               # 角色名（img/ 下子目录名，= settings 的 ActiveShimeji）
CHAR_DIR = os.path.join(BASE, "img", CHAR_NAME)
RUNNER_IMG_DIR = os.path.join(BASE, "tools", "runner", "img", CHAR_NAME)

CONF_MIRROR_DIR = os.path.join(BASE, "conf")                    # 交付镜像（见 conf/README.md）
RUNNER_CONF_DIR = os.path.join(BASE, "tools", "runner", "conf")  # 运行版（唯一真源）
CONF_FILES = ("actions.xml", "behaviors.xml")

# actions.xml 实际引用的 66 帧（2026-11-16 丝滑补帧 99~111、移除仰肚皮的旧 4；道具帧 7 张由 make_props 生成）
KEPT_FRAMES = (
    1, 5, 6, 7, 8, 9, 11, 13, 15, 18, 19, 20, 21, 26, 30,
    38, 39, 40, 41, 43, 44, 45, 48, 53, 56, 57, 60, 61, 62, 63,
    64, 65, 66, 69, 70, 71, 72, 73, 77, 78, 79, 80, 81,
    82, 83, 85, 86, 88, 90, 91, 95, 96, 98,
    99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111,
)
PROPS_FRAMES = {43, 44, 45, 80, 81, 82, 83}  # make_props.py 合成帧（睡觉 Zzz、举牌）

# 切绳手术帧：img/ 现存是切绳版（output/ 是带绳原图），重跑默认保留不覆盖
SURGERY_PRESERVE = {6, 7, 8, 9}

# 拼图参数：10 列、缩到 64px、小棋盘格
SHEET_COLS, SHEET_CELL, SHEET_GAP, SHEET_BLOCK = 10, 64, 4, 8
SHEET_LIGHT, SHEET_DARK = 235, 205


def log(*a):
    print(*a, flush=True)


def frame_path(directory, n):
    return os.path.join(directory, f"shime{n}.png")


def build_frames(refresh_surgery=False):
    """按 KEPT_FRAMES 把图落到 img/<角色名>/（切绳帧默认保留现状）。"""
    os.makedirs(CHAR_DIR, exist_ok=True)
    for n in KEPT_FRAMES:
        dst = frame_path(CHAR_DIR, n)
        if n in SURGERY_PRESERVE and os.path.isfile(dst) and not refresh_surgery:
            log(f"shime{n}：保留 img 现存切绳帧（--refresh-surgery 可从 output/ 刷新）")
            continue
        shutil.copy2(frame_path(SRC, n), dst)


def verify_frames():
    missing = [n for n in KEPT_FRAMES if not os.path.isfile(frame_path(CHAR_DIR, n))]
    log(f"{len(KEPT_FRAMES)} 帧完整性：{'缺失 ' + str(missing) if missing else '齐全'}")
    return not missing


def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def deploy_to_runner():
    """拷贝 KEPT_FRAMES 到运行目录并逐文件 md5 校验（02:25 事故的固定动作）。

    校验失败 / 运行目录缺失 = 部署未完成 → 退出码 1，静默成功会让调用方
    把失败当成功（02:25 事故的同类风险）。
    """
    if not os.path.isdir(RUNNER_IMG_DIR):
        log(f"部署终止：运行目录不存在 {RUNNER_IMG_DIR}")
        raise SystemExit(1)
    for n in KEPT_FRAMES:
        shutil.copy2(frame_path(CHAR_DIR, n), frame_path(RUNNER_IMG_DIR, n))
    mismatch = [n for n in KEPT_FRAMES
                if md5(frame_path(CHAR_DIR, n)) != md5(frame_path(RUNNER_IMG_DIR, n))]
    if mismatch:
        log(f"部署校验失败，以下帧不一致：{mismatch}")
        raise SystemExit(1)
    log(f"部署完成并校验一致：{len(KEPT_FRAMES)} 帧 -> {RUNNER_IMG_DIR}")
    log("若桌宠正在运行，重启桌宠（start_DesktopPet.bat）后生效")


SHEET_PATH = os.path.join(BASE, "img", f"{CHAR_NAME}_sheet66.png")


def build_sheet():
    images = [Image.open(frame_path(CHAR_DIR, n)).convert("RGBA")
              for n in KEPT_FRAMES]
    sheet = checkerboard_sheet(images, cell=SHEET_CELL, cols=SHEET_COLS,
                               gap=SHEET_GAP, block=SHEET_BLOCK,
                               light=SHEET_LIGHT, dark=SHEET_DARK)
    sheet.save(SHEET_PATH)
    log(f"{len(KEPT_FRAMES)} 帧拼图：{SHEET_PATH}")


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
                    help="从 output/ 刷新 shime6~9（带绳版，刷新后须重新切绳）")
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
