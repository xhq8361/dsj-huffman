
"""哈夫曼编码分析页面。"""

import csv

from collections import Counter
from dataclasses import dataclass
from math import log2
from pathlib import Path
from time import perf_counter_ns

from PySide6.QtCore import Qt, QThread, Signal, Slot

from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QFrame,
    QFileDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QMessageBox,
    QProgressBar,
    QSplitter,
    QSizePolicy,
)

from main import read_text
from codfile import read_cod
from huffman import build_tree, build_codes


# ==================== 数据结构 ====================


@dataclass(frozen=True)
class SymbolInfo:
    """单个字节符号的编码分析结果。"""

    symbol: int
    frequency: int
    probability: float
    code: str
    length: int


@dataclass(frozen=True)
class AnalysisResult:
    """一次完整的哈夫曼编码分析结果。"""

    source: str
    total: int
    symbol_count: int
    entropy: float
    average_length: float
    efficiency: float
    weighted_path_length: int
    encoded_bits: int
    tree_ms: float
    rows: tuple[SymbolInfo, ...]


# ==================== 编码分析 ====================


def display_symbol(symbol: int) -> str:
    """将字节符号转换为可读形式。"""

    special = {
        0: "NUL",
        9: "TAB",
        10: "LF（换行）",
        13: "CR（回车）",
        32: "SPACE（空格）",
    }

    if symbol in special:
        return special[symbol]

    if 33 <= symbol <= 126:
        return chr(symbol)

    return f"0x{symbol:02X}"


def analyze_file(
    source: Path,
    queue_type: str = "heap",
) -> AnalysisResult:
    """读取频率信息并计算哈夫曼编码统计指标。"""

    suffix = source.suffix.lower()

    if suffix == ".txt":

        freqs = dict(
            Counter(read_text(source))
        )

    elif suffix == ".cod":

        freqs = read_cod(source).freqs

    else:

        raise ValueError(
            "仅支持 TXT 和 COD 文件"
        )

    total = sum(freqs.values())

    start = perf_counter_ns()

    root = build_tree(
        freqs,
        queue_type,
    )

    tree_ms = (
        perf_counter_ns() - start
    ) / 1_000_000

    codes = build_codes(root)

    rows: list[SymbolInfo] = []

    entropy = 0.0
    encoded_bits = 0

    for symbol, frequency in freqs.items():

        probability = frequency / total

        code = codes[symbol]

        length = len(code)

        entropy -= (
            probability * log2(probability)
        )

        encoded_bits += frequency * length

        rows.append(
            SymbolInfo(
                symbol=symbol,
                frequency=frequency,
                probability=probability,
                code=code,
                length=length,
            )
        )

    average_length = (
        encoded_bits / total
        if total
        else 0.0
    )

    efficiency = (
        entropy / average_length * 100
        if average_length
        else 0.0
    )

    # 单符号树的 WPL 为 0，
    # 实际编码按格式约定使用一位 0。
    weighted_path_length = (
        encoded_bits
        if len(freqs) > 1
        else 0
    )

    rows.sort(
        key=lambda row: (
            -row.frequency,
            row.symbol,
        )
    )

    return AnalysisResult(
        source=str(source),
        total=total,
        symbol_count=len(freqs),
        entropy=entropy,
        average_length=average_length,
        efficiency=efficiency,
        weighted_path_length=weighted_path_length,
        encoded_bits=encoded_bits,
        tree_ms=tree_ms,
        rows=tuple(rows),
    )


# ==================== 后台线程 ====================


class AnalysisWorker(QThread):
    """在后台执行编码分析。"""

    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        source: Path,
        queue_type: str,
    ) -> None:

        super().__init__()

        self.source = source
        self.queue_type = queue_type

    def run(self) -> None:
        """执行分析并返回结果。"""

        try:

            result = analyze_file(
                self.source,
                self.queue_type,
            )

            self.succeeded.emit(result)

        except Exception as error:

            self.failed.emit(str(error))


# ==================== 分析页面 ====================


