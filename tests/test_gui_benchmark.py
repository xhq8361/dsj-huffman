
"""性能实验与图表页面 GUI 自动化测试。"""

import pytest

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest

from PySide6.QtCharts import (
    QLineSeries,
    QBarSeries,
)

from PySide6.QtWidgets import (
    QFileDialog,
    QMessageBox,
)

from services.benchmark_service import (
    QUEUE_TYPES,
    QUEUE_NAMES,
    SYMBOL_SIZES,
    BenchmarkResult,
    load_benchmark_csv,
    save_benchmark_csv,
)

from ui.benchmark_page import FullscreenChartDialog


TEST_DATA = b"AAAAABBCD"


# ==================== 公共测试工具 ====================


@pytest.fixture
def messages(monkeypatch):
    """拦截消息弹窗，防止测试被阻塞。"""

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
def benchmark_page(main_window, qapp):
    """切换至性能实验页面。"""

    main_window.navigation.setCurrentRow(4)

    qapp.processEvents()

    return main_window.pages.widget(4)


@pytest.fixture
def sample_results():
    """构建用于图表及 CSV 测试的固定实验数据。"""

    results = []

    for size in SYMBOL_SIZES:

        for index, name in enumerate(QUEUE_TYPES):

            base = size * (index + 1) / 1000

            results.append(
                BenchmarkResult(
                    symbol_count=size,
                    queue_type=name,
                    repeat=100,
                    mean_ms=base,
                    median_ms=base * 0.95,
                    min_ms=base * 0.8,
                    max_ms=base * 1.2,
                )
            )

    return results


@pytest.fixture
def populated_page(
    benchmark_page,
    sample_results,
):
    """建立包含固定历史实验数据的页面。"""

    benchmark_page._display_results(
        sample_results,
        verified=False,
    )

    return benchmark_page


def select_combo(combo, value):
    """按照数据值选择下拉框选项。"""

    index = combo.findData(value)

    assert index >= 0, f"找不到选项：{value}"

    combo.setCurrentIndex(index)


def click(button):
    """模拟用户点击按钮。"""

    assert button.isEnabled()

    QTest.mouseClick(
        button,
        Qt.MouseButton.LeftButton,
    )


def assert_no_error(messages):
    """确认没有产生警告或错误弹窗。"""

    assert not any(
        level in ("warning", "critical")
        for level, _, _ in messages
    ), messages


def run_benchmark(
    page,
    wait_until,
    mode="multi",
    source=None,
    repeat=1,
):
    """执行真实的 GUI 性能实验。"""

    select_combo(page.mode_combo, mode)

    page.repeat_spin.setValue(repeat)

    if source is not None:

        page.file_edit.setText(str(source))

    click(page.run_button)

    wait_until(
        lambda: not page.is_busy(),
        timeout_ms=15000,
    )


def mock_open_file(monkeypatch, source):
    """模拟用户选择导入文件。"""

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileName",
        lambda *args, **kwargs: (
            str(source),
            "CSV 文件 (*.csv)",
        ),
    )


def mock_save_file(monkeypatch, target):
    """模拟用户选择导出位置。"""

    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (
            str(target),
            "",
        ),
    )


# ==================== 初始界面状态 ====================


def test_benchmark_initial_state(benchmark_page):
    """验证页面初始状态及按钮可用性。"""

    page = benchmark_page

    assert not page.is_busy()

    assert page.results == []

    assert page.table.rowCount() == 0

    assert page.table.columnCount() == 7

    assert page.progress_bar.value() == 0

    assert page.run_button.isEnabled()

    assert page.import_button.isEnabled()

    assert not page.export_button.isEnabled()

    assert not page.image_button.isEnabled()

    assert not page.fullscreen_button.isEnabled()

    assert page.mode_combo.currentData() == "multi"

    assert page.repeat_spin.value() == 100


# ==================== 实验模式切换 ====================


@pytest.mark.parametrize(
    "mode",
    ["multi", "file"],
)
def test_benchmark_mode_switch(
    benchmark_page,
    mode,
):
    """验证实验模式与文件选择区域的联动。"""

    page = benchmark_page

    select_combo(page.mode_combo, mode)

    assert page.mode_combo.currentData() == mode

    assert page.file_row.isHidden() == (
        mode == "multi"
    )


# ==================== 真实单文件实验 ====================


