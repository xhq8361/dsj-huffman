
"""Huffman Studio 页面联动与完整业务流程测试。"""

from pathlib import Path

import pytest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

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


# ==================== 公共测试环境 ====================


@pytest.fixture
def messages(monkeypatch):
    """拦截消息弹窗，防止测试阻塞。"""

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
def sample_files(tmp_path):
    """创建用于页面联动测试的 TXT 和 COD 文件。"""

    source = tmp_path / "demo.txt"

    compressed = tmp_path / "demo.cod"

    source.write_bytes(TEST_DATA)

    compress_file(
        source,
        compressed,
    )

    return source, compressed


def select_page(window, index):
    """切换至指定功能页面。"""

    window.navigation.setCurrentRow(index)

    assert window.pages.currentIndex() == index

    return window.pages.widget(index)


def select_queue(page, queue_type):
    """选择指定优先队列。"""

    index = page.queue_combo.findData(
        queue_type
    )

    assert index >= 0

    page.queue_combo.setCurrentIndex(index)


def click(button):
    """模拟用户点击按钮。"""

    assert button.isEnabled()

    QTest.mouseClick(
        button,
        Qt.MouseButton.LeftButton,
    )


def wait_finished(page, wait_until):
    """等待真实后台任务完成。"""

    wait_until(
        lambda: not page.is_busy(),
        timeout_ms=15000,
    )


def assert_navigation(
    window,
    index,
    source,
    queue_type=None,
):
    """验证页面切换及输入参数。"""

    assert window.navigation.currentRow() == index

    assert window.pages.currentIndex() == index

    page = window.pages.currentWidget()

    assert Path(
        page.input_edit.text()
    ).resolve() == Path(source).resolve()

    if queue_type is not None:

        assert (
            page.queue_combo.currentData()
            == queue_type
        )

    return page


def assert_no_error(messages):
    """检查正常业务流程中不存在错误弹窗。"""

    assert not any(
        level in ("warning", "critical")
        for level, _, _ in messages
    ), messages


# ==================== 压缩页面联动 ====================


def test_encode_to_decode(
    main_window,
    sample_files,
    messages,
):
    """验证压缩页面能够跳转至解压页面。"""

    _, compressed = sample_files

    page = select_page(main_window, 0)

    page.navigate_requested.emit(
        "decode",
        str(compressed),
        "heap",
    )

    decode_page = assert_navigation(
        main_window,
        1,
        compressed,
    )

    assert decode_page.output_edit.text()

    assert Path(
        decode_page.output_edit.text()
    ).suffix.lower() == ".txt"

    assert decode_page.run_button.isEnabled()

    assert_no_error(messages)


def test_encode_to_analysis(
    main_window,
    sample_files,
    messages,
):
    """验证压缩页面能够跳转至编码分析页面。"""

    _, compressed = sample_files

    page = select_page(main_window, 0)

    page.navigate_requested.emit(
        "analysis",
        str(compressed),
        "list",
    )

    assert_navigation(
        main_window,
        2,
        compressed,
        "list",
    )

    assert_no_error(messages)


def test_encode_to_tree(
    main_window,
    sample_files,
    messages,
):
    """验证压缩页面能够跳转至哈夫曼树页面。"""

    _, compressed = sample_files

    page = select_page(main_window, 0)

    page.navigate_requested.emit(
        "tree",
        str(compressed),
        "linked",
    )

    assert_navigation(
        main_window,
        3,
        compressed,
        "linked",
    )

    assert_no_error(messages)


# ==================== 解压页面联动 ====================


def test_decode_to_encode(
    main_window,
    sample_files,
    messages,
):
    """验证解压页面能够跳转至压缩页面。"""

    source, _ = sample_files

    page = select_page(main_window, 1)

    page.navigate_requested.emit(
        "encode",
        str(source),
        "heap",
    )

    encode_page = assert_navigation(
        main_window,
        0,
        source,
        "heap",
    )

    assert encode_page.output_edit.text()

    assert Path(
        encode_page.output_edit.text()
    ).suffix.lower() == ".cod"

    assert encode_page.run_button.isEnabled()

    assert_no_error(messages)


