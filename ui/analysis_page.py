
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
)

from main import read_text
from codfile import read_cod
from huffman import build_tree, build_codes


@dataclass(frozen=True)
class SymbolInfo:
    """保存单个字节符号的编码分析结果。"""

    symbol: int
    frequency: int
    probability: float
    code: str
    length: int


@dataclass(frozen=True)
class AnalysisResult:
    """保存一次完整的哈夫曼编码分析结果。"""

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

    # 中文等多字节字符不能将单个 UTF-8 字节直接显示为汉字。
    return f"0x{symbol:02X}"


def analyze_file(
    source: Path,
    queue_type: str = "heap",
) -> AnalysisResult:
    """读取频率信息并计算哈夫曼编码相关统计指标。"""

    suffix = source.suffix.lower()

    if suffix == ".txt":
        freqs = dict(Counter(read_text(source)))

    elif suffix == ".cod":
        # 分析编码结构只需要频率表，无须完整解压文件。
        cod = read_cod(source)
        freqs = cod.freqs

    else:
        raise ValueError("仅支持 TXT 和 COD 文件")

    total = sum(freqs.values())

    start = perf_counter_ns()

    root = build_tree(freqs, queue_type)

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

        entropy -= probability * log2(probability)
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

    # 单叶节点的树路径长度为零，但实际编码约定使用一位 0。
    weighted_path_length = (
        encoded_bits
        if len(freqs) > 1
        else 0
    )

    # 默认按频率降序排列，频率相同时按字节值升序排列。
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


class AnalysisWorker(QThread):
    """在后台执行编码分析，避免阻塞图形界面。"""

    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        source: Path,
        queue_type: str,
    ) -> None:
        """初始化分析任务参数。"""
        super().__init__()

        self.source = source
        self.queue_type = queue_type

    def run(self) -> None:
        """执行分析，通过信号返回结果或异常。"""

        try:
            result = analyze_file(
                self.source,
                self.queue_type,
            )

            self.succeeded.emit(result)

        except Exception as error:
            self.failed.emit(str(error))


