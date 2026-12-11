
"""GUI 自动化测试公共环境。"""

import os
from time import monotonic

# 使用离屏模式运行 GUI 测试。
# 必须在导入 PySide6 之前设置。
os.environ.setdefault(
    "QT_QPA_PLATFORM",
    "offscreen",
)

import pytest

from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
)

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


# ==================== Qt 应用环境 ====================


@pytest.fixture(scope="session")
def qapp():
    """为整个测试会话创建唯一的 QApplication。"""

    app = QApplication.instance()

    if app is None:
        app = QApplication([])

    app.setStyle("Fusion")

    app.setQuitOnLastWindowClosed(False)

    yield app

    app.processEvents()


# ==================== 异步任务等待 ====================


@pytest.fixture
def wait_until(qapp):
    """等待指定条件成立，同时处理 Qt 事件。"""

    def wait(
        predicate,
        timeout_ms=5000,
        interval_ms=10,
    ):
        deadline = monotonic() + timeout_ms / 1000

        while True:

            qapp.processEvents()

            if predicate():
                return

            if monotonic() >= deadline:
                pytest.fail(
                    f"等待条件超时：{timeout_ms} ms"
                )

            QTest.qWait(interval_ms)

    return wait


# ==================== 主窗口测试环境 ====================


@pytest.fixture
def main_window(qapp):
    """创建独立的 Huffman Studio 主窗口。"""

    from ui.main_window import MainWindow

    window = MainWindow()

    window.resize(1200, 800)
    window.show()

    qapp.processEvents()

    try:

        yield window

    finally:

        # 后续 GUI 测试可能会使用后台线程。
        # 关闭窗口之前先等待线程结束。
        for page in window.task_pages:

            worker = getattr(
                page,
                "worker",
                None,
            )

            if worker is not None:
                worker.wait()

        qapp.processEvents()

        window.close()
        window.deleteLater()

        QCoreApplication.sendPostedEvents(
            None,
            QEvent.Type.DeferredDelete,
        )

        qapp.processEvents()
