"""入口：python -m pet.main 跑起一只猫。Ctrl+C 或托盘退出（R8 加托盘）。"""
from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from pet.app import PetApp


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
