
"""哈夫曼树构建性能对比实验页面。"""

import csv
import math
import random

from collections import Counter
from dataclasses import dataclass, fields
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

from PySide6.QtCore import Qt, QThread, Signal, Slot

from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
)

from PySide6.QtCharts import (
    QChart,
    QChartView,
    QLineSeries,
    QBarSeries,
    QBarSet,
    QBarCategoryAxis,
    QValueAxis,
)

from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QProgressBar,
    QFrame,
    QFileDialog,
    QMessageBox,
    QVBoxLayout,
    QHBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QSplitter,
)

from main import read_text
from huffman import build_tree


QUEUE_TYPES = ("heap", "list", "linked")

QUEUE_NAMES = {
    "heap": "二叉最小堆",
    "list": "无序顺序表",
    "linked": "有序单链表",
}

QUEUE_COLORS = {
    "heap": "#6395dc",
    "list": "#e9b65a",
    "linked": "#65b99b",
}

SYMBOL_SIZES = (8, 16, 32, 64, 128, 256)


@dataclass(frozen=True)
class BenchmarkResult:
    """保存一组优先队列性能实验结果。"""

    symbol_count: int
    queue_type: str
    repeat: int
    mean_ms: float
    median_ms: float
    min_ms: float
    max_ms: float


CSV_FIELDS = [
    field.name
    for field in fields(BenchmarkResult)
]


def generate_frequencies(
    size: int,
    rng: random.Random,
    total: int = 32768,
) -> dict[int, int]:
    """生成总频率固定的实验频率表。"""

    if not 1 <= size <= 256:
        raise ValueError("符号数量必须在 1～256 之间")

    if total < size:
        raise ValueError("总频率不能小于符号数量")

    counts = [1] * size

    for _ in range(total - size):
        counts[rng.randrange(size)] += 1

    return dict(enumerate(counts))


class BenchmarkWorker(QThread):
    """在后台线程执行建树性能实验。"""

    progress = Signal(int)
    message = Signal(str)
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        mode: str,
        repeat: int,
        source: Path | None = None,
    ) -> None:
        """初始化实验模式、次数及输入文件。"""

        super().__init__()

        self.mode = mode
        self.repeat = repeat
        self.source = source

    def run(self) -> None:
        """执行实验并返回真实统计结果。"""

        try:
            self.succeeded.emit(
                self._benchmark()
            )

        except Exception as error:
            self.failed.emit(str(error))

    def _benchmark(self) -> list[BenchmarkResult]:
        """完成全部建树计时及统计分析。"""

        if self.repeat <= 0:
            raise ValueError("实验次数必须大于零")

        datasets: list[dict[int, int]] = []

        if self.mode == "multi":
            rng = random.Random(42)

            for size in SYMBOL_SIZES:
                datasets.append(
                    generate_frequencies(size, rng)
                )

        elif self.mode == "file":

            if self.source is None:
                raise ValueError("未指定实验文件")

            data = read_text(self.source)

            if not data:
                raise ValueError(
                    "空文件没有实际建树过程，"
                    "请使用非空文本进行性能实验"
                )

            datasets.append(
                dict(Counter(data))
            )

        else:
            raise ValueError("未知的实验模式")

        results: list[BenchmarkResult] = []

        total_tasks = (
            len(datasets)
            * len(QUEUE_TYPES)
            * self.repeat
        )

        completed = 0
        last_progress = -1

        for freqs in datasets:

            size = len(freqs)

            self.message.emit(
                f"正在测试 {size} 种符号……"
            )

            reference = build_tree(
                freqs,
                "heap",
            )

            # 预热并验证三种队列的建树结果一致。
            for name in QUEUE_TYPES:

                root = build_tree(freqs, name)

                if root != reference:
                    raise RuntimeError(
                        f"{name} 构建的哈夫曼树不一致"
                    )

            samples: dict[str, list[float]] = {
                name: []
                for name in QUEUE_TYPES
            }

            for i in range(self.repeat):

                # 轮换执行顺序，减少固定顺序带来的偏差。
                offset = i % len(QUEUE_TYPES)

                order = (
                    QUEUE_TYPES[offset:]
                    + QUEUE_TYPES[:offset]
                )

                for name in order:

                    start = perf_counter_ns()

                    root = build_tree(
                        freqs,
                        name,
                    )

                    elapsed = (
                        perf_counter_ns() - start
                    )

                    samples[name].append(
                        elapsed / 1_000_000
                    )

                    completed += 1

                # 仅在百分比改变时发送信号，
                # 避免大量信号阻塞 GUI 事件队列。
                percent = (
                    completed * 100
                    // total_tasks
                )

                if percent != last_progress:
                    self.progress.emit(percent)
                    last_progress = percent

            for name in QUEUE_TYPES:

                times = samples[name]

                results.append(
                    BenchmarkResult(
                        symbol_count=size,
                        queue_type=name,
                        repeat=self.repeat,
                        mean_ms=mean(times),
                        median_ms=median(times),
                        min_ms=min(times),
                        max_ms=max(times),
                    )
                )

        return results


