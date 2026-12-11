
"""哈夫曼树页面 GUI 自动化测试。"""

import pytest

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest

from PySide6.QtWidgets import (
    QMessageBox,
    QFileDialog,
)

from huffman import build_codes
from services.codec_service import compress_file


QUEUE_TYPES = ("heap", "list", "linked")

TEST_DATA = b"AAAAABBCD"

EXPECTED_CODES = {
    ord("A"): "1",
    ord("B"): "00",
    ord("C"): "010",
    ord("D"): "011",
}


# ==================== 公共测试工具 ====================


@pytest.fixture
def messages(monkeypatch):
    """拦截消息弹窗。"""

    records = []

    def make_handler(level):

        def handler(parent, title, message, *args, **kwargs):

            records.append(
                (level, str(title), str(message))
            )

            return QMessageBox.StandardButton.Ok

        return handler

    for level in (
        "information",
        "warning",
        "critical",
    ):

        monkeypatch.setattr(
            QMessageBox,
            level,
            make_handler(level),
        )

    return records


@pytest.fixture
def tree_page(main_window, qapp):
    """切换至哈夫曼树页面。"""

    main_window.navigation.setCurrentRow(3)

    qapp.processEvents()

    return main_window.pages.widget(3)


def run_tree(
    page,
    source,
    wait_until,
    queue_type="heap",
):
    """启动真实的哈夫曼树构建任务。"""

    page.input_edit.setText(str(source))

    index = page.queue_combo.findData(queue_type)

    assert index >= 0

    page.queue_combo.setCurrentIndex(index)

    assert page.run_button.isEnabled()

    QTest.mouseClick(
        page.run_button,
        Qt.MouseButton.LeftButton,
    )

    wait_until(
        lambda: not page.is_busy(),
        timeout_ms=15000,
    )


def create_text(tmp_path):
    """创建经典哈夫曼树示例。"""

    source = tmp_path / "demo.txt"

    source.write_bytes(TEST_DATA)

    return source


def assert_no_error(messages):
    """确保任务未产生错误弹窗。"""

    assert not any(
        level in ("warning", "critical")
        for level, _, _ in messages
    ), messages


def count_nodes(root):
    """递归统计树节点数。"""

    if root is None:
        return 0

    return (
        1
        + count_nodes(root.left)
        + count_nodes(root.right)
    )


def count_leaves(root):
    """递归统计叶子节点数。"""

    if root is None:
        return 0

    if root.is_leaf:
        return 1

    return (
        count_leaves(root.left)
        + count_leaves(root.right)
    )


def tree_height(root):
    """计算以边为单位的树高。"""

    if root is None:
        return -1

    return 1 + max(
        tree_height(root.left),
        tree_height(root.right),
    )


def weighted_path_length(root, depth=0):
    """递归计算哈夫曼树 WPL。"""

    if root is None:
        return 0

    if root.is_leaf:
        return root.freq * depth

    return (
        weighted_path_length(
            root.left,
            depth + 1,
        )
        + weighted_path_length(
            root.right,
            depth + 1,
        )
    )


# ==================== 初始状态 ====================


def test_tree_initial_state(tree_page):
    """验证哈夫曼树页面初始状态。"""

    page = tree_page

    assert not page.is_busy()

    assert page.root is None

    assert not page.input_edit.text()

    assert not page.export_button.isEnabled()

    assert not page.fullscreen_button.isEnabled()


# ==================== 三种队列建树 ====================


@pytest.mark.parametrize(
    "queue_type",
    QUEUE_TYPES,
)
def test_tree_queue_types(
    tree_page,
    main_window,
    tmp_path,
    wait_until,
    messages,
    queue_type,
):
    """验证三种优先队列构建正确的哈夫曼树。"""

    source = create_text(tmp_path)

    page = tree_page

    run_tree(
        page,
        source,
        wait_until,
        queue_type,
    )

    assert_no_error(messages)

    assert page.root is not None

    assert page.root.freq == 9

    assert build_codes(
        page.root
    ) == EXPECTED_CODES

    assert page.scene.items()

    assert page.export_button.isEnabled()

    assert page.fullscreen_button.isEnabled()

    assert main_window.navigation.isEnabled()

    assert not page.is_busy()


