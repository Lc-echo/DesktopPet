#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
程序合成道具帧（不经过豆包/postprocess，直接在 output/ 产物上叠加）：
  shime43/44  睡觉帧：shime47（闭眼趴睡）+ 头顶 Zzz 两相位（Zzz 逐帧上飘）
  shime45     举牌帧：shime11（端坐）+ 前方木牌（牌面文案可用 --sign-text 定制，加价项）

色板纪律：
  - 猫像素一概不动（Zzz 只画在 alpha==0 的空白区，逐像素断言）；
  - Zzz 只用猫 16 色板里已有的白(251,249,243)与深描边(40,38,38)；
  - 木牌是新增道具，用 4 个固定道具色（不入 postprocess 的 k-means 池）；
  - 硬编码色值启动期断言仍存在于底图（assert_base_colors：色板重算漂移 → 显式报错，
    而不是悄悄把板外色混进道具帧）；
  - 输出确定性：无随机数，同输入同输出。
重跑：python make_props.py（默认牌面「喵」）；定制文案：python make_props.py --sign-text 你好
"""
import argparse
import math
import os
import hashlib

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "output")

# 猫色板取色（全部已存在于 output 帧；2026-11-19 链式走路帧重画、全组重算色板后实测更新）
ZZZ_FILL = (252, 250, 245, 255)   # 白（猫胸白；2026-11-19 4帧走路重画+40校正后重算色板实测）
ZZZ_EDGE = (35, 33, 33, 255)      # 深描边（同上，新板最深色）
# 木牌道具色（固定常量，仅出现在 shime45）
WOOD_DARK = (110, 68, 38, 255)
WOOD_MID = (176, 118, 62, 255)
WOOD_LIGHT = (214, 170, 110, 255)
SIGN_TEXT = (252, 250, 245, 255)  # 牌面文字用猫板白（同 ZZZ_FILL）

FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"

# Z 字形（像素位图，行=1 画）
Z_BIG = ("111111",
         "....1.",
         "...1..",
         "..1...",
         ".1....",
         "1.....",
         "111111")
Z_MID = ("11111",
         "...1.",
         "..1..",
         ".1...",
         "1....",
         "11111")
Z_SMALL = ("1111",
           "..1.",
           ".1..",
           "1...",
           "1111")

# 6 相位连续传送带式上飘轨迹（43, 44, 80, 81, 82, 83）：3 个 Z 等距错峰上飘，循环零跳变
SLEEP_PHASE_FRAMES = (43, 44, 80, 81, 82, 83)


def build_sleep_phases():
    phases = []
    for t in range(len(SLEEP_PHASE_FRAMES)):
        poses = []
        for slot in range(3):
            p = (slot / 3.0 + t / (3.0 * len(SLEEP_PHASE_FRAMES))) % 1.0
            x = 20 + round(15 * p + 2 * math.sin(2 * math.pi * p))
            y = round(76 - 34 * p)
            if p < 0.22 or p >= 0.72:
                glyph = Z_SMALL
            elif 0.36 <= p < 0.62:
                glyph = Z_BIG
            else:
                glyph = Z_MID
            poses.append((glyph, x, y))
        phases.append((SLEEP_PHASE_FRAMES[t], poses, str(t + 1)))
    return phases

# 木牌几何（端坐猫 bbox x21..106，牌立在前爪前方、允许少量前向遮挡）
BOARD = (1, 88, 31, 106)     # x0,y0,x1,y1（含边框，30x18）
STICK = (15, 106, 18, 128)   # 立柱落地（y=127 为地面末行）
TEXT_BOX = (4, 91, 28, 103)  # 牌面文字可绘制区


def log(*a):
    print(*a, flush=True)


def assert_base_colors(base, needed, where):
    """断言硬编码道具色仍存在于底图调色板（启动期 fail fast）。

    postprocess 全量重算 16 色板会让全组颜色轻微漂移；一旦底图里不再有
    这些色值，继续硬画就会把板外色混进道具帧（违反「道具色只用猫板色」纪律）。
    在这里显式报错，提醒按新板色更新 ZZZ_FILL/ZZZ_EDGE/SIGN_TEXT。
    """
    present = set(base.getdata())
    missing = [c for c in needed if c not in present]
    if missing:
        raise RuntimeError(
            f"{where}：道具色 {missing} 已不在底图调色板中（色板重算漂移）。"
            f"请从 {where} 实测取色更新模块顶部的硬编码色值后再跑")


def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def draw_glyph(dst, glyph, ox, oy, base):
    """带 1px 描边地画一个字形；任何落点碰到猫像素(alpha>0)直接报错。"""
    rows = list(glyph)
    pts_fill, pts_edge = [], []
    for gy, row in enumerate(rows):
        for gx, c in enumerate(row):
            if c != "1":
                continue
            pts_fill.append((ox + gx, oy + gy))
    for x, y in pts_fill:
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if (nx, ny) not in pts_fill:
                pts_edge.append((nx, ny))
    for x, y in set(pts_edge) | set(pts_fill):
        if base.getpixel((x, y))[3] > 0:
            raise RuntimeError(f"Zzz 落点 ({x},{y}) 与猫像素重叠，请调整位图位置")
    px = dst.load()
    for x, y in set(pts_edge):
        px[x, y] = ZZZ_EDGE
    for x, y in pts_fill:
        px[x, y] = ZZZ_FILL


def make_sleep():
    base = Image.open(os.path.join(SRC, "shime47.png")).convert("RGBA")
    assert_base_colors(base, (ZZZ_FILL, ZZZ_EDGE), "shime47")
    for phase, poses, name in build_sleep_phases():
        im = base.copy()
        for glyph, x, y in poses:
            draw_glyph(im, glyph, x, y, base)
        out = os.path.join(SRC, f"shime{phase}.png")
        im.save(out)
        log(f"shime{phase}（睡觉相位{name}）：{out} md5={md5(out)[:8]}")


def render_text_mask(text, box_w, box_h):
    """文字 → 二值位图（LANCZOS 缩到牌面内区 + 阈值），确定性。"""
    font = ImageFont.truetype(FONT_PATH, 40)
    tmp = Image.new("L", (box_w * 4, box_h * 4), 0)
    ImageDraw.Draw(tmp).text((4, 4), text, fill=255, font=font)
    bbox = tmp.getbbox()
    if bbox is None:
        raise RuntimeError(f"文案渲染为空：{text!r}")
    glyph = tmp.crop(bbox)
    scale = min((box_w - 2) / glyph.width, (box_h - 2) / glyph.height)
    w, h = max(1, int(glyph.width * scale)), max(1, int(glyph.height * scale))
    small = glyph.resize((w, h), Image.LANCZOS)
    return small.point(lambda v: 255 if v >= 128 else 0)


def make_sign(text):
    base = Image.open(os.path.join(SRC, "shime11.png")).convert("RGBA")
    assert_base_colors(base, (SIGN_TEXT,), "shime11")
    im = base.copy()
    px = im.load()
    bx0, by0, bx1, by1 = BOARD
    sx0, sy0, sx1, sy1 = STICK
    # 立柱（板前画柱，柱再压板下缘）
    for y in range(sy0, sy1):
        for x in range(sx0, sx1):
            edge = x in (sx0, sx1 - 1)
            px[x, y] = WOOD_DARK if edge else WOOD_MID
    # 牌面
    for y in range(by0, by1):
        for x in range(bx0, bx1):
            border = x in (bx0, bx1 - 1) or y in (by0, by1 - 1)
            px[x, y] = WOOD_DARK if border else WOOD_MID
    # 板顶 1px 浅木高光
    for x in range(bx0 + 1, bx1 - 1):
        px[x, by0 + 1] = WOOD_LIGHT
    # 文案
    tx0, ty0, tx1, ty1 = TEXT_BOX
    mask = render_text_mask(text, tx1 - tx0, ty1 - ty0)
    ox = tx0 + (tx1 - tx0 - mask.width) // 2
    oy = ty0 + (ty1 - ty0 - mask.height) // 2
    mp = mask.load()
    for y in range(mask.height):
        for x in range(mask.width):
            if mp[x, y]:
                px[ox + x, oy + y] = SIGN_TEXT
    out = os.path.join(SRC, "shime45.png")
    im.save(out)
    log(f"shime45（举牌「{text}」）：{out} md5={md5(out)[:8]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sign-text", default="喵", help="牌面文案（加价项定制点）")
    args = ap.parse_args()
    make_sleep()
    make_sign(args.sign_text)


if __name__ == "__main__":
    main()
