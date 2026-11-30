#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
像素桌宠后处理流水线：
  1. flood fill 去白底 -> 转透明；收边清掉边缘残留的浅灰 halo
  2. 以站立帧 shime1 的高度为基准算统一缩放比（所有帧共用，保证体长一致）
  3. 裁剪内容 bbox，用统一缩放比缩放，按 V_GAP 垂直对齐到 128x128 画布
     —— 修两个毛病：① 居中导致猫悬空（脚不着底）；② 每帧独立缩放导致忽大忽小
  4. 从全部帧统一 k-means 提取 16 色板并映射（锁同一套色板）
  5. 输出 128x128 透明 PNG 到 output/，并生成棋盘底拼图供人工检查

⚠ 注意事项（改动前必读）：
  - V_GAP 与 tools/runner/conf/actions.xml 中爬墙/天花板动作的锚点几何绑定
    （详见 .workbuddy/memory/2026-11-13.md），单独改这一处会造成帧与锚点错位。
  - 本脚本只写到 output/；img/DesktopPet 由 fill_frames.py 合成，shime2/3 的手工像素
    手术只存在于 img/DesktopPet，重跑管线不会恢复它们。
"""
import os
import re
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageDraw

from sheet import checkerboard_sheet

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "sprites")
OUT = os.path.join(BASE, "output")

CANVAS = 128                # 最终画布
REF_FRAME = "shime1.png"    # 尺度基准帧（安静站立）
TARGET_H = 85               # 基准帧的目标高度（px）；所有帧共用同一缩放比，保证体长一致
BG_THRESH = 18              # floodfill 阈值（RGB L2 距离，覆盖近白噪声）
SEED_WHITE = 240            # floodfill 种子点判定：RGB 各通道 >= 此值视为纯白背景
HALO_THRESH = 235           # 收边：RGB 三通道均大于此值视为残留白边
HALO_PASS = 3               # 收边迭代次数
PALETTE_K = 16              # 色板颜色数
SAT_THRESH = 40             # 饱和度阈值：max-min 超过此值视为彩色像素（保眼睛/鼻子）
N_COLOR = 4                 # 彩色像素保留的色板槽位数
SEED = 0
KMEANS_ITERS = 40           # k-means 最大迭代数（定长迭代保证确定性，勿改）
KMEANS_ATOL = 0.3           # 中心收敛判定容差（RGB 均值差）

# 每帧垂直对齐（对齐参考默认角色实测 bbox 的做法，因为共用同一套 actions.xml 锚点）：
#   数字 = 底部空隙(px)，0=脚贴地；"top" = 顶部对齐（倒挂抓天花板）
#   ⚠ 爬墙(12/13/14)、倒挂(23/24/25)等帧的值与 actions.xml 锚点配套调出，见文件头注意事项
V_GAP = {
    "shime1.png": 0, "shime2.png": 0, "shime3.png": 0,
    "shime5.png": 5, "shime6.png": 3,          # 被拎
    "shime7.png": 4, "shime8.png": 4,          # 被拎摆动（4 倾角，后颈为枢轴，gap 取中间值）
    "shime9.png": 4, "shime10.png": 4,
    "shime11.png": 0,
    "shime12.png": 15, "shime13.png": 15, "shime14.png": 15,   # 扒墙 3 帧
    "shime18.png": 0, "shime19.png": 0,        # 落地压扁 + 回弹第 2 帧
    "shime20.png": 0, "shime21.png": 0,
    "shime23.png": "top", "shime24.png": "top", "shime25.png": "top",  # 倒挂 3 帧（顶部对齐）
    "shime15.png": 0, "shime16.png": 0, "shime17.png": 0,   # 坐姿转头 6 帧（第三批）
    "shime27.png": 0, "shime28.png": 0, "shime29.png": 0,
    "shime26.png": 0, "shime30.png": 0,
    "shime31.png": 0, "shime32.png": 0, "shime33.png": 0,      # 坐姿晃腿 3 帧
    "shime38.png": 0, "shime39.png": 0, "shime40.png": 0, "shime41.png": 0,  # 走路 4 帧对角循环（贴地）
    "shime47.png": 0,                                          # 闭眼趴睡底图（make_props 合成原料）
    "shime48.png": 0, "shime49.png": 0, "shime50.png": 0,      # 舔毛组（坐姿）
    "shime51.png": 0, "shime52.png": 0,
    "shime53.png": 0, "shime54.png": 0,                        # 爬行迈步相（贴地）
    "shime56.png": 0, "shime57.png": 0,                        # 爬行落地承重/蹬地推进（贴地）
    "shime55.png": 15,                                         # 扒墙收腿相（同 12/13/14）
    "shime58.png": 15, "shime59.png": 15,                      # 爬墙对侧爪上伸/身体上提（同 12/13/14）
    "shime64.png": 16, "shime65.png": 16, "shime66.png": 16,   # 坠落多相（悬空，同 4）
    "shime69.png": 0,                                          # 回弹直立过渡（贴地）
    "shime70.png": 0, "shime71.png": 0, "shime73.png": 0,      # 站坐趴过渡相（贴地；72 已删）
    "shime74.png": 0,                                          # 爬行收腹待机（贴地）
    "shime75.png": 15,                                         # 爬墙下降放爪（同 12/13/14）
    "shime76.png": 0,                                          # 上墙起身过渡（后脚贴地）
    "shime77.png": 5, "shime78.png": 4, "shime79.png": 4,      # 被拎绷直/挣扎扒抓/悬空踢蹬（同 5/7/6）
    "shime84.png": 0,                                          # 坐姿晃腿高抬爪（贴地）
    "shime85.png": 0, "shime86.png": 0,                        # 舔毛高低微摆（贴地，保持满高）
    "shime87.png": 15,                                         # 爬墙右爪下拉过渡（同 75）
    "shime88.png": 0, "shime89.png": 0, "shime90.png": 0, "shime91.png": 0,  # 坐姿转头过渡 15/30/45/60°（贴地）
    "shime92.png": 4, "shime93.png": 4, "shime94.png": 4,      # 被拎钟摆左右摆（同 7/8/9）
    "shime95.png": 4,                                         # 悬垂→蜷身挣扎过渡（同 78）
    "shime96.png": 0,                                         # 坐→趴半蹲过渡（贴地）
    "shime97.png": 4,                                         # 被拎大左摆（同 92/94，悬空）
    "shime98.png": 16,                                        # 长坠半展缓冲（同 64/66，悬空）
    # 丝滑补帧（100/101/105/111 已于 2026-11-19 清理删帧）
    "shime99.png": 16,                                         # 坠落：半展（悬空）
    "shime102.png": 0, "shime103.png": 0,                      # 坐下：微屈/深蹲（贴地）
    "shime104.png": 0,                                         # 站起：蓄力（贴地）
    "shime106.png": 0,                                         # 趴下前伸（贴地）
    "shime107.png": 0, "shime108.png": 0,                      # 趴起：半蹲/半站（贴地）
    "shime109.png": 0, "shime110.png": 0,                      # 爬行：前伸/蹬收（贴地）
}

# 离群帧体型校正系数：个别原图构图倍率偏大/偏小（或触发 128px 边界夹紧失真），
# 乘系数拉回 shime1/11/21 基准头身比，避免动作序列中忽大忽小。
FRAME_SCALE = {
    "shime91.png": 0.861,   # 108→93（60°，对齐 shime26）
    "shime64.png": 1.06,    # 坠落蜷身略放大对齐 99/65
    "shime99.png": 0.97,    # 坠落半展对齐 64/65
    "shime66.png": 0.97,    # 坠落收腿重画帧对齐 65/98
    "shime98.png": 0.98,    # 坠落缓冲对齐 65
    "shime18.png": 0.96,    # 落地压扁消除 130→128 clamp
    "shime19.png": 1.07,    # 落地回弹拉回基准头身比
    "shime102.png": 0.96,   # 坐下微屈对齐 1/103
    "shime70.png": 1.16,    # 坐下蹲姿修补 25% 缩水
    "shime103.png": 1.03,   # 坐下深蹲对齐 11
    "shime104.png": 0.92,   # 站起蓄力消除 133→128 clamp
    "shime96.png": 0.98,    # 坐→趴过渡微调
    "shime106.png": 0.88,   # 趴下前伸消除 136→128 clamp 并对齐 21
    "shime73.png": 1.10,    # 趴起撑身修补缩水
    "shime108.png": 0.98,   # 趴起半站对齐 1
    "shime109.png": 0.88,   # 爬行前伸消除 132→128 clamp 并对齐爬行组
    "shime110.png": 1.04,   # 爬行蹬收对齐爬行组
    "shime7.png": 0.97,     # 被拎摆动消除 131→128 clamp
    "shime77.png": 0.97,    # 被拎绷直对齐 5
    "shime78.png": 0.89,    # 挣扎扒抓修补体格偏壮
    "shime79.png": 0.89,    # 挣扎蹬踢修补体格偏壮
    "shime95.png": 0.96,    # 悬垂过渡对齐 5
    "shime40.png": 1.10,    # 走路灰前迈步相原图偏扁偏小，放大对齐 38 头身比
}


class Frame(NamedTuple):
    name: str
    rgba: np.ndarray    # H x W x 4
    bg: np.ndarray      # True = 背景（应透明）


def log(*a):
    print(*a, flush=True)


def is_near_white(px):
    return all(v >= SEED_WHITE for v in px)


def remove_bg(im, thresh):
    """返回 background 布尔 mask（True=背景/应透明）。"""
    w, h = im.size
    rgb = im.convert("RGB")
    MAG = (255, 0, 255)
    seeds = [
        (0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1),
        (w // 2, 0), (w // 2, h - 1), (0, h // 2), (w - 1, h // 2),
    ]
    px = rgb.load()
    for s in seeds:
        if is_near_white(px[s]):
            ImageDraw.floodfill(rgb, s, MAG, thresh=thresh)
    arr = np.array(rgb)
    return (arr[:, :, 0] == 255) & (arr[:, :, 1] == 0) & (arr[:, :, 2] == 255)


def erode_halo(bg, rgb_arr):
    """把与背景相邻、且接近白色的前景像素也归为背景，去掉抗锯齿白边。"""
    near_white = (rgb_arr[:, :, 0] > HALO_THRESH) & \
                 (rgb_arr[:, :, 1] > HALO_THRESH) & \
                 (rgb_arr[:, :, 2] > HALO_THRESH)
    mask = bg.copy()
    for _ in range(HALO_PASS):
        grown = mask.copy()
        grown[1:, :] |= mask[:-1, :]
        grown[:-1, :] |= mask[1:, :]
        grown[:, 1:] |= mask[:, :-1]
        grown[:, :-1] |= mask[:, 1:]
        new = grown & near_white & ~mask
        if not new.any():
            break
        mask |= new
    return mask


def collect_source_files():
    """读取动作子目录的源图，以 shimeN.png 为唯一键供后处理使用。"""
    path_map = {}
    for root, _dirs, names in os.walk(SRC):
        for name in names:
            if not name.lower().endswith(".png"):
                continue
            path = os.path.join(root, name)
            match = re.fullmatch(r"(?:[0-9]{2,}_)?(shime[0-9]+\.png)", name, re.IGNORECASE)
            if match is None:
                raise ValueError(f"原图文件名应为 NN_shimeN.png 或 shimeN.png：{path}")
            frame_name = match[1].lower()
            if frame_name in path_map:
                raise ValueError(f"原图帧号重复 {frame_name}：{path_map[frame_name]} 和 {path}")
            path_map[frame_name] = path
    return path_map


def strip_backgrounds(files, path_map):
    """阶段 1：逐帧去白底，返回带透明度的 Frame 列表。"""
    frames = []
    for f in files:
        im = Image.open(path_map[f]).convert("RGBA")
        rgb_arr = np.array(im.convert("RGB"))
        bg = remove_bg(im, BG_THRESH)
        bg = erode_halo(bg, rgb_arr)
        rgba = np.array(im)
        rgba[bg, 3] = 0
        frames.append(Frame(f, rgba, bg))
    return frames


def compute_global_scale(frames):
    """阶段 2：以基准帧（站立 shime1）的内容高度算全组统一缩放比。"""
    ref = next(r for r in frames if r.name == REF_FRAME)
    fg_ys = np.where(~ref.bg)[0]
    ref_h = int(fg_ys.max() - fg_ys.min() + 1)
    scale = TARGET_H / ref_h
    log(f"基准帧 {REF_FRAME} 内容高度 {ref_h}px → 统一缩放比 {scale:.5f}（目标高度 {TARGET_H}px）")
    return scale


def crop_and_scale(rgba_arr, bg, scale, gap=0, name=""):
    """裁剪前景 bbox，用「统一 scale」缩放，按 gap 垂直对齐到 128 画布。"""
    im = Image.fromarray(rgba_arr, "RGBA")
    fg = ~bg
    ys, xs = np.where(fg)
    if len(ys) == 0:
        return Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0)), None
    y0, y1, x0, x1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
    box = (x0, y0, x1 + 1, y1 + 1)
    crop = im.crop(box)
    w, h = crop.size
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    # 极端宽/高帧若超界，显式告警后等比缩回画布内，避免静默改变相对体格
    if nw > CANVAS or nh > CANVAS:
        log(f"警告：{name or 'frame'} 缩放后 {nw}x{nh} 超出 {CANVAS}px 将被等比夹紧（建议校准 FRAME_SCALE）")
    if nw > CANVAS:
        nh = max(1, round(nh * CANVAS / nw))
        nw = CANVAS
    if nh > CANVAS:
        nw = max(1, round(nw * CANVAS / nh))
        nh = CANVAS
    crop = crop.resize((nw, nh), Image.NEAREST)

    canvas = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    px = (CANVAS - nw) // 2          # 水平居中
    if gap == "top":
        py = 1                       # 顶部对齐（倒挂抓天花板）
    else:
        py = CANVAS - nh - gap       # 底部对齐并上移 gap（0=贴地）
    py = max(0, min(py, CANVAS - nh))
    canvas.paste(crop, (px, py))
    return canvas, box


def _fg_mask(arr):
    """前景掩码：alpha > 128 的像素（三处共用同一判定）。"""
    return arr[:, :, 3] > 128


def align_frames(frames, scale):
    """阶段 3：统一缩放 + 按 V_GAP 垂直对齐，返回 (帧名, RGBA 数组) 列表。"""
    aligned = []
    for frame in frames:
        gap = V_GAP.get(frame.name)
        if gap is None:
            # 未登记帧静默按贴地处理会让悬挂类帧悄悄错位（铁律 4：静默未命中已害多次）
            log(f"警告：{frame.name} 未登记 V_GAP，按贴地（gap=0）处理；"
                f"若为悬挂/悬空类帧请先在 V_GAP 登记后再出图")
            gap = 0
        eff_scale = scale * FRAME_SCALE.get(frame.name, 1.0)
        out_im, box = crop_and_scale(frame.rgba, frame.bg, eff_scale, gap=gap, name=frame.name)
        arr = np.array(out_im)
        fg = _fg_mask(arr)
        n_fg = int(fg.sum())
        ys, xs = np.where(fg)
        ow = int(xs.max() - xs.min() + 1) if n_fg else 0
        oh = int(ys.max() - ys.min() + 1) if n_fg else 0
        n_colors = len(np.unique(arr[fg][:, :3], axis=0)) if n_fg else 0
        log(f"{frame.name}: bbox={box} 输出={ow}x{oh} 前景像素={n_fg} 前景色数={n_colors}")
        aligned.append((frame.name, arr))
    return aligned


def collect_colors(aligned):
    cols = []
    for _, a in aligned:
        fg = _fg_mask(a)
        if fg.any():
            cols.append(a[fg][:, :3])
    return np.concatenate(cols)


def kmeans(colors, k):
    rng = np.random.default_rng(SEED)
    centers = colors[rng.choice(len(colors), k, replace=False)].astype(np.float32)
    for _ in range(KMEANS_ITERS):
        d = ((colors[:, None, :].astype(np.float32) - centers[None, :, :]) ** 2).sum(-1)
        labels = d.argmin(1)
        newc = np.empty_like(centers)
        for i in range(k):
            m = labels == i
            newc[i] = colors[m].mean(0) if m.any() else centers[i]
        if np.allclose(centers, newc, atol=KMEANS_ATOL):
            centers = newc
            break
        centers = newc
    return centers.round().astype(np.uint8)


def smart_palette(colors, k_total=PALETTE_K, n_color=N_COLOR, sat_thresh=SAT_THRESH):
    """饱和度感知色板：彩色像素（眼睛/鼻子）单独聚类，避免被灰色淹没。"""
    sat = colors.max(1) - colors.min(1)
    color_px = colors[sat > sat_thresh]
    gray_px = colors[sat <= sat_thresh]
    parts = []
    n_color_used = 0
    if len(color_px) >= 2:
        kc = min(n_color, len(color_px))
        parts.append(kmeans(color_px, kc))
        n_color_used = kc
    elif len(color_px) == 1:
        parts.append(color_px.reshape(1, -1))
        n_color_used = 1
    kg = k_total - n_color_used
    if kg > 0 and len(gray_px) >= kg:
        parts.append(kmeans(gray_px, kg))
    elif kg > 0 and len(gray_px) > 0:
        parts.append(gray_px)
    return np.vstack(parts)


def build_palette(aligned):
    """阶段 4：全帧统一提取 16 色板。"""
    return smart_palette(collect_colors(aligned))


def apply_palette(a, palette):
    out = a.copy()
    fg = _fg_mask(a)
    if fg.any():
        c = a[fg][:, :3].astype(np.float32)
        d = ((c[:, None, :] - palette[None, :, :].astype(np.float32)) ** 2).sum(-1)
        out[fg, :3] = palette[d.argmin(1)]
    return out


def save_frames(aligned, palette):
    """阶段 5a：色板映射后写出 output/shime*.png，返回成图列表。"""
    final = []
    for name, a in aligned:
        a2 = apply_palette(a, palette)
        out_path = os.path.join(OUT, name)
        Image.fromarray(a2, "RGBA").save(out_path)
        final.append(Image.fromarray(a2, "RGBA"))
        log(f"写出 {out_path}")
    return final


def make_sheet(images, scale=2):
    """放大贴到棋盘底拼图，供人工检查。"""
    return checkerboard_sheet(images, cell=CANVAS * scale, cols=5, gap=8, block=16, light=255, dark=220)


def main():
    os.makedirs(OUT, exist_ok=True)
    path_map = collect_source_files()
    files = sorted(path_map)
    log(f"找到 {len(files)} 帧：{files}")

    frames = strip_backgrounds(files, path_map)
    scale = compute_global_scale(frames)
    aligned = align_frames(frames, scale)

    palette = build_palette(aligned)
    log(f"\n统一 {PALETTE_K} 色板：")
    log(np.array2string(palette, separator=", "))

    final = save_frames(aligned, palette)
    sheet = make_sheet(final)
    sheet_path = os.path.join(OUT, "sheet_final.png")
    sheet.save(sheet_path)
    log(f"\n拼图：{sheet_path}")


if __name__ == "__main__":
    main()
