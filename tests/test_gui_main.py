
"""Huffman Studio 主窗口自动化测试。"""

import pytest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from ui.codec_page import CodecPage
from ui.analysis_page import AnalysisPage
from ui.tree_page import TreePage
from ui.benchmark_page import BenchmarkPage


# ==================== 主窗口初始化 ====================


def test_main_window_initialization(main_window):
    """验证主窗口及导航组件正常初始化。"""

    assert main_window.isVisible()

    assert main_window.navigation.count() == 6

    assert main_window.pages.count() == 6

    assert main_window.navigation.currentRow() == 0

    assert main_window.pages.currentIndex() == 0


# ==================== 页面类型检查 ====================


def test_page_instances(main_window):
    """验证六个功能页面均已正确创建。"""

    pages = main_window.pages

    assert isinstance(
        pages.widget(0),
        CodecPage,
    )

    assert isinstance(
        pages.widget(1),
        CodecPage,
    )

    assert isinstance(
        pages.widget(2),
        AnalysisPage,
    )

    assert isinstance(
        pages.widget(3),
        TreePage,
    )

    assert isinstance(
        pages.widget(4),
        BenchmarkPage,
    )

    assert isinstance(
        pages.widget(5),
        QWidget,
    )

    assert pages.widget(0) is not pages.widget(1)


# ==================== 导航交互测试 ====================


@pytest.mark.parametrize(
    "index",
    range(6),
    ids=[
        "compress",
        "decompress",
        "analysis",
        "tree",
        "benchmark",
        "about",
    ],
)
def test_navigation_click(
    main_window,
    wait_until,
    index,
):
    """模拟用户点击导航项，验证页面正确切换。"""

    navigation = main_window.navigation

    pages = main_window.pages

    # 先切换至其他页面，
    # 确保本次点击实际触发页面切换。
    navigation.setCurrentRow(
        (index + 1) % 6
    )

    item = navigation.item(index)

    assert item is not None

    navigation.scrollToItem(item)

    rect = navigation.visualItemRect(item)

    assert rect.isValid()

    QTest.mouseClick(
        navigation.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        rect.center(),
    )

    wait_until(
        lambda: pages.currentIndex() == index
    )

    assert navigation.currentRow() == index

    assert (
        pages.currentWidget()
        is pages.widget(index)
    )


# ==================== 初始任务状态 ====================


def test_initial_idle_state(main_window):
    """验证程序启动后不存在后台任务。"""

    assert len(main_window.task_pages) == 5

    assert not any(
        page.is_busy()
        for page in main_window.task_pages
    )

    assert main_window.navigation.isEnabled()


# ==================== 任务期间导航保护 ====================


def test_busy_navigation_lock(
    main_window,
    monkeypatch,
    wait_until,
):
    """模拟任务状态变化，验证导航锁定与恢复。"""

    page = main_window.task_pages[0]

    state = {"busy": False}

    monkeypatch.setattr(
        page,
        "is_busy",
        lambda: state["busy"],
    )

    try:

        # 模拟后台任务开始。
        state["busy"] = True

        page.busy_changed.emit(True)

        wait_until(
            lambda: not (
                main_window.navigation.isEnabled()
            )
        )

        assert not (
            main_window.navigation.isEnabled()
        )

        # 模拟后台任务结束。
        state["busy"] = False

        page.busy_changed.emit(False)

        wait_until(
            lambda: (
                main_window.navigation.isEnabled()
            )
        )

        assert (
            main_window.navigation.isEnabled()
        )

    finally:

        state["busy"] = False

        page.busy_changed.emit(False)
