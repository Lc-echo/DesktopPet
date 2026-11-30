# 核对 actions.xml 与 behaviors.xml 的接线一致性
from pathlib import Path
import re, sys

base = Path(__file__).resolve().parent.parent / "tools" / "runner" / "conf"
act_txt = (base / "actions.xml").read_text(encoding="utf-8")
beh_txt = (base / "behaviors.xml").read_text(encoding="utf-8")

# actions.xml 里定义的 Action 名
defined = set(re.findall(r'<Action\s+Name="([^"]+)"', act_txt))
# actions.xml 内部 ActionReference 引用的动作名
ref_in_act = set(re.findall(r'<ActionReference\s+Name="([^"]+)"', act_txt))
# behaviors.xml 里的 Behavior 名（行为名需能在 actions 找到同名 Action）
behaviors = set(re.findall(r'<Behavior\s+Name="([^"]+)"', beh_txt))
# behaviors.xml 里 BehaviorReference 引用的行为名
beh_ref = set(re.findall(r'<BehaviorReference\s+Name="([^"]+)"', beh_txt))

print("=== 动作(Action)定义数:", len(defined))
print("=== 行为(Behavior)数:", len(behaviors))

print("\n[A] 行为引用了但 actions 没定义的动作 (悬空，会导致行为失败回退):")
for n in sorted(behaviors - defined):
    print("   ", n)
if not (behaviors - defined):
    print("    无")

print("\n[B] actions 定义了但没有任何 Behavior 使用的孤儿动作 (仅内部子动作除外):")
orphan = sorted(defined - behaviors)
for n in orphan:
    used = n in ref_in_act
    print(f"     {n}  {'(被内部 ActionReference 复用)' if used else '(完全未使用)'}")

print("\n[C] actions 内部 ActionReference 指向不存在的动作:")
for n in sorted(ref_in_act - defined):
    print("   ", n)
if not (ref_in_act - defined):
    print("    无")

print("\n[D] behaviors 内部 BehaviorReference 指向不存在的行为:")
for n in sorted(beh_ref - behaviors):
    print("   ", n)
if not (beh_ref - behaviors):
    print("    无")
