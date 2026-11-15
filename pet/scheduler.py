"""空闲调度器 v1：加权池 + 防重复（设计 §4.2 的 M1 子集）。

迭代 16/17 轮采纳项：防重复（最近 N 个不重复抽中）+ 变量时长（每动作随机时长区间）。
情境感知加权（时段/道具/情绪因子）在 M3 升级为 v2——本类预留 factor 接口。

契约：调度器只管理"自主行为"（managed 集合内且贴地）；用户动作（drag/land/fall）
不受其管理；动作过期 → end_action → 下一 tick 抽签（idle 条目本身提供静止感，不做暂停）。
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime

from pet.actions import Priority


@dataclass(frozen=True)
class PoolEntry:
    weight: float
    min_ms: int
    max_ms: int


#: 自主池（R20 扩充：旧资产富动作入池；walk 往返由 post_physics 转身保证安全）。
DEFAULT_POOL: dict[str, PoolEntry] = {
    "idle": PoolEntry(weight=0.22, min_ms=1500, max_ms=4000),
    "walk": PoolEntry(weight=0.22, min_ms=2000, max_ms=6000),
    "sit": PoolEntry(weight=0.12, min_ms=3000, max_ms=9000),
    "loaf": PoolEntry(weight=0.10, min_ms=3000, max_ms=8000),
    "sneak": PoolEntry(weight=0.10, min_ms=1500, max_ms=3500),
    "look_around": PoolEntry(weight=0.09, min_ms=1500, max_ms=3000),
    "sit_look": PoolEntry(weight=0.09, min_ms=2000, max_ms=4000),
    "tail_sway": PoolEntry(weight=0.08, min_ms=1200, max_ms=2400),
    "groom": PoolEntry(weight=0.08, min_ms=1400, max_ms=2600),
}
#: 防重复窗口
HISTORY_LEN = 3

#: 时段节律（R26，设计 §4.3：猫是晨昏动物 crepuscular）
#: hour → {动作名: 倍率}；未列出的动作倍率 1.0
_TIME_TABLE: dict[int, dict[str, float]] = {}
for _h in (6, 7):          # 晨峰
    _TIME_TABLE[_h] = {"walk": 1.5, "sneak": 1.5, "loaf": 0.7, "idle": 0.8}
for _h in (17, 18):        # 昏峰
    _TIME_TABLE[_h] = {"walk": 1.5, "sneak": 1.5, "loaf": 0.7, "idle": 0.8}
for _h in (13, 14):        # 午后晒太阳
    _TIME_TABLE[_h] = {"loaf": 1.4, "idle": 1.2, "walk": 0.7, "sneak": 0.7}
for _h in range(0, 6):     # 深夜
    _TIME_TABLE[_h] = {"walk": 0.5, "sneak": 0.5, "loaf": 1.4, "sit": 1.2}


def time_factor(action_id: str, hour: int | None = None) -> float:
    """时段情境因子：晨昏峰玩耍↑、午后懒↑、深夜静↑（设计 §4.3）。"""
    if hour is None:
        hour = datetime.now().hour
    return _TIME_TABLE.get(hour, {}).get(action_id, 1.0)


class IdleScheduler:
    def __init__(self, pool: dict[str, PoolEntry] | None = None,
                 rng: random.Random | None = None) -> None:
        self.pool = dict(pool or DEFAULT_POOL)
        self.rng = rng or random.Random()
        self._history: list[str] = []
        self._current: str | None = None
        self._remaining_ms = 0
        self._context_fn = None  # 情境因子（R26）

    # -- 抽签 ----------------------------------------------------------------

    def pick(self) -> str:
        """加权随机（含情境因子）+ 防重复。

        保证：不与**最近一次**动作相同（恒成立）。
        首选：避开最近 HISTORY_LEN 个历史；当池内所有动作都在历史中
        （池大小 ≤ 历史窗口时数学上必然发生），回退为只排除最近一个。
        （"最近 3 个永不重复"在 3 动作池不可满足——r7 测试抓出，见打磨日志。）
        """
        ids = list(self.pool)
        weights = self._weighted(ids)
        candidates = [(i, w) for i, w in zip(ids, weights) if i not in self._history]
        if not candidates:
            last = self._history[-1] if self._history else None
            candidates = [(i, w) for i, w in zip(ids, weights) if i != last]
        if not candidates:  # 池只有 1 个动作
            return ids[0]
        c_ids = [c[0] for c in candidates]
        c_w = [c[1] for c in candidates]
        return self.rng.choices(c_ids, weights=c_w, k=1)[0]

    def note(self, action_id: str) -> None:
        """记录选择并武装时长定时器。池外动作（如激光追逐的 walk）用默认时长。"""
        self._history.append(action_id)
        del self._history[:-HISTORY_LEN]
        self._current = action_id
        entry = self.pool.get(action_id)
        if entry is None:
            entry = PoolEntry(weight=1.0, min_ms=2000, max_ms=4000)
        self._remaining_ms = self.rng.randint(entry.min_ms, entry.max_ms)

    def managed(self, action_id: str | None) -> bool:
        return action_id is not None and action_id == self._current

    def expired(self) -> bool:
        return self._current is not None and self._remaining_ms <= 0

    def tick(self, dt_ms: int) -> None:
        if self._current is not None:
            self._remaining_ms -= dt_ms

    def clear(self) -> None:
        """外部动作接管（打断托管动作）时调用，防 expired 误杀。"""
        self._current = None
        self._remaining_ms = 0

    # -- v2：情境因子（R26 时段节律；情绪/道具因子 R30 接同一接口） ----------

    def set_context_factor(self, factor_fn) -> None:  # noqa: ANN001
        """factor_fn(action_id) -> float ≥0，乘到 weight 上（时段/情绪/道具共用）。"""
        self._context_fn = factor_fn

    def _weighted(self, ids: list[str]) -> list[float]:
        fn = self._context_fn
        if fn is None:
            return [self.pool[i].weight for i in ids]
        return [max(self.pool[i].weight * max(fn(i), 0.0), 1e-4) for i in ids]