class AnalysisPage(QWidget):
    """编码频率表及理论统计指标展示页面。"""

    busy_changed = Signal(bool)

    def __init__(self) -> None:
        """初始化分析页面及任务状态。"""

        super().__init__()

        self.worker: AnalysisWorker | None = None
        self.result: AnalysisResult | None = None

        self.input_edit = QLineEdit()
        self.browse_button = QPushButton("浏览文件")
        self.queue_combo = QComboBox()

        self.run_button = QPushButton("开始分析")
        self.export_button = QPushButton("导出 CSV")

        self.progress_bar = QProgressBar()
        self.table = QTableWidget()

        self.status_label = QLabel(
            "请选择需要分析的 TXT 或 COD 文件。"
        )

        self.stat_labels: dict[str, QLabel] = {}

        self._build_ui()

    def _build_ui(self) -> None:
        """构建文件选择、统计卡片及编码表布局。"""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(12)

        title = QLabel("编码分析")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        description = QLabel(
            "分析字节符号频率、编码映射及哈夫曼编码效率"
        )
        description.setObjectName("pageDescription")
        layout.addWidget(description)

        layout.addSpacing(8)

        # 文件选择
        layout.addWidget(QLabel("分析文件"))

        self.input_edit.setPlaceholderText(
            "请选择 TXT 文本或 COD 压缩文件"
        )

        self.browse_button.clicked.connect(
            self._select_file
        )

        input_row = QHBoxLayout()

        input_row.addWidget(self.input_edit, 1)
        input_row.addWidget(self.browse_button)

        layout.addLayout(input_row)

        # 数据结构选择
        layout.addWidget(QLabel("优先队列实现"))

        self.queue_combo.addItem(
            "二叉最小堆（推荐）— O(n log n)",
            "heap",
        )

        self.queue_combo.addItem(
            "无序顺序表 — O(n²)",
            "list",
        )

        self.queue_combo.addItem(
            "有序单链表 — O(n²)",
            "linked",
        )

        layout.addWidget(self.queue_combo)

        # 操作按钮
        self.run_button.setObjectName("primaryButton")

        self.run_button.clicked.connect(
            self._start_analysis
        )

        self.export_button.clicked.connect(
            self._export_csv
        )

        self.export_button.setEnabled(False)

        button_row = QHBoxLayout()

        button_row.addWidget(self.run_button, 3)
        button_row.addWidget(self.export_button, 1)

        layout.addLayout(button_row)

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        layout.addWidget(self.progress_bar)

        # 六项统计指标
        stats = [
            ("total", "原始字节数"),
            ("count", "不同符号数"),
            ("entropy", "信息熵"),
            ("average", "平均码长"),
            ("efficiency", "编码效率"),
            ("wpl", "带权路径长度"),
        ]

        grid = QGridLayout()
        grid.setSpacing(10)

        for i, (key, name) in enumerate(stats):
            card = self._create_stat_card(
                key,
                name,
            )

            grid.addWidget(
                card,
                i // 3,
                i % 3,
            )

        for column in range(3):
            grid.setColumnStretch(column, 1)

        layout.addLayout(grid)

        # 编码表
        table_title = QLabel("哈夫曼编码表")
        table_title.setStyleSheet(
            "font-size: 16px; font-weight: bold;"
        )

        layout.addWidget(table_title)

        self.table.setColumnCount(6)

        self.table.setHorizontalHeaderLabels([
            "字节值",
            "符号",
            "出现频率",
            "概率（%）",
            "哈夫曼编码",
            "码长",
        ])

        self.table.setAlternatingRowColors(True)

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.verticalHeader().setVisible(False)

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        header.setSectionResizeMode(
            4,
            QHeaderView.ResizeMode.Interactive,
        )

        self.table.setColumnWidth(4, 150)
        self.table.setSortingEnabled(True)

        layout.addWidget(self.table, 1)

        self.status_label.setObjectName(
            "pageDescription"
        )

        self.status_label.setWordWrap(True)

        layout.addWidget(self.status_label)

        # 文件或算法改变后，旧分析结果不再代表当前输入。
        self.input_edit.textChanged.connect(
            self._invalidate_result
        )

        self.queue_combo.currentIndexChanged.connect(
            self._invalidate_result
        )

    def _create_stat_card(
        self,
        key: str,
        title: str,
    ) -> QFrame:
        """创建统计指标卡片。"""

        card = QFrame()
        card.setObjectName("statCard")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 10, 14, 10)

        name = QLabel(title)
        name.setObjectName("subtitle")

        value = QLabel("—")
        value.setObjectName("statValue")

        layout.addWidget(name)
        layout.addWidget(value)

        self.stat_labels[key] = value

        return card

    @Slot()
    def _invalidate_result(self) -> None:
        """输入参数改变时清除已经失效的分析结果。"""

        self.result = None
        self.export_button.setEnabled(False)

        self.table.setRowCount(0)

        for label in self.stat_labels.values():
            label.setText("—")

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        self.status_label.setText(
            "请点击开始分析，生成当前文件的编码表。"
        )

    @Slot()
    def _select_file(self) -> None:
        """打开 TXT 和 COD 文件选择器。"""

        filename, _ = QFileDialog.getOpenFileName(
            self,
            "选择需要分析的文件",
            str(Path.cwd()),
            "支持的文件 (*.txt *.cod);;"
            "文本文件 (*.txt);;"
            "压缩文件 (*.cod)",
        )

        if filename:
            self.input_edit.setText(filename)

    @Slot()
    def _start_analysis(self) -> None:
        """检查输入并启动后台分析线程。"""

        if self.is_busy():
            return

        filename = self.input_edit.text().strip()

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

        self._set_busy(True)

        self.progress_bar.setRange(0, 0)

        self.status_label.setText(
            "正在统计频率并构建哈夫曼树……"
        )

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

        self.busy_changed.emit(True)

        self.worker.start()

    def _set_busy(self, busy: bool) -> None:
        """根据分析状态统一管理操作控件。"""

        self.run_button.setEnabled(not busy)
        self.browse_button.setEnabled(not busy)

        self.input_edit.setReadOnly(busy)
        self.queue_combo.setEnabled(not busy)

        self.export_button.setEnabled(
            not busy and self.result is not None
        )

        self.run_button.setText(
            "正在分析……"
            if busy
            else "开始分析"
        )

    @Slot(object)
    def _show_result(
        self,
        result: AnalysisResult,
    ) -> None:
        """将实际分析结果填入统计卡片和编码表。"""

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

        self._fill_table(result)

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)

        message = (
            f"分析完成 | 建树耗时：{result.tree_ms:.3f} ms"
            f" | 有效编码位数：{result.encoded_bits:,}"
        )

        if Path(result.source).suffix.lower() == ".cod":
            message += (
                "\n基于 COD 频率表分析，"
                "未执行完整译码及 CRC32 校验。"
            )

        if result.symbol_count == 1:
            message += (
                "\n单符号树的 WPL 为 0，"
                "实际编码按约定使用一位 0。"
            )

        self.status_label.setText(message)

    def _fill_table(
        self,
        result: AnalysisResult,
    ) -> None:
        """填充可按数值排序的哈夫曼编码表。"""

        # 填充数据期间关闭排序，防止行索引动态改变。
        self.table.setSortingEnabled(False)

        self.table.setRowCount(len(result.rows))

        for index, row in enumerate(result.rows):
            values = (
                row.symbol,
                display_symbol(row.symbol),
                row.frequency,
                round(row.probability * 100, 6),
                row.code,
                row.length,
            )

            for column, value in enumerate(values):
                item = QTableWidgetItem()

                # 使用真实数值类型，避免将数字按字符串顺序排序。
                item.setData(
                    Qt.ItemDataRole.DisplayRole,
                    value,
                )

                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                if column == 4:
                    item.setToolTip(row.code)

                self.table.setItem(
                    index,
                    column,
                    item,
                )

        self.table.setSortingEnabled(True)

        self.table.sortItems(
            2,
            Qt.SortOrder.DescendingOrder,
        )

    @Slot(str)
    def _show_error(
        self,
        message: str,
    ) -> None:
        """展示分析错误并清除无效结果。"""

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
        """释放线程对象并恢复控件状态。"""

        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None

        self._set_busy(False)

        self.busy_changed.emit(False)

    @Slot()
    def _export_csv(self) -> None:
        """将完整编码表导出为 UTF-8 CSV 文件。"""

        if self.result is None:
            return

        default_path = (
            Path(self.result.source)
            .with_suffix(".csv")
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
            target = target.with_suffix(".csv")

        try:
            # 独占创建模式用于避免覆盖已有实验数据。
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
        """判断分析线程是否尚未结束。"""

        return self.worker is not None