# ==================== 分析与树页面联动 ====================


def test_analysis_to_tree(
    main_window,
    sample_files,
    messages,
):
    """验证编码分析页面向哈夫曼树页面传递参数。"""

    source, _ = sample_files

    page = select_page(main_window, 2)

    page.navigate_requested.emit(
        "tree",
        str(source),
        "list",
    )

    assert_navigation(
        main_window,
        3,
        source,
        "list",
    )

    assert_no_error(messages)


def test_tree_to_analysis(
    main_window,
    sample_files,
    messages,
):
    """验证哈夫曼树页面向编码分析页面传递参数。"""

    _, compressed = sample_files

    page = select_page(main_window, 3)

    page.navigate_requested.emit(
        "analysis",
        str(compressed),
        "linked",
    )

    assert_navigation(
        main_window,
        2,
        compressed,
        "linked",
    )

    assert_no_error(messages)


# ==================== 队列参数传递 ====================


@pytest.mark.parametrize(
    "queue_type",
    QUEUE_TYPES,
)
def test_queue_parameter_transfer(
    main_window,
    sample_files,
    messages,
    queue_type,
):
    """验证三种优先队列参数能够连续传递。"""

    _, compressed = sample_files

    encode_page = select_page(
        main_window,
        0,
    )

    encode_page.navigate_requested.emit(
        "analysis",
        str(compressed),
        queue_type,
    )

    analysis_page = assert_navigation(
        main_window,
        2,
        compressed,
        queue_type,
    )

    analysis_page.navigate_requested.emit(
        "tree",
        str(compressed),
        queue_type,
    )

    tree_page = assert_navigation(
        main_window,
        3,
        compressed,
        queue_type,
    )

    tree_page.navigate_requested.emit(
        "analysis",
        str(compressed),
        queue_type,
    )

    assert_navigation(
        main_window,
        2,
        compressed,
        queue_type,
    )

    assert_no_error(messages)


# ==================== 非法文件保护 ====================


def test_navigation_missing_file(
    main_window,
    tmp_path,
    messages,
):
    """验证不存在的文件不能被传递到其他页面。"""

    missing = tmp_path / "missing.cod"

    page = select_page(main_window, 0)

    analysis_page = main_window.pages.widget(2)

    original_input = analysis_page.input_edit.text()

    page.navigate_requested.emit(
        "analysis",
        str(missing),
        "heap",
    )

    assert main_window.navigation.currentRow() == 0

    assert main_window.pages.currentIndex() == 0

    assert (
        analysis_page.input_edit.text()
        == original_input
    )

    assert not analysis_page.is_busy()


# ==================== 后台任务跳转保护 ====================


def test_navigation_blocked_when_busy(
    main_window,
    sample_files,
    messages,
    monkeypatch,
):
    """验证后台任务执行期间禁止跨页面跳转。"""

    _, compressed = sample_files

    page = select_page(main_window, 0)

    state = {"busy": True}

    monkeypatch.setattr(
        page,
        "is_busy",
        lambda: state["busy"],
    )

    try:

        page.busy_changed.emit(True)

        assert not (
            main_window.navigation.isEnabled()
        )

        page.navigate_requested.emit(
            "analysis",
            str(compressed),
            "heap",
        )

        assert main_window.pages.currentIndex() == 0

        assert main_window.navigation.currentRow() == 0

        state["busy"] = False

        page.busy_changed.emit(False)

        assert main_window.navigation.isEnabled()

        # 任务结束后重新尝试跳转。
        page.navigate_requested.emit(
            "analysis",
            str(compressed),
            "heap",
        )

        assert_navigation(
            main_window,
            2,
            compressed,
            "heap",
        )

    finally:

        state["busy"] = False

        page.busy_changed.emit(False)


# ==================== 完整业务流程 ====================


