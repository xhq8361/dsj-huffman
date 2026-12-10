
"""Huffman Studio 性能对比实验页面。"""

import csv
import math
import random

from collections import Counter
from dataclasses import dataclass, fields
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

from PySide6.QtCore import (
    Qt,
    QThread,
    Signal,
    Slot,
    QMargins,
    QRectF,
)

from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPen,
    QImage,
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
    QSizePolicy,
    QDialog,
)

from main import read_text
from huffman import build_tree


# ==================== 实验配置 ====================

QUEUE_TYPES = (
    "heap",
    "list",
    "linked",
)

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

SYMBOL_SIZES = (
    8, 16, 32, 64, 128, 256
)

RANDOM_SEED = 42
TOTAL_FREQUENCY = 32768

CHART_BACKGROUND = "#25262b"
PLOT_BACKGROUND = "#1e1f22"
TEXT_COLOR = "#dfe1e5"
AXIS_COLOR = "#b8bdc7"
GRID_COLOR = "#393b40"


# ==================== 实验数据结构 ====================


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
    total: int = TOTAL_FREQUENCY,
) -> dict[int, int]:
    """生成总频率固定的实验频率表。"""

    if not 1 <= size <= 256:
        raise ValueError(
            "符号数量必须在 1～256 之间"
        )

    if total < size:
        raise ValueError(
            "总频率不能小于符号数量"
        )

    counts = [1] * size

    for _ in range(total - size):
        counts[rng.randrange(size)] += 1

    return dict(enumerate(counts))


def validate_result(
    result: BenchmarkResult,
) -> None:
    """验证单条实验记录的合法性。"""

    if not 1 <= result.symbol_count <= 256:
        raise ValueError("符号数量非法")

    if result.queue_type not in QUEUE_TYPES:
        raise ValueError(
            "未知的优先队列类型"
        )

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


def load_benchmark_csv(
    source: Path,
) -> list[BenchmarkResult]:
    """读取并验证历史实验 CSV 文件。"""

    results: list[BenchmarkResult] = []

    seen: set[tuple[int, str]] = set()

    with source.open(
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

        for line_number, row in enumerate(
            reader,
            start=2,
        ):
            try:

                result = BenchmarkResult(
                    symbol_count=int(
                        row["symbol_count"]
                    ),
                    queue_type=row[
                        "queue_type"
                    ].strip(),
                    repeat=int(row["repeat"]),
                    mean_ms=float(
                        row["mean_ms"]
                    ),
                    median_ms=float(
                        row["median_ms"]
                    ),
                    min_ms=float(
                        row["min_ms"]
                    ),
                    max_ms=float(
                        row["max_ms"]
                    ),
                )

                validate_result(result)

            except (
                ValueError,
                TypeError,
                AttributeError,
            ) as error:

                raise ValueError(
                    f"CSV 第 {line_number} 行："
                    f"{error}"
                ) from error

            key = (
                result.symbol_count,
                result.queue_type,
            )

            if key in seen:

                raise ValueError(
                    f"CSV 第 {line_number} 行"
                    "包含重复实验记录"
                )

            seen.add(key)

            results.append(result)

    if not results:

        raise ValueError(
            "CSV 文件没有有效实验数据"
        )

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
                f"{size} 种符号的重复次数不一致"
            )

    return results


def save_benchmark_csv(
    target: Path,
    results: list[BenchmarkResult],
) -> None:
    """保存实验数据，不覆盖已有文件。"""

    with target.open(
        "x",
        newline="",
        encoding="utf-8-sig",
    ) as file:

        writer = csv.writer(file)

        writer.writerow(CSV_FIELDS)

        for result in results:

            writer.writerow([
                result.symbol_count,
                result.queue_type,
                result.repeat,
                result.mean_ms,
                result.median_ms,
                result.min_ms,
                result.max_ms,
            ])


# ==================== 后台实验线程 ====================


