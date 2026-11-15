#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""棋盘底拼图：把一组方形 RGBA 帧贴到棋盘格背景上，供人工检查透明边缘与帧间一致性。

postprocess.py（放大检查）和 fill_frames.py（46 帧总览）共用此模块。
"""
import numpy as np
from PIL import Image


def checkerboard_sheet(images, cell, cols=5, gap=8, block=16, light=255, dark=220):
    """返回棋盘底拼图 Image。images 依次从左到右、从上到下排列。

    cell   = 单元格边长（帧会 NEAREST 缩放到 cell×cell，放大缩小均可）
    gap    = 单元格间距
    block  = 棋盘格方块边长
    light/dark = 棋盘两色的灰度值
    """
    n = len(images)
    rows = (n + cols - 1) // cols
    W = cols * cell + (cols + 1) * gap
    H = rows * cell + (rows + 1) * gap
    yy, xx = np.mgrid[0:H, 0:W]
    checker = ((xx // block) + (yy // block)) % 2 == 0
    sheet = np.full((H, W, 4), 255, np.uint8)
    gray = np.where(checker, light, dark).astype(np.uint8)
    sheet[..., 0] = sheet[..., 1] = sheet[..., 2] = gray
    sheet = Image.fromarray(sheet, "RGBA")
    for idx, img in enumerate(images):
        r, c = idx // cols, idx % cols
        x0 = c * cell + (c + 1) * gap
        y0 = r * cell + (r + 1) * gap
        im = img.resize((cell, cell), Image.NEAREST)
        sheet.paste(im, (x0, y0), im)
    return sheet
