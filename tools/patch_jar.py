"""Replace patched .class entries inside DesktopPet.jar without touching anything else.

Usage: python tools/patch_jar.py
Reads the freshly compiled classes from patched_src and rewrites the jar in place
(via a temp file), preserving every other entry's bytes and compression.
"""
import os
import shutil
import zipfile

RUNNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runner")
JAR = os.path.join(RUNNER, "DesktopPet.jar")
TMP = JAR + ".tmp"

REPLACEMENTS = {
    "com/group_finity/mascot/action/Dragged.class": os.path.join(RUNNER, "patched_src", "Dragged.class"),
    "com/group_finity/mascot/action/Fall.class": os.path.join(RUNNER, "patched_src", "Fall.class"),
}


def main() -> None:
    for src in REPLACEMENTS.values():
        if not os.path.exists(src):
            raise SystemExit(f"missing compiled class: {src}")

    replaced = set()
    with zipfile.ZipFile(JAR, "r") as zin, zipfile.ZipFile(TMP, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename in REPLACEMENTS:
                with open(REPLACEMENTS[item.filename], "rb") as fh:
                    data = fh.read()
                replaced.add(item.filename)
            # Preserve the original entry metadata; only the bytes change.
            zout.writestr(item, data)

    missing = set(REPLACEMENTS) - replaced
    if missing:
        os.remove(TMP)
        raise SystemExit(f"entries not found in jar: {missing}")

    shutil.move(TMP, JAR)
    for name in REPLACEMENTS:
        print("replaced:", name)


if __name__ == "__main__":
    main()