def test_benchmark_single_file(
    benchmark_page,
    main_window,
    tmp_path,
    wait_until,
    messages,
):
    """验证真实文本的三种队列性能实验。"""

    source = tmp_path / "demo.txt"

    source.write_bytes(TEST_DATA)

    page = benchmark_page

    run_benchmark(
        page,
        wait_until,
        mode="file",
        source=source,
        repeat=3,
    )

    assert_no_error(messages)

    assert len(page.results) == 3

    assert page.table.rowCount() == 3

    assert page.progress_bar.value() == 100

    assert {
        result.queue_type
        for result in page.results
    } == set(QUEUE_TYPES)

    for result in page.results:

        assert result.symbol_count == 4

        assert result.repeat == 3

        assert (
            0
            <= result.min_ms
            <= result.mean_ms
            <= result.max_ms
        )

        assert (
            result.min_ms
            <= result.median_ms
            <= result.max_ms
        )

    assert page.stat_labels["groups"].text() == "1 组"

    assert page.stat_labels["total"].text() == "9"

    assert page.stat_labels["integrity"].text() == "通过"

    assert page.chart_combo.currentData() == "bar"

    assert page.export_button.isEnabled()

    assert page.image_button.isEnabled()

    assert page.fullscreen_button.isEnabled()

    assert main_window.navigation.isEnabled()


# ==================== 真实多规模实验 ====================


def test_benchmark_multi_scale(
    benchmark_page,
    wait_until,
    messages,
):
    """验证六种规模、三种队列的完整性能实验。"""

    page = benchmark_page

    run_benchmark(
        page,
        wait_until,
        mode="multi",
        repeat=1,
    )

    assert_no_error(messages)

    assert len(page.results) == 18

    assert page.table.rowCount() == 18

    assert page.progress_bar.value() == 100

    assert {
        result.symbol_count
        for result in page.results
    } == set(SYMBOL_SIZES)

    for size in SYMBOL_SIZES:

        group = [
            result
            for result in page.results
            if result.symbol_count == size
        ]

        assert len(group) == 3

        assert {
            result.queue_type
            for result in group
        } == set(QUEUE_TYPES)

    assert page.stat_labels["groups"].text() == "6 组"

    assert page.stat_labels["total"].text() == "18"

    assert page.stat_labels["integrity"].text() == "通过"

    assert page.chart_combo.currentData() == "line"

    assert page.size_combo.count() == 6


# ==================== 图表类型切换 ====================


@pytest.mark.parametrize(
    "chart_type",
    ["line", "bar"],
)
def test_benchmark_chart_type(
    populated_page,
    chart_type,
):
    """验证折线图和柱状图能够正确切换。"""

    page = populated_page

    select_combo(
        page.chart_combo,
        chart_type,
    )

    chart = page.chart_view.chart()

    assert chart is not None

    series = chart.series()

    if chart_type == "line":

        assert len(series) == 3

        assert all(
            isinstance(item, QLineSeries)
            for item in series
        )

        assert all(
            item.count() == 6
            for item in series
        )

        assert page.size_combo.isHidden()

    else:

        assert len(series) == 1

        assert isinstance(
            series[0],
            QBarSeries,
        )

        assert len(
            series[0].barSets()
        ) == 3

        assert not page.size_combo.isHidden()

        assert page.size_combo.isEnabled()


# ==================== 统计指标切换 ====================


@pytest.mark.parametrize(
    "metric",
    [
        "mean_ms",
        "median_ms",
        "min_ms",
        "max_ms",
    ],
)
def test_benchmark_metric_switch(
    populated_page,
    sample_results,
    metric,
):
    """验证图表实际使用当前选择的统计指标。"""

    page = populated_page

    select_combo(page.chart_combo, "line")

    select_combo(page.metric_combo, metric)

    chart = page.chart_view.chart()

    series = chart.series()

    assert len(series) == 3

    expected = {}

    for name in QUEUE_TYPES:

        rows = sorted(
            (
                row
                for row in sample_results
                if row.queue_type == name
            ),
            key=lambda row: row.symbol_count,
        )

        expected[QUEUE_NAMES[name]] = rows

    for item in series:

        rows = expected[item.name()]

        assert item.count() == len(rows)

        for index, row in enumerate(rows):

            point = item.at(index)

            assert point.x() == pytest.approx(
                row.symbol_count
            )

            assert point.y() == pytest.approx(
                getattr(row, metric)
            )

    assert page.metric_combo.currentText() in chart.title()


# ==================== 实验规模切换 ====================