def test_complete_workflow(
    main_window,
    tmp_path,
    wait_until,
    messages,
):
    """测试从压缩到解压的完整跨页面业务流程。"""

    source = tmp_path / "source.txt"

    compressed = tmp_path / "source.cod"

    restored = tmp_path / "restored.txt"

    source.write_bytes(TEST_DATA)

    queue_type = "linked"

    # ---------- 1. 文件压缩 ----------

    encode_page = select_page(
        main_window,
        0,
    )

    encode_page.input_edit.setText(
        str(source)
    )

    encode_page.output_edit.setText(
        str(compressed)
    )

    select_queue(
        encode_page,
        queue_type,
    )

    click(encode_page.run_button)

    wait_finished(
        encode_page,
        wait_until,
    )

    assert compressed.is_file()

    assert compressed.read_bytes().startswith(
        b"HUF1"
    )

    assert encode_page.progress_bar.value() == 100

    assert_no_error(messages)

    # ---------- 2. 跳转至编码分析 ----------

    click(encode_page.quick_analysis_button)

    analysis_page = assert_navigation(
        main_window,
        2,
        compressed,
        queue_type,
    )

    click(analysis_page.run_button)

    wait_finished(
        analysis_page,
        wait_until,
    )

    assert analysis_page.table.rowCount() == 4

    actual_codes = {}

    for row in range(
        analysis_page.table.rowCount()
    ):

        symbol = analysis_page.table.item(
            row, 1
        ).text()

        code = analysis_page.table.item(
            row, 4
        ).text()

        actual_codes[ord(symbol)] = code

    assert actual_codes == EXPECTED_CODES

    assert_no_error(messages)

    # ---------- 3. 跳转至哈夫曼树 ----------

    click(analysis_page.open_tree_button)

    tree_page = assert_navigation(
        main_window,
        3,
        compressed,
        queue_type,
    )

    click(tree_page.run_button)

    wait_finished(
        tree_page,
        wait_until,
    )

    assert tree_page.root is not None

    assert tree_page.root.freq == 9

    assert len(tree_page.node_items) == 7

    assert len(tree_page.edge_items) == 6

    assert build_codes(
        tree_page.root
    ) == EXPECTED_CODES

    assert_no_error(messages)

    # ---------- 4. 返回压缩页面并跳转解压 ----------

    select_page(
        main_window,
        0,
    )

    click(encode_page.quick_codec_button)

    decode_page = assert_navigation(
        main_window,
        1,
        compressed,
    )

    decode_page.output_edit.setText(
        str(restored)
    )

    click(decode_page.run_button)

    wait_finished(
        decode_page,
        wait_until,
    )

    assert restored.is_file()

    assert restored.read_bytes() == TEST_DATA

    assert source.read_bytes() == restored.read_bytes()

    assert decode_page.progress_bar.value() == 100

    assert_no_error(messages)

    # ---------- 5. 性能实验 ----------

    benchmark_page = select_page(
        main_window,
        4,
    )

    mode_index = benchmark_page.mode_combo.findData(
        "file"
    )

    assert mode_index >= 0

    benchmark_page.mode_combo.setCurrentIndex(
        mode_index
    )

    benchmark_page.file_edit.setText(
        str(restored)
    )

    benchmark_page.repeat_spin.setValue(3)

    click(benchmark_page.run_button)

    wait_finished(
        benchmark_page,
        wait_until,
    )

    assert len(benchmark_page.results) == 3

    assert benchmark_page.table.rowCount() == 3

    assert all(
        result.symbol_count == 4
        for result in benchmark_page.results
    )

    assert (
        benchmark_page.stat_labels["integrity"].text()
        == "通过"
    )

    assert benchmark_page.progress_bar.value() == 100

    # ---------- 6. 最终状态检查 ----------

    assert_no_error(messages)

    assert main_window.navigation.isEnabled()

    assert not any(
        page.is_busy()
        for page in main_window.task_pages
    )

    assert not list(
        tmp_path.glob(".huffman-*")
    )