class BenchmarkWorker(QThread):
    """在后台线程执行真实建树性能实验。"""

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

        super().__init__()

        self.mode = mode
        self.repeat = repeat
        self.source = source

    def run(self) -> None:
        """执行实验并通过信号返回结果。"""

        try:

            self.succeeded.emit(
                self._benchmark()
            )

        except Exception as error:

            self.failed.emit(str(error))

    def _prepare_datasets(
        self,
    ) -> list[dict[int, int]]:
        """生成或读取实验频率表。"""

        if self.mode == "multi":

            rng = random.Random(
                RANDOM_SEED
            )

            return [
                generate_frequencies(
                    size,
                    rng,
                )
                for size in SYMBOL_SIZES
            ]

        if self.mode == "file":

            if self.source is None:

                raise ValueError(
                    "未指定实验文件"
                )

            data = read_text(self.source)

            if not data:

                raise ValueError(
                    "空文件没有实际建树过程，"
                    "请选择非空文本文件"
                )

            return [
                dict(Counter(data))
            ]

        raise ValueError(
            "未知的实验模式"
        )

    def _benchmark(
        self,
    ) -> list[BenchmarkResult]:
        """完成建树计时及统计分析。"""

        if self.repeat <= 0:

            raise ValueError(
                "实验次数必须大于零"
            )

        datasets = (
            self._prepare_datasets()
        )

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

            # 正式计时前进行一致性验证和预热。
            reference = build_tree(
                freqs,
                "heap",
            )

            for name in QUEUE_TYPES:

                root = build_tree(
                    freqs,
                    name,
                )

                if root != reference:

                    raise RuntimeError(
                        f"{name} 构建的哈夫曼树不一致"
                    )

            samples: dict[
                str, list[float]
            ] = {
                name: []
                for name in QUEUE_TYPES
            }

            for index in range(
                self.repeat
            ):

                # 轮换执行顺序，减少固定顺序造成的偏差。
                offset = (
                    index % len(QUEUE_TYPES)
                )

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
                        perf_counter_ns()
                        - start
                    )

                    samples[name].append(
                        elapsed / 1_000_000
                    )

                    completed += 1

                percent = (
                    completed * 100
                    // total_tasks
                )

                if percent != last_progress:

                    self.progress.emit(
                        percent
                    )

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


# ==================== 全屏图表窗口 ====================


class FullscreenChartDialog(QDialog):
    """独立显示性能图表的全屏窗口。"""

    def __init__(
        self,
        chart: QChart,
        description: str,
        parent: QWidget | None = None,
    ) -> None:

        super().__init__(parent)

        self.setWindowTitle(
            "Huffman Studio | 性能图表全屏查看"
        )

        self.chart_view = QChartView(chart)

        self.chart_view.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        self.chart_view.setRenderHint(
            QPainter.RenderHint.TextAntialiasing
        )

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            20, 16, 20, 16
        )

        layout.setSpacing(10)

        toolbar = QHBoxLayout()

        title = QLabel(
            "性能图表 · 全屏查看"
        )

        title.setObjectName(
            "pageTitle"
        )

        close_button = QPushButton(
            "退出全屏"
        )

        close_button.clicked.connect(
            self.accept
        )

        toolbar.addWidget(title)

        toolbar.addStretch()

        toolbar.addWidget(
            close_button
        )

        layout.addLayout(toolbar)

        layout.addWidget(
            self.chart_view,
            1,
        )

        status = QLabel(
            description
            + " | Esc 退出全屏"
        )

        status.setWordWrap(True)

        status.setObjectName(
            "pageDescription"
        )

        layout.addWidget(status)

    def keyPressEvent(self, event) -> None:
        """按 Esc 退出全屏窗口。"""

        if event.key() == Qt.Key.Key_Escape:

            self.accept()

        else:

            super().keyPressEvent(event)


# ==================== 性能实验页面 ====================


