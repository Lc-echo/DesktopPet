"""验证本次修复：先做方向表达式的确定性逻辑校验，再对轨迹 CSV 做速度/方向/出屏分析。

静态部分复刻 actions.xml 里的新表达式（环境取本机 generic 逻辑值），
遍历全部锚点位置与随机样本，断言目标严格落在指定方向且不越界。
"""
import sys

# 本机 generic 环境（逻辑坐标）
WA_LEFT, WA_RIGHT = 0, 1707
LO, HI = WA_LEFT + 64, WA_RIGHT - 64  # 64, 1643


def left_target(anchor_x: int, r: float) -> int:
    # WalkLeftAndSit: max(64, min(1643, min(100+rand*300, anchor-40)))
    return max(LO, min(HI, min(WA_LEFT + 100 + r * 300, anchor_x - 40)))


def right_target(anchor_x: int, r: float) -> int:
    # WalkRightAndSit: min(1643, max(64, max(1607-rand*300, anchor+40)))
    return min(HI, max(LO, max(WA_RIGHT - 100 - r * 300, anchor_x + 40)))


def static_check() -> None:
    rng = [i / 997 for i in range(1000)]  # 固定、覆盖[0,1)的伪随机序列
    bad = []
    for anchor in range(LO, HI + 1):
        for r in rng:
            lt = left_target(anchor, r)
            rt = right_target(anchor, r)
            # 边界内
            if not (LO <= lt <= HI and LO <= rt <= HI):
                bad.append(("bounds", anchor, r, lt, rt))
            # 左目标不得在锚点右侧（最左时允许 == 锚点）
            if lt > anchor:
                bad.append(("left-dir", anchor, r, lt))
            # 右目标不得在锚点左侧（最右时允许 == 锚点）
            if rt < anchor:
                bad.append(("right-dir", anchor, r, rt))
    if bad:
        print("STATIC FAIL:", bad[:5])
        raise SystemExit(1)
    print(f"STATIC OK: 锚点 {LO}..{HI} × {len(rng)} 随机样本，方向全部正确且不越界")

    # 关键回归点：猫在右侧 1511 时，右目标必须仍在右侧（修复前会落到 1348 向左）
    rt = right_target(1511, 0.863)  # 1607-0.863*300 ≈ 1348，正是 track5 的反向场景
    print(f"  回归点 anchor=1511 右目标={rt}（修复前为 1348 向左，现须 >=1511）")
    assert rt >= 1511


def analyze_track(csv_path: str) -> None:
    """分析 DPI-aware 轨迹：分段、速度(逻辑px/s)、方向、底边越界。"""
    rows = []
    with open(csv_path, encoding="utf-8") as fh:
        header = fh.readline()
        for line in fh:
            p = line.strip().split(",")
            if len(p) >= 6 and p[1] != "NA":
                t = float(p[0])
                l, top, r, b = (int(x) for x in p[2:6])
                rows.append((t, (l + r) / 2.0, (top + b) / 2.0))  # 物理窗口中心
    if len(rows) < 3:
        print("TRACK: 数据不足")
        return

    # 物理→逻辑（DPI 1.5）；锚点 = 窗口中心（128 窗，锚点偏移 64 即中心）
    pts = [(t, x / 1.5, y / 1.5) for t, x, y in rows]
    max_y = max(y for _, _, y in pts)
    print(f"TRACK: 样本 {len(pts)}，窗口中心逻辑 y 峰值={max_y:.0f}（screen.bottom=1067，锚点峰值约 +64）")

    # 找连续水平移动段：相邻采样 x 速度
    segs, cur = [], []
    for i in range(1, len(pts)):
        dt = pts[i][0] - pts[i - 1][0]
        dx = pts[i][1] - pts[i - 1][1]
        if dt > 0 and abs(dx) > 0.3:
            cur.append((dt, dx))
        else:
            if cur:
                segs.append(cur)
                cur = []
    if cur:
        segs.append(cur)

    print(f"移动段数: {len(segs)}")
    for s in segs:
        T = sum(d for d, _ in s)
        D = sum(x for _, x in s)
        if T >= 0.4:
            v = D / T
            print(f"  方向={'右' if D > 0 else '左'} 位移={D:6.1f} 时长={T:4.1f}s 速度={v:6.1f} 逻辑px/s")


if __name__ == "__main__":
    static_check()
    if len(sys.argv) > 1:
        analyze_track(sys.argv[1])
