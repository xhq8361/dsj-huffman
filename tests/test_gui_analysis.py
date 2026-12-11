
"""编码分析页面 GUI 自动化测试。"""

import csv

import pytest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QMessageBox,
    QFileDialog,
)

from services.codec_service import compress_file


QUEUE_TYPES = ("heap", "list", "linked")

TEST_DATA = b"AAAAABBCD"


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

    for level in ("information", "warning", "critical"):

        monkeypatch.setattr(
            QMessageBox,
            level,
            make_handler(level),
        )

    return records


@pytest.fixture
def analysis_page(main_window, qapp):
    """切换至编码分析页面。"""

    main_window.navigation.setCurrentRow(2)

    qapp.processEvents()

    return main_window.pages.widget(2)


def run_analysis(
    page,
    source,
    wait_until,
    queue_type="heap",
):
    """执行真实 GUI 编码分析任务。"""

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


def table_records(page):
    """读取编码分析表格中的全部数据。"""

    records = []

    for row in range(page.table.rowCount()):

        values = []

        for column in range(page.table.columnCount()):

            item = page.table.item(row, column)

            assert item is not None

            values.append(item.text())

        records.append(tuple(values))

    return sorted(records)


def assert_no_error(messages):
    """检查是否产生错误弹窗。"""

    assert not any(
        level in ("warning", "critical")
        for level, _, _ in messages
    ), messages


# ==================== 初始界面测试 ====================


def test_analysis_initial_state(analysis_page):
    """验证编码分析页面初始状态。"""

    page = analysis_page

    assert not page.is_busy()

    assert not page.input_edit.text()

    assert page.table.rowCount() == 0

    assert page.table.columnCount() == 6

    assert page.progress_bar.value() == 0

    assert not page.export_button.isEnabled()


# ==================== 三种队列分析 ====================


@pytest.mark.parametrize(
    "queue_type",
    QUEUE_TYPES,
)
def test_analysis_queue_types(
    analysis_page,
    main_window,
    tmp_path,
    wait_until,
    messages,
    queue_type,
):
    """验证三种优先队列生成正确编码表。"""

    source = tmp_path / "demo.txt"

    source.write_bytes(TEST_DATA)

    page = analysis_page

    run_analysis(
        page,
        source,
        wait_until,
        queue_type,
    )

    assert_no_error(messages)

    assert page.table.rowCount() == 4

    assert page.progress_bar.value() == 100

    assert page.export_button.isEnabled()

    assert main_window.navigation.isEnabled()

    expected = {
        "A": (5, "1"),
        "B": (2, "00"),
        "C": (1, "010"),
        "D": (1, "011"),
    }

    actual = {}

    for row in range(page.table.rowCount()):

        symbol = page.table.item(row, 1).text()

        frequency = int(
            page.table.item(row, 2)
            .text()
            .replace(",", "")
        )

        code = page.table.item(row, 4).text()

        length = int(
            page.table.item(row, 5).text()
        )

        assert length == len(code)

        actual[symbol] = (frequency, code)

    assert actual == expected

    # 验证编码表对应的加权编码长度。
    weighted_length = sum(
        frequency * len(code)
        for frequency, code in actual.values()
    )

    assert weighted_length == 15


# ==================== TXT / COD 一致性 ====================


def test_analysis_txt_cod_consistency(
    analysis_page,
    tmp_path,
    wait_until,
    messages,
):
    """验证 TXT 与 COD 得到相同的编码分析结果。"""

    source = tmp_path / "demo.txt"
    compressed = tmp_path / "demo.cod"

    source.write_bytes(TEST_DATA)

    compress_file(source, compressed)

    page = analysis_page

    run_analysis(
        page,
        source,
        wait_until,
    )

    txt_records = table_records(page)

    assert len(txt_records) == 4

    run_analysis(
        page,
        compressed,
        wait_until,
    )

    cod_records = table_records(page)

    assert cod_records == txt_records

    assert_no_error(messages)


# ==================== 边界条件 ====================


def test_analysis_empty_file(
    analysis_page,
    tmp_path,
    wait_until,
    messages,
):
    """验证空文本能够被正常分析。"""

    source = tmp_path / "empty.txt"

    source.write_bytes(b"")

    page = analysis_page

    run_analysis(
        page,
        source,
        wait_until,
    )

    assert_no_error(messages)

    assert page.table.rowCount() == 0

    assert page.progress_bar.value() == 100

    assert not page.is_busy()


def test_analysis_single_symbol(
    analysis_page,
    tmp_path,
    wait_until,
    messages,
):
    """验证单符号文件的特殊编码规则。"""

    source = tmp_path / "single.txt"

    source.write_bytes(b"A" * 100)

    page = analysis_page

    run_analysis(
        page,
        source,
        wait_until,
    )

    assert_no_error(messages)

    assert page.table.rowCount() == 1

    assert page.table.item(0, 1).text() == "A"

    assert int(
        page.table.item(0, 2).text()
    ) == 100

    assert page.table.item(0, 4).text() == "0"

    assert int(
        page.table.item(0, 5).text()
    ) == 1


# ==================== 异常处理 ====================


def test_analysis_invalid_file(
    analysis_page,
    main_window,
    tmp_path,
    wait_until,
    messages,
):
    """验证非法 UTF-8 文本能够被拒绝。"""

    source = tmp_path / "invalid.txt"

    source.write_bytes(b"\xff\xfe\xff")

    page = analysis_page

    run_analysis(
        page,
        source,
        wait_until,
    )

    assert any(
        level in ("warning", "critical")
        for level, _, _ in messages
    )

    assert page.table.rowCount() == 0

    assert not page.is_busy()

    assert main_window.navigation.isEnabled()

    assert not page.export_button.isEnabled()


# ==================== CSV 导出 ====================


def test_analysis_export_csv(
    analysis_page,
    tmp_path,
    wait_until,
    messages,
    monkeypatch,
):
    """验证编码分析结果能够导出为 CSV。"""

    source = tmp_path / "demo.txt"
    target = tmp_path / "analysis.csv"

    source.write_bytes(TEST_DATA)

    page = analysis_page

    run_analysis(
        page,
        source,
        wait_until,
    )

    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (
            str(target),
            "CSV 文件 (*.csv)",
        ),
    )

    assert page.export_button.isEnabled()

    QTest.mouseClick(
        page.export_button,
        Qt.MouseButton.LeftButton,
    )

    wait_until(target.is_file)

    with target.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        rows = list(csv.reader(file))

    # 一行表头、四行符号记录。
    assert len(rows) == 5

    assert len(rows[0]) >= 6

    assert_no_error(messages)