# ==================== TXT / COD 一致性 ====================


def test_tree_txt_cod_consistency(
    tree_page,
    tmp_path,
    wait_until,
    messages,
):
    """验证从 TXT 和 COD 构建的树完全一致。"""

    source = create_text(tmp_path)

    compressed = tmp_path / "demo.cod"

    compress_file(source, compressed)

    page = tree_page

    run_tree(
        page,
        source,
        wait_until,
    )

    txt_root = page.root

    assert txt_root is not None

    run_tree(
        page,
        compressed,
        wait_until,
    )

    cod_root = page.root

    assert cod_root is not None

    assert txt_root == cod_root

    assert_no_error(messages)


# ==================== 单符号树 ====================


def test_tree_single_symbol(
    tree_page,
    tmp_path,
    wait_until,
    messages,
):
    """验证单个符号构成的特殊哈夫曼树。"""

    source = tmp_path / "single.txt"

    source.write_bytes(b"A" * 100)

    page = tree_page

    run_tree(
        page,
        source,
        wait_until,
    )

    assert_no_error(messages)

    assert page.root is not None

    assert page.root.is_leaf

    assert page.root.freq == 100

    assert page.root.symbol == ord("A")

    assert count_nodes(page.root) == 1

    assert tree_height(page.root) == 0

    assert weighted_path_length(page.root) == 0

    assert build_codes(page.root) == {
        ord("A"): "0",
    }


# ==================== 树结构统计 ====================


def test_tree_node_statistics(
    tree_page,
    tmp_path,
    wait_until,
    messages,
):
    """验证树的节点数量、树高及 WPL。"""

    source = create_text(tmp_path)

    page = tree_page

    run_tree(
        page,
        source,
        wait_until,
    )

    assert_no_error(messages)

    root = page.root

    assert root is not None

    assert count_nodes(root) == 7

    assert count_leaves(root) == 4

    assert tree_height(root) == 3

    assert weighted_path_length(root) == 15

    # 检查页面是否为每个节点建立图形对象。
    assert len(page.node_items) == 7

    # 七个节点构成六条边。
    assert len(page.edge_items) == 6


# ==================== 缩放操作 ====================


def test_tree_zoom(
    tree_page,
    tmp_path,
    wait_until,
    messages,
):
    """验证树视图缩放及适应窗口功能。"""

    source = create_text(tmp_path)

    page = tree_page

    run_tree(
        page,
        source,
        wait_until,
    )

    assert_no_error(messages)

    view = page.view

    view.reset_zoom()

    initial_scale = view.transform().m11()

    assert initial_scale == pytest.approx(1.0)

    view.scale(1.5, 1.5)

    zoomed_scale = view.transform().m11()

    assert zoomed_scale == pytest.approx(
        initial_scale * 1.5
    )

    view.reset_zoom()

    assert view.transform().m11() == pytest.approx(
        initial_scale
    )

    view.fit_tree()

    assert view.transform().m11() > 0


# ==================== PNG 导出 ====================


def test_tree_export_png(
    tree_page,
    tmp_path,
    wait_until,
    messages,
    monkeypatch,
):
    """验证哈夫曼树能够导出为有效 PNG 图片。"""

    source = create_text(tmp_path)
    target = tmp_path / "tree.png"

    page = tree_page

    run_tree(
        page,
        source,
        wait_until,
    )

    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (
            str(target),
            "PNG 图片 (*.png)",
        ),
    )

    assert page.export_button.isEnabled()

    QTest.mouseClick(
        page.export_button,
        Qt.MouseButton.LeftButton,
    )

    wait_until(target.is_file)

    assert target.stat().st_size > 8

    # 验证 PNG 文件签名。
    assert target.read_bytes().startswith(
        b"\x89PNG\r\n\x1a\n"
    )

    # 使用 Qt 实际解码图片。
    image = QImage(str(target))

    assert not image.isNull()

    assert image.width() > 0

    assert image.height() > 0

    assert_no_error(messages)
