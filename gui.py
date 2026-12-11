
"""Huffman Studio 图形界面启动入口。"""

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow
from ui.styles import DARK_STYLE


def main() -> int:
    """初始化应用程序并启动 Qt 事件循环。"""
    app = QApplication(sys.argv)

    # 应用程序基本信息
    app.setApplicationName("Huffman Studio")
    app.setApplicationVersion("1.1.0")

    # 全局界面样式
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_STYLE)

    # 加载应用程序图标
    icon_path = (
        Path(__file__).resolve().parent
        / "assets"
        / "huffman.ico"
    )

    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    # 创建并显示主窗口
    window = MainWindow()
    window.show()

    # 启动 Qt 事件循环
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