class BenchmarkPage(QWidget):
    """性能实验、统计表格及可视化图表页面。"""

    busy_changed = Signal(bool)

    def __init__(self) -> None:
        """初始化性能实验页面。"""

        super().__init__()

        self.worker: BenchmarkWorker | None = None

        self.results: list[BenchmarkResult] = []

        self.mode_combo = QComboBox()

        self.repeat_spin = QSpinBox()

        self.file_edit = QLineEdit()
        self.browse_button = QPushButton("浏览文件")

        self.run_button = QPushButton("开始实验")

        self.import_button = QPushButton("导入 CSV")
        self.export_button = QPushButton("导出 CSV")
        self.image_button = QPushButton("导出 PNG")

        self.chart_combo = QComboBox()
        self.metric_combo = QComboBox()
        self.size_combo = QComboBox()

        self.progress_bar = QProgressBar()

        self.table = QTableWidget()

        self.chart_view = QChartView()

        self.chart_view.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        self.status_label = QLabel(
            "请选择实验模式，或导入已有实验数据。"
        )

        self.stat_labels: dict[str, QLabel] = {}

        self._build_ui()
        self._update_chart()
        self._update_mode()

    def _build_ui(self) -> None:
        """构建实验参数、统计卡片和图表区域。"""

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            32, 24, 32, 20
        )

        layout.setSpacing(10)

        title = QLabel("性能对比")
        title.setObjectName("pageTitle")

        layout.addWidget(title)

        description = QLabel(
            "比较三种优先队列的哈夫曼树构建性能"
        )

        description.setObjectName(
            "pageDescription"
        )

        layout.addWidget(description)

        # 实验参数。
        self.mode_combo.addItem(
            "多规模控制变量实验",
            "multi",
        )

        self.mode_combo.addItem(
            "单文件性能实验",
            "file",
        )

        self.repeat_spin.setRange(1, 10000)
        self.repeat_spin.setValue(100)

        self.repeat_spin.setSuffix(" 次")

        settings = QHBoxLayout()

        settings.addWidget(QLabel("实验模式"))
        settings.addWidget(self.mode_combo, 2)

        settings.addWidget(QLabel("重复次数"))
        settings.addWidget(self.repeat_spin, 1)

        layout.addLayout(settings)

        # 文件选择区域。
        self.file_row = QWidget()

        file_layout = QHBoxLayout(
            self.file_row
        )

        file_layout.setContentsMargins(
            0, 0, 0, 0
        )

        self.file_edit.setPlaceholderText(
            "请选择实验使用的 TXT 文件"
        )

        file_layout.addWidget(
            self.file_edit,
            1,
        )

        file_layout.addWidget(
            self.browse_button
        )

        layout.addWidget(self.file_row)

        # 操作按钮。
        self.run_button.setObjectName(
            "primaryButton"
        )

        buttons = QHBoxLayout()

        buttons.addWidget(
            self.run_button,
            3,
        )

        buttons.addWidget(
            self.import_button,
            1,
        )

        buttons.addWidget(
            self.export_button,
            1,
        )

        buttons.addWidget(
            self.image_button,
            1,
        )

        layout.addLayout(buttons)

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        layout.addWidget(
            self.progress_bar
        )

        # 实验统计卡片。
        stats = QHBoxLayout()

        for key, label in (
            ("groups", "实验规模"),
            ("total", "累计建树次数"),
            ("integrity", "一致性校验"),
        ):
            stats.addWidget(
                self._create_stat_card(
                    key,
                    label,
                ),
                1,
            )

        layout.addLayout(stats)

        # 图表工具栏。
        self.chart_combo.addItem(
            "趋势折线图",
            "line",
        )

        self.chart_combo.addItem(
            "单规模柱状图",
            "bar",
        )

        for label, value in (
            ("平均耗时", "mean_ms"),
            ("中位数耗时", "median_ms"),
            ("最短耗时", "min_ms"),
            ("最长耗时", "max_ms"),
        ):
            self.metric_combo.addItem(
                label,
                value,
            )

        self.size_combo.setEnabled(False)

        toolbar = QHBoxLayout()

        toolbar.addWidget(
            self.chart_combo,
            1,
        )

        toolbar.addWidget(
            self.metric_combo,
            1,
        )

        toolbar.addWidget(
            self.size_combo,
            1,
        )

        layout.addLayout(toolbar)

        # 使用可调整分隔器，方便增大图表或表格区域。
        splitter = QSplitter(
            Qt.Orientation.Vertical
        )

        self.chart_view.setMinimumHeight(160)

        splitter.addWidget(
            self.chart_view
        )

        self._build_table()

        splitter.addWidget(
            self.table
        )

        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)

        splitter.setSizes([350, 220])

        layout.addWidget(splitter, 1)

        self.status_label.setObjectName(
            "pageDescription"
        )

        self.status_label.setWordWrap(True)

        layout.addWidget(
            self.status_label
        )

        # 信号与槽。
        self.mode_combo.currentIndexChanged.connect(
            self._update_mode
        )

        self.browse_button.clicked.connect(
            self._select_file
        )

        self.run_button.clicked.connect(
            self._start_benchmark
        )

        self.import_button.clicked.connect(
            self._import_csv
        )

        self.export_button.clicked.connect(
            self._export_csv
        )

        self.image_button.clicked.connect(
            self._export_image
        )

        self.chart_combo.currentIndexChanged.connect(
            self._update_chart
        )

        self.metric_combo.currentIndexChanged.connect(
            self._update_chart
        )

        self.size_combo.currentIndexChanged.connect(
            self._update_chart
        )

        self.export_button.setEnabled(False)
        self.image_button.setEnabled(False)

    def _create_stat_card(
        self,
        key: str,
        title: str,
    ) -> QFrame:
        """创建实验统计卡片。"""

        card = QFrame()

        card.setObjectName("statCard")

        layout = QVBoxLayout(card)

        layout.setContentsMargins(
            14, 10, 14, 10
        )

        name = QLabel(title)
        name.setObjectName("subtitle")

        value = QLabel("—")
        value.setObjectName("statValue")

        value.setStyleSheet(
            "font-size: 22px;"
        )

        layout.addWidget(name)
        layout.addWidget(value)

        self.stat_labels[key] = value

        return card

    def _build_table(self) -> None:
        """初始化性能实验统计表。"""

        self.table.setColumnCount(7)

        self.table.setHorizontalHeaderLabels([
            "符号数",
            "数据结构",
            "重复次数",
            "平均(ms)",
            "中位数(ms)",
            "最小(ms)",
            "最大(ms)",
        ])

        self.table.setAlternatingRowColors(
            True
        )

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger
            .NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior
            .SelectRows
        )

        self.table.verticalHeader().setVisible(
            False
        )

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.table.setSortingEnabled(True)

        self.table.setMinimumHeight(100)

    @Slot()
    def _update_mode(self) -> None:
        """根据实验模式显示或隐藏文件选择区域。"""

        mode = self.mode_combo.currentData()

        self.file_row.setVisible(
            mode == "file"
        )

        if mode == "multi":

            self.run_button.setToolTip(
                "测试 8、16、32、64、128、256 种符号"
            )

        else:

            self.run_button.setToolTip(
                "使用指定文本的实际字节频率表"
            )

    @Slot()
    def _select_file(self) -> None:
        """选择单文件性能实验的输入文本。"""

        filename, _ = QFileDialog.getOpenFileName(
            self,
            "选择实验文本",
            str(Path.cwd()),
            "文本文件 (*.txt)",
        )

        if filename:
            self.file_edit.setText(filename)

    @Slot()
    def _start_benchmark(self) -> None:
        """检查实验参数并启动后台线程。"""

        if self.is_busy():
            return

        mode = str(
            self.mode_combo.currentData()
        )

        repeat = self.repeat_spin.value()

        source = None

        if mode == "file":

            filename = (
                self.file_edit.text().strip()
            )

            if not filename:

                QMessageBox.warning(
                    self,
                    "提示",
                    "请先选择实验文件。",
                )

                return

            source = Path(filename)

            if (
                not source.is_file()
                or source.suffix.lower() != ".txt"
            ):

                QMessageBox.warning(
                    self,
                    "文件错误",
                    "请选择有效的 TXT 文件。",
                )

                return

        self._clear_results()

        self.worker = BenchmarkWorker(
            mode,
            repeat,
            source,
        )

        self.worker.progress.connect(
            self.progress_bar.setValue
        )

        self.worker.message.connect(
            self.status_label.setText
        )

        self.worker.succeeded.connect(
            self._show_live_results
        )

        self.worker.failed.connect(
            self._show_error
        )

        self.worker.finished.connect(
            self._on_finished
        )

        self._set_busy(True)

        self.progress_bar.setValue(0)

        self.status_label.setText(
            "正在准备实验数据……"
        )

        self.busy_changed.emit(True)

        self.worker.start()

    def _set_busy(self, busy: bool) -> None:
        """统一控制后台实验期间的操作控件。"""

        for widget in (
            self.mode_combo,
            self.repeat_spin,
            self.file_edit,
            self.browse_button,
            self.run_button,
            self.import_button,
            self.chart_combo,
            self.metric_combo,
        ):
            widget.setEnabled(not busy)

        self.size_combo.setEnabled(
            not busy
            and bool(self.results)
            and self.chart_combo.currentData() == "bar"
        )

        self.export_button.setEnabled(
            not busy and bool(self.results)
        )

        self.image_button.setEnabled(
            not busy and bool(self.results)
        )

        self.run_button.setText(
            "正在实验……"
            if busy
            else "开始实验"
        )

    def _clear_results(self) -> None:
        """清除旧实验结果及图表。"""

        self.results.clear()

        self.table.setRowCount(0)

        self.size_combo.blockSignals(True)
        self.size_combo.clear()
        self.size_combo.blockSignals(False)

        for label in self.stat_labels.values():
            label.setText("—")

        self.export_button.setEnabled(False)
        self.image_button.setEnabled(False)

        self.progress_bar.setValue(0)

        self._update_chart()

    @Slot(object)
    def _show_live_results(
        self,
        results: list[BenchmarkResult],
    ) -> None:
        """显示本次实际实验的统计结果。"""

        self._display_results(
            results,
            verified=True,
        )

    def _display_results(
        self,
        results: list[BenchmarkResult],
        verified: bool,
    ) -> None:
        """统一展示实时实验与历史导入数据。"""

        self.results = list(results)

        sizes = sorted({
            row.symbol_count
            for row in self.results
        })

        total = sum(
            row.repeat
            for row in self.results
        )

        self.stat_labels["groups"].setText(
            f"{len(sizes)} 组"
        )

        self.stat_labels["total"].setText(
            f"{total:,}"
        )

        # 导入的 CSV 只有计时数据，
        # 不能证明本次程序重新验证过树结构。
        self.stat_labels["integrity"].setText(
            "通过"
            if verified
            else "未复验"
        )

        self.size_combo.blockSignals(True)
        self.size_combo.clear()

        for size in sizes:

            self.size_combo.addItem(
                f"{size} 种符号",
                size,
            )

        self.size_combo.setCurrentIndex(
            len(sizes) - 1
        )

        self.size_combo.blockSignals(False)

        # 单一规模实验默认使用柱状图。
        self.chart_combo.blockSignals(True)

        self.chart_combo.setCurrentIndex(
            1 if len(sizes) == 1 else 0
        )

        self.chart_combo.blockSignals(False)

        self._fill_table()
        self._update_chart()

        self.progress_bar.setValue(100)

        self._set_busy(
            self.is_busy()
        )

        largest = [
            row
            for row in self.results
            if row.symbol_count == max(sizes)
        ]

        fastest = min(
            largest,
            key=lambda row: row.mean_ms,
        )

        source = (
            "实时实验完成"
            if verified
            else "历史实验数据导入完成"
        )

        self.status_label.setText(
            f"{source} | "
            f"最大规模：{max(sizes)} 种符号 | "
            f"平均耗时最短："
            f"{QUEUE_NAMES[fastest.queue_type]} "
            f"({fastest.mean_ms:.6f} ms)"
        )

    def _fill_table(self) -> None:
        """填充数值可排序的实验结果表格。"""

        self.table.setSortingEnabled(False)

        self.table.setRowCount(
            len(self.results)
        )

        for index, result in enumerate(
            self.results
        ):

            values = (
                result.symbol_count,
                QUEUE_NAMES[result.queue_type],
                result.repeat,
                round(result.mean_ms, 6),
                round(result.median_ms, 6),
                round(result.min_ms, 6),
                round(result.max_ms, 6),
            )

            for column, value in enumerate(
                values
            ):

                item = QTableWidgetItem()

                item.setData(
                    Qt.ItemDataRole.DisplayRole,
                    value,
                )

                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                self.table.setItem(
                    index,
                    column,
                    item,
                )

        self.table.setSortingEnabled(True)

        self.table.sortItems(
            0,
            Qt.SortOrder.AscendingOrder,
        )

    def _create_chart(self) -> QChart:
        """创建采用统一深色主题的 Qt 图表。"""

        chart = QChart()

        chart.setTheme(
            QChart.ChartTheme.ChartThemeDark
        )

        chart.setBackgroundBrush(
            QColor("#25262b")
        )

        chart.setTitleBrush(
            QColor("#dfe1e5")
        )

        chart.setAnimationOptions(
            QChart.AnimationOption.NoAnimation
        )

        chart.legend().setAlignment(
            Qt.AlignmentFlag.AlignBottom
        )

        chart.legend().setLabelColor(
            QColor("#dfe1e5")
        )

        return chart

    @Slot()
    def _update_chart(self) -> None:
        """根据当前图表设置重新绘制实验数据。"""

        chart = self._create_chart()

        chart_type = (
            self.chart_combo.currentData()
        )

        metric = str(
            self.metric_combo.currentData()
        )

        self.size_combo.setEnabled(
            bool(self.results)
            and chart_type == "bar"
            and not self.is_busy()
        )

        if not self.results:

            chart.setTitle(
                "暂无实验数据"
            )

            chart.legend().hide()

            self._replace_chart(chart)

            return

        if chart_type == "line":

            self._draw_line_chart(
                chart,
                metric,
            )

        else:

            self._draw_bar_chart(
                chart,
                metric,
            )

        self._replace_chart(chart)

    def _replace_chart(
        self,
        chart: QChart,
    ) -> None:
        """替换图表并释放原图表对象。"""

        old_chart = self.chart_view.chart()

        self.chart_view.setChart(chart)

        if old_chart is not None:
            old_chart.deleteLater()

    def _draw_line_chart(
        self,
        chart: QChart,
        metric: str,
    ) -> None:
        """绘制不同符号规模下的耗时趋势。"""

        chart.setTitle(
            "建树性能趋势 — "
            + self.metric_combo.currentText()
        )

        sizes = sorted({
            row.symbol_count
            for row in self.results
        })

        series_list: list[QLineSeries] = []

        for name in QUEUE_TYPES:

            series = QLineSeries()

            series.setName(
                QUEUE_NAMES[name]
            )

            series.setPen(
                QPen(
                    QColor(QUEUE_COLORS[name]),
                    2.5,
                )
            )

            series.setPointsVisible(True)

            rows = sorted(
                (
                    row
                    for row in self.results
                    if row.queue_type == name
                ),
                key=lambda row: row.symbol_count,
            )

            for row in rows:

                series.append(
                    row.symbol_count,
                    getattr(row, metric),
                )

            chart.addSeries(series)

            series_list.append(series)

        axis_x = QValueAxis()

        axis_x.setTitleText(
            "不同符号数量"
        )

        axis_x.setLabelFormat("%d")

        if len(sizes) == 1:

            axis_x.setRange(
                max(0, sizes[0] - 1),
                sizes[0] + 1,
            )

        else:

            axis_x.setRange(
                0,
                max(sizes),
            )

        axis_x.setTickCount(5)

        axis_y = QValueAxis()

        axis_y.setTitleText(
            "建树耗时 (ms)"
        )

        axis_y.setLabelFormat("%.3f")

        maximum = max(
            getattr(row, metric)
            for row in self.results
        )

        axis_y.setRange(
            0,
            max(0.000001, maximum * 1.15),
        )

        chart.addAxis(
            axis_x,
            Qt.AlignmentFlag.AlignBottom,
        )

        chart.addAxis(
            axis_y,
            Qt.AlignmentFlag.AlignLeft,
        )

        for series in series_list:

            series.attachAxis(axis_x)
            series.attachAxis(axis_y)

    def _draw_bar_chart(
        self,
        chart: QChart,
        metric: str,
    ) -> None:
        """绘制指定规模下的三种数据结构对比图。"""

        size = self.size_combo.currentData()

        if size is None:
            return

        chart.setTitle(
            f"{size} 种符号 — "
            + self.metric_combo.currentText()
        )

        series = QBarSeries()

        series.setBarWidth(0.65)

        series.setLabelsVisible(True)
        series.setLabelsFormat("@value")

        series.setLabelsPosition(
            QBarSeries.LabelsPosition
            .LabelsOutsideEnd
        )

        values: list[float] = []

        for name in QUEUE_TYPES:

            row = next(
                (
                    item
                    for item in self.results
                    if item.symbol_count == size
                    and item.queue_type == name
                ),
                None,
            )

            if row is None:
                continue

            value = getattr(
                row,
                metric,
            )

            values.append(value)

            bar = QBarSet(
                QUEUE_NAMES[name]
            )

            bar.setColor(
                QColor(QUEUE_COLORS[name])
            )

            bar.setLabelColor(
                QColor("#dfe1e5")
            )

            bar.append(value)

            series.append(bar)

        if not values:
            return

        chart.addSeries(series)

        axis_x = QBarCategoryAxis()

        axis_x.append([
            f"{size} 种符号"
        ])

        axis_y = QValueAxis()

        axis_y.setTitleText(
            "建树耗时 (ms)"
        )

        axis_y.setLabelFormat("%.3f")

        axis_y.setRange(
            0,
            max(
                0.000001,
                max(values) * 1.25,
            ),
        )

        chart.addAxis(
            axis_x,
            Qt.AlignmentFlag.AlignBottom,
        )

        chart.addAxis(
            axis_y,
            Qt.AlignmentFlag.AlignLeft,
        )

        series.attachAxis(axis_x)
        series.attachAxis(axis_y)

    @Slot()
    def _import_csv(self) -> None:
        """导入历史性能实验 CSV 文件。"""

        if self.is_busy():
            return

        filename, _ = QFileDialog.getOpenFileName(
            self,
            "导入性能实验数据",
            str(Path.cwd() / "experiments"),
            "CSV 文件 (*.csv)",
        )

        if not filename:
            return

        try:

            results: list[BenchmarkResult] = []

            seen: set[tuple[int, str]] = set()

            with Path(filename).open(
                "r",
                newline="",
                encoding="utf-8-sig",
            ) as file:

                reader = csv.DictReader(file)

                if not set(CSV_FIELDS).issubset(
                    reader.fieldnames or []
                ):
                    raise ValueError(
                        "CSV 文件字段不符合实验格式"
                    )

                for row in reader:

                    result = BenchmarkResult(
                        symbol_count=int(
                            row["symbol_count"]
                        ),
                        queue_type=row["queue_type"],
                        repeat=int(row["repeat"]),
                        mean_ms=float(row["mean_ms"]),
                        median_ms=float(row["median_ms"]),
                        min_ms=float(row["min_ms"]),
                        max_ms=float(row["max_ms"]),
                    )

                    self._validate_row(result)

                    key = (
                        result.symbol_count,
                        result.queue_type,
                    )

                    if key in seen:
                        raise ValueError(
                            "CSV 包含重复的实验记录"
                        )

                    seen.add(key)

                    results.append(result)

            if not results:
                raise ValueError(
                    "CSV 文件没有有效实验数据"
                )

            # 每种规模必须包含三种队列的实验结果，
            # 且同规模重复次数应当一致。
            sizes = {
                row.symbol_count
                for row in results
            }

            for size in sizes:

                group = [
                    row
                    for row in results
                    if row.symbol_count == size
                ]

                if {
                    row.queue_type
                    for row in group
                } != set(QUEUE_TYPES):

                    raise ValueError(
                        f"{size} 种符号缺少完整的队列数据"
                    )

                if len({
                    row.repeat
                    for row in group
                }) != 1:

                    raise ValueError(
                        "同规模实验的重复次数不一致"
                    )

            self._display_results(
                results,
                verified=False,
            )

        except (
            OSError,
            ValueError,
            TypeError,
            csv.Error,
        ) as error:

            QMessageBox.warning(
                self,
                "导入失败",
                str(error),
            )

    @staticmethod
    def _validate_row(
        result: BenchmarkResult,
    ) -> None:
        """验证导入实验记录的合法性。"""

        if not 1 <= result.symbol_count <= 256:
            raise ValueError("符号数量非法")

        if result.queue_type not in QUEUE_TYPES:
            raise ValueError("未知的优先队列类型")

        if result.repeat <= 0:
            raise ValueError("重复次数非法")

        values = (
            result.mean_ms,
            result.median_ms,
            result.min_ms,
            result.max_ms,
        )

        if any(
            not math.isfinite(value)
            or value < 0
            for value in values
        ):
            raise ValueError(
                "耗时数据必须为有限非负数"
            )

        if not (
            result.min_ms
            <= result.mean_ms
            <= result.max_ms
        ):
            raise ValueError(
                "平均耗时超出合法范围"
            )

        if not (
            result.min_ms
            <= result.median_ms
            <= result.max_ms
        ):
            raise ValueError(
                "中位数耗时超出合法范围"
            )

    @Slot()
    def _export_csv(self) -> None:
        """保存全部实验数据为 CSV 文件。"""

        if not self.results or self.is_busy():
            return

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "导出性能实验数据",
            "benchmark_gui.csv",
            "CSV 文件 (*.csv)",
        )

        if not filename:
            return

        target = Path(filename)

        if target.suffix.lower() != ".csv":
            target = target.with_suffix(".csv")

        try:

            with target.open(
                "x",
                newline="",
                encoding="utf-8-sig",
            ) as file:

                writer = csv.writer(file)

                writer.writerow(CSV_FIELDS)

                for result in self.results:

                    writer.writerow([
                        result.symbol_count,
                        result.queue_type,
                        result.repeat,
                        result.mean_ms,
                        result.median_ms,
                        result.min_ms,
                        result.max_ms,
                    ])

            QMessageBox.information(
                self,
                "导出成功",
                f"实验数据已保存至：\n{target}",
            )

        except OSError as error:

            QMessageBox.warning(
                self,
                "导出失败",
                str(error),
            )

    @Slot()
    def _export_image(self) -> None:
        """将当前显示的性能图表导出为 PNG。"""

        if not self.results or self.is_busy():
            return

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "导出性能图表",
            "benchmark_chart.png",
            "PNG 图片 (*.png)",
        )

        if not filename:
            return

        target = Path(filename)

        if target.suffix.lower() != ".png":
            target = target.with_suffix(".png")

        if target.exists():

            QMessageBox.warning(
                self,
                "文件已存在",
                "请选择其他保存文件名。",
            )

            return

        pixmap = self.chart_view.grab()

        if pixmap.save(
            str(target),
            "PNG",
        ):

            QMessageBox.information(
                self,
                "导出成功",
                f"图表已保存至：\n{target}",
            )

        else:

            QMessageBox.warning(
                self,
                "导出失败",
                "无法保存图表图片。",
            )

    @Slot(str)
    def _show_error(
        self,
        message: str,
    ) -> None:
        """显示实验失败信息并重置结果。"""

        self._clear_results()

        self.status_label.setText(
            f"实验失败：{message}"
        )

        QMessageBox.critical(
            self,
            "实验失败",
            message,
        )

    @Slot()
    def _on_finished(self) -> None:
        """恢复界面操作并释放后台线程。"""

        if self.worker is not None:

            self.worker.deleteLater()
            self.worker = None

        self._set_busy(False)

        self.busy_changed.emit(False)

    def is_busy(self) -> bool:
        """判断当前是否存在后台实验任务。"""

        return self.worker is not None