class BenchmarkPage(QWidget):
    """性能实验、数据统计和图表展示页面。"""

    busy_changed = Signal(bool)

    def __init__(self) -> None:

        super().__init__()

        self.worker: BenchmarkWorker | None = None

        self.results: list[
            BenchmarkResult
        ] = []

        self.mode_combo = QComboBox()

        self.repeat_spin = QSpinBox()

        self.file_edit = QLineEdit()

        self.browse_button = QPushButton(
            "浏览文件"
        )

        self.run_button = QPushButton(
            "开始实验"
        )

        self.import_button = QPushButton(
            "导入 CSV"
        )

        self.export_button = QPushButton(
            "导出 CSV"
        )

        self.image_button = QPushButton(
            "导出 PNG"
        )

        self.fullscreen_button = QPushButton(
            "全屏查看"
        )

        self.toggle_stats_button = QPushButton(
            "收起统计 ▲"
        )

        self.chart_combo = QComboBox()

        self.metric_combo = QComboBox()

        self.size_combo = QComboBox()

        self.progress_bar = QProgressBar()

        self.table = QTableWidget()

        self.chart_view = QChartView()

        self.stats_panel = QWidget()

        self.splitter = QSplitter(
            Qt.Orientation.Vertical
        )

        self.source_label = QLabel(
            "数据来源：暂无数据"
        )

        self.record_label = QLabel(
            "共 0 条记录"
        )

        self.status_label = QLabel(
            "请选择实验模式，或导入已有实验数据。"
        )

        self.stat_labels: dict[
            str, QLabel
        ] = {}

        self._build_ui()

        self._update_mode()

        self._update_chart()

    # ==================== 页面布局 ====================

    def _build_ui(self) -> None:
        """创建紧凑型性能实验界面。"""

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            28, 22, 28, 18
        )

        layout.setSpacing(8)

        title = QLabel("性能对比")

        title.setObjectName(
            "pageTitle"
        )

        layout.addWidget(title)

        description = QLabel(
            "比较三种优先队列的哈夫曼树构建性能"
        )

        description.setObjectName(
            "pageDescription"
        )

        layout.addWidget(description)

        self._build_settings(layout)

        self._build_file_row(layout)

        self._build_actions(layout)

        self.progress_bar.setRange(
            0, 100
        )

        self.progress_bar.setValue(0)

        layout.addWidget(
            self.progress_bar
        )

        self._build_stats(layout)

        self._build_chart_toolbar(
            layout
        )

        self._build_content(layout)

        self.status_label.setObjectName(
            "pageDescription"
        )

        self.status_label.setWordWrap(
            True
        )

        layout.addWidget(
            self.status_label
        )

        self._connect_signals()

        self._set_busy(False)

    def _build_settings(
        self,
        layout: QVBoxLayout,
    ) -> None:
        """创建实验参数及运行按钮。"""

        self.mode_combo.addItem(
            "多规模控制变量实验",
            "multi",
        )

        self.mode_combo.addItem(
            "单文件性能实验",
            "file",
        )

        self.repeat_spin.setRange(
            1, 10000
        )

        self.repeat_spin.setValue(100)

        self.repeat_spin.setSuffix(" 次")

        self.run_button.setObjectName(
            "primaryButton"
        )

        settings = QHBoxLayout()

        settings.setSpacing(8)

        settings.addWidget(
            QLabel("实验模式")
        )

        settings.addWidget(
            self.mode_combo,
            3,
        )

        settings.addWidget(
            QLabel("重复次数")
        )

        settings.addWidget(
            self.repeat_spin,
            1,
        )

        settings.addWidget(
            self.run_button,
            2,
        )

        layout.addLayout(settings)

    def _build_file_row(
        self,
        layout: QVBoxLayout,
    ) -> None:
        """创建单文件实验选择区域。"""

        self.file_row = QWidget()

        row = QHBoxLayout(
            self.file_row
        )

        row.setContentsMargins(
            0, 0, 0, 0
        )

        self.file_edit.setPlaceholderText(
            "请选择实验使用的 TXT 文件"
        )

        row.addWidget(
            QLabel("实验文件")
        )

        row.addWidget(
            self.file_edit,
            1,
        )

        row.addWidget(
            self.browse_button
        )

        layout.addWidget(
            self.file_row
        )

    def _build_actions(
        self,
        layout: QVBoxLayout,
    ) -> None:
        """创建数据来源及导入导出按钮。"""

        actions = QHBoxLayout()

        self.source_label.setObjectName(
            "subtitle"
        )

        actions.addWidget(
            self.source_label
        )

        actions.addStretch()

        actions.addWidget(
            self.import_button
        )

        actions.addWidget(
            self.export_button
        )

        actions.addWidget(
            self.image_button
        )

        layout.addLayout(actions)

    def _build_stats(
        self,
        layout: QVBoxLayout,
    ) -> None:
        """创建可折叠的实验统计区域。"""

        header = QHBoxLayout()

        title = QLabel("实验统计")

        title.setStyleSheet(
            "font-size: 14px;"
            "font-weight: bold;"
        )

        header.addWidget(title)

        header.addStretch()

        header.addWidget(
            self.toggle_stats_button
        )

        layout.addLayout(header)

        row = QHBoxLayout(
            self.stats_panel
        )

        row.setContentsMargins(
            0, 0, 0, 0
        )

        row.setSpacing(8)

        for key, name in (
            ("groups", "实验规模"),
            ("total", "累计建树次数"),
            ("integrity", "一致性校验"),
        ):

            row.addWidget(
                self._create_stat_card(
                    key,
                    name,
                ),
                1,
            )

        layout.addWidget(
            self.stats_panel
        )

    def _create_stat_card(
        self,
        key: str,
        title: str,
    ) -> QFrame:
        """创建紧凑型统计卡片。"""

        card = QFrame()

        card.setObjectName(
            "statCard"
        )

        layout = QVBoxLayout(card)

        layout.setContentsMargins(
            12, 6, 12, 6
        )

        layout.setSpacing(2)

        name = QLabel(title)

        name.setObjectName(
            "subtitle"
        )

        value = QLabel("—")

        value.setObjectName(
            "statValue"
        )

        value.setStyleSheet(
            "font-size: 20px;"
            "font-weight: bold;"
        )

        layout.addWidget(name)

        layout.addWidget(value)

        self.stat_labels[key] = value

        return card

    def _build_chart_toolbar(
        self,
        layout: QVBoxLayout,
    ) -> None:
        """创建图表类型和统计指标选择栏。"""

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

        toolbar = QHBoxLayout()

        toolbar.setSpacing(8)

        toolbar.addWidget(
            self.chart_combo,
            2,
        )

        toolbar.addWidget(
            self.metric_combo,
            2,
        )

        toolbar.addWidget(
            self.size_combo,
            2,
        )

        toolbar.addWidget(
            self.fullscreen_button,
            1,
        )

        layout.addLayout(toolbar)

    def _build_content(
        self,
        layout: QVBoxLayout,
    ) -> None:
        """创建图表和可调整的数据表区域。"""

        self.chart_view.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        self.chart_view.setRenderHint(
            QPainter.RenderHint.TextAntialiasing
        )

        self.chart_view.setMinimumHeight(
            260
        )

        self.chart_view.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self._build_table()

        table_panel = QWidget()

        table_layout = QVBoxLayout(
            table_panel
        )

        table_layout.setContentsMargins(
            0, 0, 0, 0
        )

        table_layout.setSpacing(4)

        header = QHBoxLayout()

        title = QLabel("实验数据明细")

        title.setStyleSheet(
            "font-size: 14px;"
            "font-weight: bold;"
        )

        self.record_label.setObjectName(
            "subtitle"
        )

        header.addWidget(title)

        header.addStretch()

        header.addWidget(
            self.record_label
        )

        table_layout.addLayout(header)

        table_layout.addWidget(
            self.table,
            1,
        )

        self.splitter.setHandleWidth(6)

        self.splitter.setChildrenCollapsible(
            False
        )

        self.splitter.addWidget(
            self.chart_view
        )

        self.splitter.addWidget(
            table_panel
        )

        self.splitter.setStretchFactor(
            0, 3
        )

        self.splitter.setStretchFactor(
            1, 2
        )

        self.splitter.setSizes(
            [420, 200]
        )

        layout.addWidget(
            self.splitter,
            1,
        )

    def _build_table(self) -> None:
        """初始化紧凑型实验数据表格。"""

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

        self.table.setWordWrap(False)

        self.table.setMinimumHeight(90)

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        header = self.table.verticalHeader()

        header.setVisible(False)

        header.setMinimumSectionSize(22)

        header.setDefaultSectionSize(26)

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.Fixed
        )

        self.table.setSortingEnabled(True)

    def _connect_signals(self) -> None:
        """集中管理界面信号与槽。"""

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

        self.toggle_stats_button.clicked.connect(
            self._toggle_stats
        )

        self.fullscreen_button.clicked.connect(
            self._open_fullscreen
        )

    # ==================== 页面交互 ====================

    @Slot()
    def _toggle_stats(self) -> None:
        """展开或收起统计信息。"""

        if self.stats_panel.isHidden():

            self.stats_panel.show()

            self.toggle_stats_button.setText(
                "收起统计 ▲"
            )

        else:

            self.stats_panel.hide()

            self.toggle_stats_button.setText(
                "展开统计 ▼"
            )

    @Slot()
    def _update_mode(self) -> None:
        """根据实验模式显示文件选择区域。"""

        is_file = (
            self.mode_combo.currentData()
            == "file"
        )

        self.file_row.setVisible(
            is_file
        )

        self.run_button.setToolTip(
            "使用指定文件的实际字节频率表"
            if is_file
            else "测试 8、16、32、64、128、256 种符号"
        )

    @Slot()
    def _select_file(self) -> None:
        """选择单文件性能实验文本。"""

        if self.is_busy():
            return

        filename, _ = QFileDialog.getOpenFileName(
            self,
            "选择实验文本",
            str(Path.cwd()),
            "文本文件 (*.txt)",
        )

        if filename:

            self.file_edit.setText(
                filename
            )

    # ==================== 实验任务管理 ====================

    @Slot()
    def _start_benchmark(self) -> None:
        """检查参数并启动后台实验线程。"""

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
                or source.suffix.lower()
                != ".txt"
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

        self.status_label.setText(
            "正在准备实验数据……"
        )

        self.busy_changed.emit(True)

        self.worker.start()

    def _set_busy(
        self,
        busy: bool,
    ) -> None:
        """统一管理任务期间的控件状态。"""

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

            widget.setEnabled(
                not busy
            )

        has_results = (
            not busy
            and bool(self.results)
        )

        self.export_button.setEnabled(
            has_results
        )

        self.image_button.setEnabled(
            has_results
        )

        self.fullscreen_button.setEnabled(
            has_results
        )

        self.size_combo.setEnabled(
            has_results
            and self.chart_combo.currentData()
            == "bar"
        )

        self.run_button.setText(
            "正在实验……"
            if busy
            else "开始实验"
        )

    def _clear_results(self) -> None:
        """清除旧实验结果。"""

        self.results.clear()

        self.table.setRowCount(0)

        self.record_label.setText(
            "共 0 条记录"
        )

        self.source_label.setText(
            "数据来源：暂无数据"
        )

        self.source_label.setStyleSheet("")

        self.size_combo.blockSignals(True)

        self.size_combo.clear()

        self.size_combo.blockSignals(False)

        for label in self.stat_labels.values():

            label.setText("—")

        self.progress_bar.setValue(0)

        self._update_chart()

        self._set_busy(
            self.is_busy()
        )

    @Slot(str)
    def _show_error(
        self,
        message: str,
    ) -> None:
        """显示后台实验异常。"""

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
        """恢复界面并释放线程对象。"""

        if self.worker is not None:

            self.worker.deleteLater()

            self.worker = None

        self._set_busy(False)

        self.busy_changed.emit(False)

    def is_busy(self) -> bool:
        """判断是否存在尚未结束的实验任务。"""

        return self.worker is not None

    # ==================== 实验结果展示 ====================

    @Slot(object)
    def _show_live_results(
        self,
        results: list[BenchmarkResult],
    ) -> None:
        """显示本次真实实验数据。"""

        self._display_results(
            results,
            verified=True,
        )

    def _display_results(
        self,
        results: list[BenchmarkResult],
        verified: bool,
    ) -> None:
        """统一展示实时和历史实验结果。"""

        if not results:

            raise ValueError(
                "没有可展示的实验数据"
            )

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

        self.stat_labels["integrity"].setText(
            "通过"
            if verified
            else "未复验"
        )

        if verified:

            self.source_label.setText(
                "数据来源：实时实验"
            )

            self.source_label.setStyleSheet(
                "color: #65b99b;"
                "font-size: 12px;"
            )

        else:

            self.source_label.setText(
                "数据来源：历史 CSV"
            )

            self.source_label.setStyleSheet(
                "color: #e9b65a;"
                "font-size: 12px;"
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
            else "历史数据导入完成"
        )

        self.status_label.setText(
            f"{source} | "
            f"最大规模：{max(sizes)} 种符号 | "
            f"平均耗时最短："
            f"{QUEUE_NAMES[fastest.queue_type]} "
            f"({fastest.mean_ms:.6f} ms)"
        )

    def _fill_table(self) -> None:
        """填充支持数值排序的实验表格。"""

        self.table.setSortingEnabled(
            False
        )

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
                result.mean_ms,
                result.median_ms,
                result.min_ms,
                result.max_ms,
            )

            for column, value in enumerate(
                values
            ):

                item = QTableWidgetItem()

                display_value = (
                    round(value, 6)
                    if isinstance(value, float)
                    else value
                )

                item.setData(
                    Qt.ItemDataRole.DisplayRole,
                    display_value,
                )

                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                item.setToolTip(
                    str(value)
                )

                self.table.setItem(
                    index,
                    column,
                    item,
                )

        self.table.setSortingEnabled(
            True
        )

        self.table.sortItems(
            0,
            Qt.SortOrder.AscendingOrder,
        )

        self.record_label.setText(
            f"共 {len(self.results)} 条记录"
        )

    # ==================== 图表创建 ====================

    def _create_chart(self) -> QChart:
        """创建统一深色主题的性能图表。"""

        chart = QChart()

        chart.setTheme(
            QChart.ChartTheme.ChartThemeDark
        )

        chart.setBackgroundBrush(
            QColor(CHART_BACKGROUND)
        )

        chart.setBackgroundRoundness(5)

        chart.setMargins(
            QMargins(10, 8, 10, 8)
        )

        chart.layout().setContentsMargins(
            0, 0, 0, 0
        )

        chart.setTitleBrush(
            QColor(TEXT_COLOR)
        )

        title_font = QFont(
            "Microsoft YaHei UI"
        )

        title_font.setPixelSize(15)

        title_font.setBold(True)

        chart.setTitleFont(
            title_font
        )

        chart.setAnimationOptions(
            QChart.AnimationOption.NoAnimation
        )

        chart.setPlotAreaBackgroundVisible(
            True
        )

        chart.setPlotAreaBackgroundBrush(
            QColor(PLOT_BACKGROUND)
        )

        legend_font = QFont(
            "Microsoft YaHei UI"
        )

        legend_font.setPixelSize(12)

        chart.legend().setFont(
            legend_font
        )

        chart.legend().setAlignment(
            Qt.AlignmentFlag.AlignBottom
        )

        chart.legend().setLabelColor(
            QColor(TEXT_COLOR)
        )

        return chart

    def _style_axes(
        self,
        chart: QChart,
    ) -> None:
        """统一坐标轴字体和颜色。"""

        label_font = QFont(
            "Microsoft YaHei UI"
        )

        label_font.setPixelSize(11)

        title_font = QFont(
            "Microsoft YaHei UI"
        )

        title_font.setPixelSize(12)

        for axis in chart.axes():

            axis.setLabelsFont(
                label_font
            )

            axis.setTitleFont(
                title_font
            )

            axis.setLabelsColor(
                QColor(AXIS_COLOR)
            )

            axis.setTitleBrush(
                QColor(TEXT_COLOR)
            )

            axis.setGridLineColor(
                QColor(GRID_COLOR)
            )

            axis.setLinePenColor(
                QColor("#777b85")
            )

    def _create_y_axis(
        self,
        maximum: float,
        headroom: float = 1.15,
    ) -> QValueAxis:
        """根据实际耗时设置纵坐标范围和精度。"""

        axis = QValueAxis()

        axis.setTitleText(
            "建树耗时 (ms)"
        )

        upper = max(
            0.000001,
            maximum * headroom,
        )

        axis.setRange(
            0,
            upper,
        )

        axis.setTickCount(5)

        axis.applyNiceNumbers()

        upper = axis.max()

        if upper < 0.001:

            axis.setLabelFormat("%.7f")

        elif upper < 0.01:

            axis.setLabelFormat("%.5f")

        elif upper < 0.1:

            axis.setLabelFormat("%.4f")

        elif upper < 1:

            axis.setLabelFormat("%.3f")

        else:

            axis.setLabelFormat("%.2f")

        return axis

    def _build_current_chart(self) -> QChart:
        """根据当前实验数据构建独立图表。"""

        chart = self._create_chart()

        if not self.results:

            chart.setTitle(
                "暂无实验数据"
            )

            chart.legend().hide()

            return chart

        metric = str(
            self.metric_combo.currentData()
        )

        chart_type = (
            self.chart_combo.currentData()
        )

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

        self._style_axes(chart)

        return chart

    @Slot()
    def _update_chart(self) -> None:
        """重新生成当前显示的性能图表。"""

        is_bar = (
            self.chart_combo.currentData()
            == "bar"
        )

        self.size_combo.setVisible(
            is_bar
        )

        self.size_combo.setEnabled(
            is_bar
            and bool(self.results)
            and not self.is_busy()
        )

        chart = self._build_current_chart()

        old_chart = self.chart_view.chart()

        self.chart_view.setChart(chart)

        if old_chart is not None:

            old_chart.deleteLater()

    # ==================== 折线图 ====================

    def _draw_line_chart(
        self,
        chart: QChart,
        metric: str,
    ) -> None:
        """绘制不同符号规模下的性能趋势。"""

        chart.setTitle(
            "建树性能趋势 — "
            + self.metric_combo.currentText()
        )

        sizes = sorted({
            row.symbol_count
            for row in self.results
        })

        series_list: list[
            QLineSeries
        ] = []

        for name in QUEUE_TYPES:

            series = QLineSeries()

            series.setName(
                QUEUE_NAMES[name]
            )

            series.setPointsVisible(
                True
            )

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

            # 添加到图表之后设置颜色，
            # 避免主题覆盖自定义样式。
            series.setPen(
                QPen(
                    QColor(QUEUE_COLORS[name]),
                    2.5,
                )
            )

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

            axis_x.setTickCount(3)

        else:

            axis_x.setRange(
                0,
                max(sizes),
            )

            axis_x.setTickCount(5)

        maximum = max(
            getattr(row, metric)
            for row in self.results
        )

        axis_y = self._create_y_axis(
            maximum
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

    # ==================== 柱状图 ====================

    def _draw_bar_chart(
        self,
        chart: QChart,
        metric: str,
    ) -> None:
        """绘制指定符号规模的三种队列耗时。"""

        size = self.size_combo.currentData()

        if size is None:

            chart.setTitle(
                "请选择实验规模"
            )

            return

        chart.setTitle(
            f"{size} 种符号 — "
            + self.metric_combo.currentText()
        )

        series = QBarSeries()

        series.setBarWidth(0.65)

        values: list[float] = []

        bar_sets: list[
            tuple[str, QBarSet]
        ] = []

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

            bar.append(value)

            series.append(bar)

            bar_sets.append(
                (name, bar)
            )

        if not values:
            return

        chart.addSeries(series)

        for name, bar in bar_sets:

            bar.setColor(
                QColor(QUEUE_COLORS[name])
            )

            bar.setLabelColor(
                QColor(TEXT_COLOR)
            )

            font = QFont(
                "Microsoft YaHei UI"
            )

            font.setPixelSize(11)

            bar.setLabelFont(font)

        series.setLabelsVisible(True)

        series.setLabelsFormat("@value")

        series.setLabelsPrecision(5)

        series.setLabelsPosition(
            QBarSeries.LabelsPosition
            .LabelsOutsideEnd
        )

        axis_x = QBarCategoryAxis()

        axis_x.append([
            f"{size} 种符号"
        ])

        axis_y = self._create_y_axis(
            max(values),
            headroom=1.25,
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

    # ==================== 全屏图表 ====================

    @Slot()
    def _open_fullscreen(self) -> None:
        """使用独立图表对象进行全屏查看。"""

        if (
            not self.results
            or self.is_busy()
        ):
            return

        chart = self._build_current_chart()

        description = (
            self.source_label.text()
            + " | "
            + self.metric_combo.currentText()
            + " | 单位：ms"
        )

        dialog = FullscreenChartDialog(
            chart,
            description,
            self,
        )

        try:

            dialog.showFullScreen()

            dialog.exec()

        finally:

            dialog.deleteLater()

    # ==================== CSV 导入导出 ====================

    @Slot()
    def _import_csv(self) -> None:
        """导入并验证历史实验数据。"""

        if self.is_busy():
            return

        filename, _ = QFileDialog.getOpenFileName(
            self,
            "导入性能实验数据",
            str(
                Path.cwd() / "experiments"
            ),
            "CSV 文件 (*.csv)",
        )

        if not filename:
            return

        try:

            results = load_benchmark_csv(
                Path(filename)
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

    @Slot()
    def _export_csv(self) -> None:
        """导出全部性能实验数据。"""

        if (
            not self.results
            or self.is_busy()
        ):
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

            target = target.with_suffix(
                ".csv"
            )

        try:

            save_benchmark_csv(
                target,
                self.results,
            )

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

    # ==================== 高清 PNG 导出 ====================

    @Slot()
    def _export_image(self) -> None:
        """独立渲染性能图表并导出高清 PNG。"""

        if (
            not self.results
            or self.is_busy()
        ):
            return

        chart_type = (
            self.chart_combo.currentData()
        )

        default_name = (
            "benchmark_line.png"
            if chart_type == "line"
            else "benchmark_bar.png"
        )

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "导出高清性能图表",
            default_name,
            "PNG 图片 (*.png)",
        )

        if not filename:
            return

        target = Path(filename)

        if target.suffix.lower() != ".png":

            target = target.with_suffix(
                ".png"
            )

        if target.exists():

            QMessageBox.warning(
                self,
                "文件已存在",
                "请选择其他保存文件名。",
            )

            return

        chart = self._build_current_chart()

        export_view = QChartView(chart)

        logical_width = 1200
        logical_height = 720

        scale = 2

        width = logical_width * scale
        height = logical_height * scale

        image = QImage(
            width,
            height,
            QImage.Format.Format_ARGB32,
        )

        if image.isNull():

            export_view.deleteLater()

            QMessageBox.warning(
                self,
                "导出失败",
                "无法分配图片内存。",
            )

            return

        image.fill(
            QColor(CHART_BACKGROUND)
        )

        painter = QPainter()

        try:

            export_view.resize(
                logical_width,
                logical_height,
            )

            export_view.ensurePolished()

            chart.resize(
                logical_width,
                logical_height,
            )

            chart.layout().activate()

            if not painter.begin(image):

                raise RuntimeError(
                    "无法初始化图表渲染器"
                )

            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            painter.setRenderHint(
                QPainter.RenderHint.TextAntialiasing
            )

            export_view.scene().render(
                painter,
                QRectF(
                    0, 0,
                    width, height,
                ),
                chart.sceneBoundingRect(),
                Qt.AspectRatioMode.KeepAspectRatio,
            )

        except Exception as error:

            QMessageBox.warning(
                self,
                "导出失败",
                str(error),
            )

            return

        finally:

            if painter.isActive():

                painter.end()

            export_view.deleteLater()

        try:

            # 使用独占创建模式保护已有图片。
            # 先在内存中完成 PNG 编码。
            from PySide6.QtCore import (
                QByteArray,
                QBuffer,
                QIODevice,
            )

            content = QByteArray()

            buffer = QBuffer(content)

            if not buffer.open(
                QIODevice.OpenModeFlag.WriteOnly
            ):

                raise OSError(
                    "无法初始化图片缓冲区"
                )

            try:

                if not image.save(
                    buffer,
                    "PNG",
                ):

                    raise OSError(
                        "PNG 图片编码失败"
                    )

            finally:

                buffer.close()

            with target.open("xb") as file:

                file.write(bytes(content))

            QMessageBox.information(
                self,
                "导出成功",
                f"性能图表已保存至：\n"
                f"{target}\n\n"
                f"图片尺寸：{width} × {height}",
            )

        except OSError as error:

            QMessageBox.warning(
                self,
                "导出失败",
                str(error),
            )
