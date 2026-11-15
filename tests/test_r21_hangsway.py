"""第21轮验证：倒挂摆动帧序（23↔24↔25↔24，端点停顿）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.assets import load_library


def main() -> int:
    seq = load_library().action_frames("hang")
    names = [f.name for f in seq]
    holds = [f.hold_ms for f in seq]
    print(f"hang 帧序: {names}，停留: {holds}")
    assert names == ["shime23", "shime24", "shime25", "shime24"]
    assert holds == [700, 260, 700, 260]
    print("ROUND21 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