class AnalysisPage(QWidget):
    """编码频率表与理论统计指标展示页面。"""

    busy_changed = Signal(bool)
    navigate_requested = Signal(str, str, str)
    def __init__(self) -> None:

        super().__init__()

        self.worker: AnalysisWorker | None = None

        self.result: AnalysisResult | None = None

        self.input_edit = QLineEdit()

        self.browse_button = QPushButton(
            "浏览文件"
        )

        self.queue_combo = QComboBox()

        self.run_button = QPushButton(
            "开始分析"
        )

        self.export_button = QPushButton(
            "导出 CSV"
        )

        self.progress_bar = QProgressBar()

        self.table = QTableWidget()

        self.stats_panel = QWidget()

        self.toggle_stats_button = QPushButton(
            "收起统计 ▲"
        )

        self.splitter = QSplitter(
            Qt.Orientation.Vertical
        )

        self.count_label = QLabel(
            "共 0 种符号"
        )

        self.status_label = QLabel(
            "请选择需要分析的 TXT 或 COD 文件。"
        )

        self.stat_labels: dict[str, QLabel] = {}

        self._saved_splitter_sizes: list[int] = []

        self.open_tree_button = QPushButton(
            "查看哈夫曼树"
        )

        self.open_tree_button.setEnabled(False)

        self._build_ui()

    # ==================== 页面布局 ====================

    def _build_ui(self) -> None:
        """构建紧凑型编码分析页面。"""

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            28, 22, 28, 18
        )

        layout.setSpacing(8)

        # 页面标题。
        title = QLabel("编码分析")

        title.setObjectName("pageTitle")

        layout.addWidget(title)

        description = QLabel(
            "分析字节符号频率、编码映射及哈夫曼编码效率"
        )

        description.setObjectName(
            "pageDescription"
        )

        layout.addWidget(description)

        layout.addSpacing(4)

        # 文件选择区域。
        file_row = QHBoxLayout()

        file_row.setSpacing(8)

        self.input_edit.setPlaceholderText(
            "请选择 TXT 文本或 COD 压缩文件"
        )

        self.browse_button.clicked.connect(
            self._select_file
        )

        file_row.addWidget(
            QLabel("分析文件")
        )

        file_row.addWidget(
            self.input_edit,
            1,
        )

        file_row.addWidget(
            self.browse_button
        )

        layout.addLayout(file_row)

        # 将队列选择与操作按钮合并到同一行。
        self.queue_combo.addItem(
            "二叉最小堆（推荐）",
            "heap",
        )

        self.queue_combo.addItem(
            "无序顺序表",
            "list",
        )

        self.queue_combo.addItem(
            "有序单链表",
            "linked",
        )

        self.queue_combo.setToolTip(
            "选择构建哈夫曼树使用的优先队列"
        )

        self.run_button.setObjectName(
            "primaryButton"
        )

        self.run_button.clicked.connect(
            self._start_analysis
        )

        self.export_button.clicked.connect(
            self._export_csv
        )

        self.export_button.setEnabled(False)

        controls = QHBoxLayout()

        controls.setSpacing(8)

        controls.addWidget(
            QLabel("优先队列")
        )

        controls.addWidget(
            self.queue_combo,
            3,
        )

        controls.addWidget(
            self.run_button,
            2,
        )

        controls.addWidget(
            self.export_button,
            1,
        )

        layout.addLayout(controls)

        # 任务进度条。
        self.progress_bar.setRange(0, 100)

        self.progress_bar.setValue(0)

        layout.addWidget(
            self.progress_bar
        )

        # 统计区域标题与折叠按钮。
        stats_header = QHBoxLayout()

        stats_title = QLabel(
            "编码统计信息"
        )

        stats_title.setStyleSheet(
            "font-size: 14px;"
            "font-weight: bold;"
        )

        stats_header.addWidget(
            stats_title
        )

        stats_header.addStretch()

        self.toggle_stats_button.clicked.connect(
            self._toggle_stats
        )

        self.toggle_stats_button.setToolTip(
            "收起统计区域，扩大编码表显示空间"
        )

        stats_header.addWidget(
            self.toggle_stats_button
        )

        layout.addLayout(stats_header)

        # 构建统计区域。
        self._build_stats()

        # 构建编码表区域。
        table_panel = self._build_table_panel()

        # 可拖动分隔器。
        self.splitter.addWidget(
            self.stats_panel
        )

        self.splitter.addWidget(
            table_panel
        )

        self.splitter.setChildrenCollapsible(
            False
        )

        self.splitter.setHandleWidth(6)

        # 剩余空间优先交给编码表。
        self.splitter.setStretchFactor(0, 0)

        self.splitter.setStretchFactor(1, 1)

        self.splitter.setSizes(
            [150, 400]
        )

        layout.addWidget(
            self.splitter,
            1,
        )

        # 底部状态说明。
        self.status_label.setObjectName(
            "pageDescription"
        )

        self.status_label.setWordWrap(
            True
        )

        layout.addWidget(
            self.status_label
        )

        # 参数变化后清除旧结果。
        self.input_edit.textChanged.connect(
            self._invalidate_result
        )

        self.queue_combo.currentIndexChanged.connect(
            self._invalidate_result
        )

    def _build_stats(self) -> None:
        """创建紧凑的六项统计卡片。"""

        grid = QGridLayout(
            self.stats_panel
        )

        grid.setContentsMargins(
            0, 0, 0, 0
        )

        grid.setSpacing(6)

        stats = [
            ("total", "原始字节数"),
            ("count", "不同符号数"),
            ("entropy", "信息熵"),
            ("average", "平均码长"),
            ("efficiency", "编码效率"),
            ("wpl", "带权路径长度"),
        ]

        for index, (key, name) in enumerate(
            stats
        ):

            card = self._create_stat_card(
                key,
                name,
            )

            grid.addWidget(
                card,
                index // 3,
                index % 3,
            )

        for column in range(3):

            grid.setColumnStretch(
                column,
                1,
            )

        self.stats_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )

    def _create_stat_card(
        self,
        key: str,
        title: str,
    ) -> QFrame:
        """创建紧凑型统计卡片。"""

        card = QFrame()

        card.setObjectName("statCard")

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

    def _build_table_panel(self) -> QWidget:
        """创建编码表及表格标题区域。"""

        panel = QWidget()

        layout = QVBoxLayout(panel)

        layout.setContentsMargins(
            0, 0, 0, 0
        )

        layout.setSpacing(6)

        header_row = QHBoxLayout()

        table_title = QLabel(
            "哈夫曼编码表"
        )

        table_title.setStyleSheet(
            "font-size: 15px;"
            "font-weight: bold;"
        )

        self.count_label.setObjectName(
            "subtitle"
        )

        header_row.addWidget(
            table_title
        )

        header_row.addStretch()

        header_row.addWidget(
            self.count_label
        )
        header_row.addWidget(
            self.open_tree_button
        )

        self.open_tree_button.clicked.connect(
            self._navigate_tree
        )

        layout.addLayout(
            header_row
        )

        # 初始化表格。
        self.table.setColumnCount(6)

        self.table.setHorizontalHeaderLabels([
            "字节值",
            "符号",
            "出现频率",
            "概率（%）",
            "哈夫曼编码",
            "码长",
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

        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode
            .ExtendedSelection
        )

        vertical_header = (
            self.table.verticalHeader()
        )

        vertical_header.setVisible(False)

        vertical_header.setMinimumSectionSize(
            22
        )

        vertical_header.setDefaultSectionSize(
            26
        )

        vertical_header.setSectionResizeMode(
            QHeaderView.ResizeMode.Fixed
        )

        header = (
            self.table.horizontalHeader()
        )

        header.setMinimumSectionSize(48)

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        # 编码列允许手动调整宽度。
        header.setSectionResizeMode(
            4,
            QHeaderView.ResizeMode.Interactive,
        )

        self.table.setColumnWidth(
            4,
            150,
        )

        self.table.setHorizontalScrollMode(
            QAbstractItemView.ScrollMode
            .ScrollPerPixel
        )

        self.table.setVerticalScrollMode(
            QAbstractItemView.ScrollMode
            .ScrollPerPixel
        )

        self.table.setSortingEnabled(
            True
        )

        self.table.setWordWrap(False)

        self.table.setMinimumHeight(160)

        self.table.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        layout.addWidget(
            self.table,
            1,
        )

        return panel

    # ==================== 统计区域折叠 ====================

    @Slot()
    def _toggle_stats(self) -> None:
        """展开或收起统计区域。"""

        if not self.stats_panel.isHidden():

            self._saved_splitter_sizes = (
                self.splitter.sizes()
            )

            self.stats_panel.hide()

            self.toggle_stats_button.setText(
                "展开统计 ▼"
            )

            self.toggle_stats_button.setToolTip(
                "展开编码统计信息"
            )

        else:

            self.stats_panel.show()

            self.toggle_stats_button.setText(
                "收起统计 ▲"
            )

            self.toggle_stats_button.setToolTip(
                "收起统计区域，扩大编码表显示空间"
            )

            if self._saved_splitter_sizes:

                self.splitter.setSizes(
                    self._saved_splitter_sizes
                )

            else:

                self.splitter.setSizes(
                    [150, 400]
                )

    # ==================== 文件与任务管理 ====================

    @Slot()
    def _select_file(self) -> None:
        """选择 TXT 或 COD 文件。"""

        if self.is_busy():
            return

        filename, _ = QFileDialog.getOpenFileName(
            self,
            "选择需要分析的文件",
            str(Path.cwd()),
            "支持的文件 (*.txt *.cod);;"
            "文本文件 (*.txt);;"
            "压缩文件 (*.cod)",
        )

        if filename:

            self.input_edit.setText(
                filename
            )

    @Slot()
    def _invalidate_result(self) -> None:
        self.open_tree_button.setEnabled(False)
        """清除已经失效的分析结果。"""

        self.result = None

        self.export_button.setEnabled(
            False
        )

        self.table.setRowCount(0)

        self.count_label.setText(
            "共 0 种符号"
        )

        for label in self.stat_labels.values():

            label.setText("—")

        self.progress_bar.setRange(
            0, 100
        )

        self.progress_bar.setValue(0)

        self.status_label.setText(
            "请点击开始分析，生成当前文件的编码表。"
        )

    @Slot()
    def _start_analysis(self) -> None:
        """检查输入并启动后台线程。"""

        if self.is_busy():
            return

        filename = (
            self.input_edit.text().strip()
        )

        if not filename:

            QMessageBox.warning(
                self,
                "提示",
                "请先选择需要分析的文件。",
            )

            return

        source = Path(filename)

        if not source.is_file():

            QMessageBox.warning(
                self,
                "文件错误",
                "输入文件不存在。",
            )

            return

        if source.suffix.lower() not in (
            ".txt",
            ".cod",
        ):

            QMessageBox.warning(
                self,
                "文件类型错误",
                "仅支持 TXT 和 COD 文件。",
            )

            return

        queue_type = str(
            self.queue_combo.currentData()
        )

        self._invalidate_result()

        self.worker = AnalysisWorker(
            source,
            queue_type,
        )

        self.worker.succeeded.connect(
            self._show_result
        )

        self.worker.failed.connect(
            self._show_error
        )

        self.worker.finished.connect(
            self._on_finished
        )

        self._set_busy(True)

        self.progress_bar.setRange(
            0, 0
        )

        self.status_label.setText(
            "正在统计频率并构建哈夫曼树……"
        )

        self.busy_changed.emit(True)

        self.worker.start()

    def _set_busy(self, busy: bool) -> None:
        """统一管理任务期间的控件状态。"""

        self.run_button.setEnabled(
            not busy
        )

        self.browse_button.setEnabled(
            not busy
        )

        self.input_edit.setReadOnly(
            busy
        )

        self.queue_combo.setEnabled(
            not busy
        )

        self.export_button.setEnabled(
            not busy
            and self.result is not None
        )

        self.run_button.setText(
            "正在分析……"
            if busy
            else "开始分析"
        )
        self.open_tree_button.setEnabled(
            not busy and self.result is not None
        )

    # ==================== 分析结果展示 ====================

    @Slot(object)
    def _show_result(
        self,
        result: AnalysisResult,
    ) -> None:
        """显示真实分析结果。"""

        self.result = result

        self.stat_labels["total"].setText(
            f"{result.total:,}"
        )

        self.stat_labels["count"].setText(
            str(result.symbol_count)
        )

        self.stat_labels["entropy"].setText(
            f"{result.entropy:.3f} bit"
            if result.total
            else "—"
        )

        self.stat_labels["average"].setText(
            f"{result.average_length:.3f} bit"
            if result.total
            else "—"
        )

        self.stat_labels["efficiency"].setText(
            f"{result.efficiency:.2f}%"
            if result.total
            else "—"
        )

        self.stat_labels["wpl"].setText(
            f"{result.weighted_path_length:,}"
        )

        self.count_label.setText(
            f"共 {result.symbol_count} 种符号"
        )

        self._fill_table(result)

        self.progress_bar.setRange(
            0, 100
        )

        self.progress_bar.setValue(
            100
        )

        message = (
            f"分析完成 | "
            f"建树耗时：{result.tree_ms:.3f} ms | "
            f"有效编码位数：{result.encoded_bits:,}"
        )

        if Path(result.source).suffix.lower() == ".cod":

            message += (
                "\n基于 COD 频率表分析，"
                "未执行完整译码及 CRC32 校验。"
            )

        if result.symbol_count == 1:

            message += (
                "\n单符号树的 WPL 为 0，"
                "实际编码使用一位 0。"
            )

        self.status_label.setText(
            message
        )

    def _fill_table(
        self,
        result: AnalysisResult,
    ) -> None:
        """填充可排序的哈夫曼编码表。"""

        self.table.setSortingEnabled(
            False
        )

        self.table.setRowCount(
            len(result.rows)
        )

        for index, row in enumerate(
            result.rows
        ):

            values = (
                row.symbol,
                display_symbol(row.symbol),
                row.frequency,
                round(row.probability * 100, 6),
                row.code,
                row.length,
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
            2,
            Qt.SortOrder.DescendingOrder,
        )

        self.table.scrollToTop()

    @Slot(str)
    def _show_error(
        self,
        message: str,
    ) -> None:
        """处理后台分析失败。"""

        self._invalidate_result()

        self.status_label.setText(
            f"分析失败：{message}"
        )

        QMessageBox.critical(
            self,
            "分析失败",
            message,
        )

    @Slot()
    def _on_finished(self) -> None:
        """释放线程并恢复界面操作。"""

        if self.worker is not None:

            self.worker.deleteLater()

            self.worker = None

        self._set_busy(False)

        self.busy_changed.emit(False)

    # ==================== CSV 导出 ====================

    @Slot()
    def _export_csv(self) -> None:
        """导出完整哈夫曼编码表。"""

        if self.result is None or self.is_busy():

            return

        source = Path(
            self.result.source
        )

        default_path = source.with_name(
            f"{source.stem}_analysis.csv"
        )

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "导出哈夫曼编码表",
            str(default_path),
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

            with target.open(
                "x",
                newline="",
                encoding="utf-8-sig",
            ) as file:

                writer = csv.writer(file)

                writer.writerow([
                    "字节值",
                    "符号",
                    "出现频率",
                    "出现概率",
                    "哈夫曼编码",
                    "码长",
                ])

                for row in self.result.rows:

                    writer.writerow([
                        row.symbol,
                        f"0x{row.symbol:02X}",
                        row.frequency,
                        f"{row.probability:.10f}",
                        row.code,
                        row.length,
                    ])

            QMessageBox.information(
                self,
                "导出成功",
                f"编码表已保存至：\n{target}",
            )

        except OSError as error:

            QMessageBox.warning(
                self,
                "导出失败",
                str(error),
            )

    def is_busy(self) -> bool:
        """判断是否存在尚未结束的后台任务。"""

        return self.worker is not None

    def set_input_file(
        self,
        filename: str,
        queue_type: str = "heap",
    ) -> None:
        """接收其他页面传入的分析文件。"""

        if self.is_busy():

            raise RuntimeError(
                "编码分析任务正在运行。"
            )

        source = Path(filename).absolute()

        if not source.is_file():

            raise FileNotFoundError(
                f"文件不存在：{source}"
            )

        if source.suffix.lower() not in (
            ".txt",
            ".cod",
        ):

            raise ValueError(
                "仅支持 TXT 和 COD 文件。"
            )

        self.input_edit.setText(
            str(source)
        )

        index = self.queue_combo.findData(
            queue_type
        )

        if index >= 0:

            self.queue_combo.setCurrentIndex(
                index
            )

        self._invalidate_result()

        self.status_label.setText(
            "已接收其他页面传入的文件，"
            "请点击开始分析。"
        )

    @Slot()
    def _navigate_tree(self) -> None:
        """将当前分析文件传递给哈夫曼树页面。"""

        if self.is_busy() or self.result is None:
            return

        source = Path(self.result.source)

        if not source.is_file():

            QMessageBox.warning(
                self,
                "文件不存在",
                "当前分析文件可能已被移动或删除。",
            )

            self._invalidate_result()

            return

        self.navigate_requested.emit(
            "tree",
            str(source.absolute()),
            str(self.queue_combo.currentData()),
        )