def test_benchmark_size_switch(
    populated_page,
    sample_results,
):
    """验证柱状图能够展示指定符号规模的数据。"""

    page = populated_page

    select_combo(page.chart_combo, "bar")

    select_combo(page.metric_combo, "mean_ms")

    for size in (8, 64, 256):

        select_combo(page.size_combo, size)

        chart = page.chart_view.chart()

        series = chart.series()

        assert len(series) == 1

        bar_sets = series[0].barSets()

        assert len(bar_sets) == 3

        expected = {
            QUEUE_NAMES[row.queue_type]: row.mean_ms
            for row in sample_results
            if row.symbol_count == size
        }

        for bar in bar_sets:

            assert bar.count() == 1

            assert bar.at(0) == pytest.approx(
                expected[bar.label()]
            )

        assert f"{size} 种符号" in chart.title()


# ==================== 历史 CSV 导入 ====================


def test_benchmark_import_csv(
    benchmark_page,
    sample_results,
    tmp_path,
    monkeypatch,
    messages,
):
    """验证历史实验数据能够正确导入页面。"""

    source = tmp_path / "history.csv"

    save_benchmark_csv(
        source,
        sample_results,
    )

    mock_open_file(
        monkeypatch,
        source,
    )

    page = benchmark_page

    click(page.import_button)

    assert_no_error(messages)

    assert page.results == sample_results

    assert page.table.rowCount() == 18

    assert page.progress_bar.value() == 100

    assert "历史 CSV" in page.source_label.text()

    assert page.stat_labels["integrity"].text() == "未复验"

    assert page.export_button.isEnabled()

    assert page.image_button.isEnabled()

    assert page.fullscreen_button.isEnabled()


# ==================== CSV 导出 ====================


def test_benchmark_export_csv(
    populated_page,
    sample_results,
    tmp_path,
    monkeypatch,
    messages,
):
    """验证页面导出的 CSV 数据完整且一致。"""

    target = tmp_path / "export.csv"

    mock_save_file(
        monkeypatch,
        target,
    )

    click(populated_page.export_button)

    assert target.is_file()

    restored = load_benchmark_csv(target)

    assert restored == sample_results

    assert_no_error(messages)


# ==================== 非法 CSV 处理 ====================


def test_benchmark_invalid_csv(
    populated_page,
    sample_results,
    tmp_path,
    monkeypatch,
    messages,
):
    """验证非法 CSV 不会破坏已有实验结果。"""

    source = tmp_path / "invalid.csv"

    source.write_text(
        "name,value\nhello,123\n",
        encoding="utf-8",
    )

    mock_open_file(
        monkeypatch,
        source,
    )

    page = populated_page

    click(page.import_button)

    assert any(
        level in ("warning", "critical")
        for level, _, _ in messages
    )

    assert page.results == sample_results

    assert page.table.rowCount() == 18

    assert not page.is_busy()


# ==================== CSV 覆盖保护 ====================


def test_benchmark_csv_overwrite_protection(
    populated_page,
    tmp_path,
    monkeypatch,
    messages,
):
    """验证 CSV 导出不会覆盖已有文件。"""

    target = tmp_path / "protected.csv"

    original = b"IMPORTANT CSV DATA"

    target.write_bytes(original)

    mock_save_file(
        monkeypatch,
        target,
    )

    click(populated_page.export_button)

    assert target.read_bytes() == original

    assert any(
        level in ("warning", "critical")
        for level, _, _ in messages
    )


# ==================== 高清 PNG 导出 ====================


@pytest.mark.parametrize(
    "chart_type",
    ["line", "bar"],
)
def test_benchmark_export_png(
    populated_page,
    tmp_path,
    monkeypatch,
    messages,
    chart_type,
):
    """验证两种图表均可导出高清 PNG。"""

    page = populated_page

    select_combo(
        page.chart_combo,
        chart_type,
    )

    target = tmp_path / f"{chart_type}.png"

    mock_save_file(
        monkeypatch,
        target,
    )

    click(page.image_button)

    assert target.is_file()

    assert target.stat().st_size > 8

    assert target.read_bytes().startswith(
        b"\x89PNG\r\n\x1a\n"
    )

    image = QImage(str(target))

    assert not image.isNull()

    assert image.width() == 2400

    assert image.height() == 1440

    assert_no_error(messages)


# ==================== PNG 覆盖保护 ====================


