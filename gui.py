
"""Huffman Studio 图形界面启动入口。"""

import sys

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow
from ui.styles import DARK_STYLE


def main() -> int:
    """初始化应用程序并启动 Qt 事件循环。"""
    app = QApplication(sys.argv)

    app.setApplicationName("Huffman Studio")
    app.setApplicationVersion("1.0")
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_STYLE)

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