def test_benchmark_png_overwrite_protection(
    populated_page,
    tmp_path,
    monkeypatch,
    messages,
):
    """验证已有图片不会被图表导出操作覆盖。"""

    target = tmp_path / "protected.png"

    original = b"IMPORTANT IMAGE DATA"

    target.write_bytes(original)

    mock_save_file(
        monkeypatch,
        target,
    )

    click(populated_page.image_button)

    assert target.read_bytes() == original

    assert any(
        level in ("warning", "critical")
        for level, _, _ in messages
    )


# ==================== 统计区域折叠 ====================


def test_benchmark_toggle_statistics(
    benchmark_page,
):
    """验证统计区域能够正常收起和展开。"""

    page = benchmark_page

    assert not page.stats_panel.isHidden()

    click(page.toggle_stats_button)

    assert page.stats_panel.isHidden()

    assert "展开" in page.toggle_stats_button.text()

    click(page.toggle_stats_button)

    assert not page.stats_panel.isHidden()

    assert "收起" in page.toggle_stats_button.text()


# ==================== 实验异常处理 ====================


def test_benchmark_empty_file(
    benchmark_page,
    main_window,
    tmp_path,
    wait_until,
    messages,
):
    """验证空文件实验失败后能够恢复界面。"""

    source = tmp_path / "empty.txt"

    source.write_bytes(b"")

    page = benchmark_page

    run_benchmark(
        page,
        wait_until,
        mode="file",
        source=source,
        repeat=1,
    )

    assert any(
        level == "critical"
        for level, _, _ in messages
    )

    assert not page.is_busy()

    assert page.results == []

    assert page.table.rowCount() == 0

    assert page.progress_bar.value() == 0

    assert page.run_button.isEnabled()

    assert page.import_button.isEnabled()

    assert not page.export_button.isEnabled()

    assert not page.image_button.isEnabled()

    assert main_window.navigation.isEnabled()


# ==================== 后台任务状态 ====================


def test_benchmark_busy_state(
    benchmark_page,
    main_window,
    tmp_path,
    wait_until,
    messages,
):
    """验证真实后台实验期间的控件锁定与恢复。"""

    source = tmp_path / "demo.txt"

    source.write_bytes(TEST_DATA)

    page = benchmark_page

    states = []

    def record_state(busy):

        states.append({
            "busy": busy,

            "navigation":
                main_window.navigation.isEnabled(),

            "run":
                page.run_button.isEnabled(),

            "import":
                page.import_button.isEnabled(),

            "mode":
                page.mode_combo.isEnabled(),

            "repeat":
                page.repeat_spin.isEnabled(),

            "export":
                page.export_button.isEnabled(),
        })

    page.busy_changed.connect(record_state)

    try:

        run_benchmark(
            page,
            wait_until,
            mode="file",
            source=source,
            repeat=10,
        )

        assert_no_error(messages)

        assert [
            state["busy"]
            for state in states
        ] == [True, False]

        # 任务开始后全部关键控件锁定。
        for key in (
            "navigation",
            "run",
            "import",
            "mode",
            "repeat",
            "export",
        ):

            assert not states[0][key]

        # 任务结束后恢复控件。
        for key in (
            "navigation",
            "run",
            "import",
            "mode",
            "repeat",
            "export",
        ):

            assert states[-1][key]

        assert not page.is_busy()

        assert page.progress_bar.value() == 100

        assert len(page.results) == 3

    finally:

        page.busy_changed.disconnect(record_state)


# ==================== 全屏图表窗口 ====================


def test_benchmark_fullscreen_dialog(
    populated_page,
    qapp,
):
    """验证独立图表窗口及 Esc 退出操作。"""

    page = populated_page

    original_chart = page.chart_view.chart()

    independent_chart = page._build_current_chart()

    assert independent_chart is not original_chart

    dialog = FullscreenChartDialog(
        independent_chart,
        "自动化测试 | 单位：ms",
        page,
    )

    try:

        dialog.showFullScreen()

        qapp.processEvents()

        assert dialog.isVisible()

        assert (
            dialog.chart_view.chart()
            is independent_chart
        )

        QTest.keyClick(
            dialog,
            Qt.Key.Key_Escape,
        )

        qapp.processEvents()

        assert not dialog.isVisible()

        # 原页面图表不受全屏窗口关闭影响。
        assert (
            page.chart_view.chart()
            is original_chart
        )

        assert original_chart.series()

    finally:

        dialog.close()

        dialog.deleteLater()

        qapp.processEvents()
