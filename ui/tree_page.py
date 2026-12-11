
"""哈夫曼树可视化页面。"""

from collections import Counter
from pathlib import Path
from time import perf_counter_ns

from PySide6.QtCore import (
    Qt,
    QThread,
    Signal,
    Slot,
    QRectF,
)

from PySide6.QtGui import (
    QColor,
    QPen,
    QBrush,
    QFont,
    QPainter,
    QImage,
    QWheelEvent,
    QPainterPath,
    QKeySequence,
    QShortcut,
)

from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QFileDialog,
    QMessageBox,
    QGraphicsView,
    QGraphicsScene,
    QGraphicsItem,
    QGraphicsLineItem,
    QProgressBar,
    QDialog,
    QSizePolicy,
)

from ui.queue_options import populate_queue_combo
from ui.tree_options import populate_tree_combo
from services.file_service import read_frequencies
from services.analysis_service import display_symbol
from huffman import Node, build_tree
from array_tree import ArrayTree, build_array_tree
from ui.tree_options import ArrayNodeView
from ui.array_table import ArrayTableDialog

# ==================== 绘图配置 ====================

BACKGROUND_COLOR = "#17181b"

INTERNAL_FILL = "#314966"
INTERNAL_BORDER = "#6395dc"

LEAF_FILL = "#24483d"
LEAF_BORDER = "#65b99b"

SELECTED_FILL = "#64512d"
SELECTED_BORDER = "#e9b65a"

EDGE_COLOR = "#778391"
TEXT_COLOR = "#e5e7eb"

HORIZONTAL_SPACING = 180
VERTICAL_SPACING = 140


# ==================== 后台线程 ====================



class TreeWorker(QThread):
    """后台读取文件并构建哈夫曼树。"""

    succeeded = Signal(object, float)
    failed = Signal(str)

    def __init__(
        self,
        source: Path,
        queue_type: str,
        tree_type: str = "pointer",
    ) -> None:

        super().__init__()

        self.source = source
        self.queue_type = queue_type
        self.tree_type = tree_type

    def run(self) -> None:
        """调用公共业务服务并构建哈夫曼树。"""

        try:

            freqs = read_frequencies(
                self.source
            )

            start = perf_counter_ns()

            builder = build_array_tree if self.tree_type == "array" else build_tree
            root = builder(freqs, self.queue_type)

            elapsed_ms = (
                perf_counter_ns() - start
            ) / 1_000_000

            self.succeeded.emit(
                root,
                elapsed_ms,
            )

        except Exception as error:

            self.failed.emit(str(error))



# ==================== 图形视图 ====================


class TreeView(QGraphicsView):
    """支持缩放、拖动和自适应布局的树形视图。"""

    zoom_changed = Signal(float)

    def __init__(
        self,
        scene: QGraphicsScene,
    ) -> None:
        super().__init__(scene)

        self.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        self.setRenderHint(
            QPainter.RenderHint.TextAntialiasing
        )

        self.setDragMode(
            QGraphicsView.DragMode.ScrollHandDrag
        )

        self.setTransformationAnchor(
            QGraphicsView.ViewportAnchor.AnchorUnderMouse
        )

        self.setResizeAnchor(
            QGraphicsView.ViewportAnchor.AnchorViewCenter
        )

        self.setBackgroundBrush(
            QBrush(QColor(BACKGROUND_COLOR))
        )

        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self.setMinimumHeight(220)

        self.setStyleSheet(
            "border: 1px solid #393b40;"
            "border-radius: 6px;"
        )

    def wheelEvent(
        self,
        event: QWheelEvent,
    ) -> None:
        """通过滚轮调整缩放比例。"""

        delta = event.angleDelta().y()

        if delta == 0:
            super().wheelEvent(event)
            return

        factor = 1.2 ** (delta / 120)

        self.zoom(factor)

        event.accept()

    def zoom(self, factor: float) -> None:
        """限制缩放范围并更新缩放比例。"""

        scene = self.scene()

        if scene is None or not scene.items():
            return

        current = self.transform().m11()

        target = max(
            0.001,
            min(8.0, current * factor),
        )

        actual_factor = target / current

        self.scale(
            actual_factor,
            actual_factor,
        )

        self.zoom_changed.emit(
            self.transform().m11()
        )

    @Slot()
    def fit_tree(self) -> None:
        """将完整树结构适应当前窗口。"""

        scene = self.scene()

        if scene is None or not scene.items():
            return

        self.resetTransform()

        self.fitInView(
            scene.sceneRect(),
            Qt.AspectRatioMode.KeepAspectRatio,
        )

        self.zoom_changed.emit(
            self.transform().m11()
        )

    @Slot()
    def reset_zoom(self) -> None:
        """恢复原始绘图比例。"""

        self.resetTransform()

        self.zoom_changed.emit(
            self.transform().m11()
        )


# ==================== 图例 ====================


def create_legend() -> QWidget:
    """创建与真实节点配色一致的图例。"""

    widget = QWidget()

    layout = QHBoxLayout(widget)

    layout.setContentsMargins(
        0, 0, 0, 0
    )

    layout.setSpacing(12)

    legends = (
        ("● 内部节点", INTERNAL_BORDER),
        ("■ 叶子节点", LEAF_BORDER),
        ("━ 编码路径", SELECTED_BORDER),
    )

    for text, color in legends:

        label = QLabel(text)

        label.setStyleSheet(
            f"color: {color};"
            "font-size: 12px;"
        )

        layout.addWidget(label)

    return widget


# ==================== 全屏查看窗口 ====================


class FullscreenTreeDialog(QDialog):
    """共享原有场景的独立全屏树形查看窗口。"""

    def __init__(
        self,
        scene: QGraphicsScene,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.setWindowTitle(
            "Huffman Studio | 哈夫曼树全屏查看"
        )

        self.view = TreeView(scene)

        self.zoom_label = QLabel("100%")

        self.detail_label = QLabel(
            "点击节点查看编码路径"
        )

        self.detail_label.setWordWrap(True)

        self.detail_label.setStyleSheet(
            "background-color: #292b30;"
            "border: 1px solid #393b40;"
            "padding: 8px;"
            "border-radius: 5px;"
        )

        self._build_ui()

        self.escape_shortcut = QShortcut(
            QKeySequence("Esc"),
            self,
        )

        self.escape_shortcut.activated.connect(
            self.accept
        )

    def _build_ui(self) -> None:
        """创建全屏查看工具栏及绘图区。"""

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            20, 16, 20, 16
        )

        layout.setSpacing(10)

        toolbar = QHBoxLayout()

        title = QLabel("哈夫曼树 · 全屏查看")

        title.setObjectName("pageTitle")

        toolbar.addWidget(title)
        toolbar.addStretch()

        zoom_in = QPushButton("放大 +")
        zoom_out = QPushButton("缩小 −")
        fit_button = QPushButton("适应窗口")
        reset_button = QPushButton("原始比例")
        close_button = QPushButton("退出全屏")

        zoom_in.clicked.connect(
            lambda: self.view.zoom(1.2)
        )

        zoom_out.clicked.connect(
            lambda: self.view.zoom(1 / 1.2)
        )

        fit_button.clicked.connect(
            self.view.fit_tree
        )

        reset_button.clicked.connect(
            self.view.reset_zoom
        )

        close_button.clicked.connect(
            self.accept
        )

        toolbar.addWidget(zoom_out)
        toolbar.addWidget(self.zoom_label)
        toolbar.addWidget(zoom_in)
        toolbar.addWidget(fit_button)
        toolbar.addWidget(reset_button)
        toolbar.addWidget(close_button)

        layout.addLayout(toolbar)

        legend_row = QHBoxLayout()

        legend_row.addWidget(
            create_legend()
        )

        legend_row.addStretch()

        legend_row.addWidget(
            QLabel("滚轮缩放 · 拖动查看 · Esc 退出")
        )

        layout.addLayout(legend_row)

        layout.addWidget(
            self.view,
            1,
        )

        layout.addWidget(
            self.detail_label
        )

        self.view.zoom_changed.connect(
            self._update_zoom
        )

    @Slot(float)
    def _update_zoom(
        self,
        scale: float,
    ) -> None:
        self.zoom_label.setText(
            f"{scale * 100:.1f}%"
        )

    def showEvent(self, event) -> None:
        """窗口显示后自动适应全屏绘图区。"""

        super().showEvent(event)

        self.view.fit_tree()

    def set_detail(self, text: str) -> None:
        self.detail_label.setText(text)


# ==================== 哈夫曼树页面 ====================


class TreePage(QWidget):
    """哈夫曼树动态绘制及编码路径展示。"""

    busy_changed = Signal(bool)
    navigate_requested = Signal(str, str, str)
    navigate_with_tree_requested = Signal(str, str, str, str)

    def __init__(self) -> None:
        self.open_analysis_button = QPushButton(
            "查看编码分析"
        )
        self.open_analysis_button.setEnabled(False)
        super().__init__()

        self.worker: TreeWorker | None = None

        self.root: Node | ArrayNodeView | None = None
        self.array_tree: ArrayTree | None = None

        self.fullscreen_dialog: (
            FullscreenTreeDialog | None
        ) = None

        self.input_edit = QLineEdit()

        self.browse_button = QPushButton(
            "浏览文件"
        )

        self.queue_combo = QComboBox()
        self.tree_combo = QComboBox()

        self.run_button = QPushButton(
            "构建哈夫曼树"
        )

        self.export_button = QPushButton(
            "导出 PNG"
        )

        self.fullscreen_button = QPushButton(
            "全屏查看"
        )

        self.array_table_button = QPushButton("查看静态数组节点表")
        self.array_table_button.setEnabled(False)
        self.array_table_button.clicked.connect(self._open_array_table)

        self.progress_bar = QProgressBar()

        self.scene = QGraphicsScene(self)

        self.scene.setBackgroundBrush(
            QBrush(QColor(BACKGROUND_COLOR))
        )

        self.view = TreeView(self.scene)

        self.zoom_label = QLabel("100%")

        self.stat_labels: dict[str, QLabel] = {}

        self.node_items: dict[
            str, QGraphicsItem
        ] = {}

        self.edge_items: dict[
            str, QGraphicsLineItem
        ] = {}

        self.node_data: dict[str, Node | ArrayNodeView] = {}

        self.detail_label = QLabel(
            "点击树中的节点，查看权值及编码路径。"
        )

        self.status_label = QLabel(
            "请选择 TXT 或 COD 文件。"
        )

        self._build_ui()

        self.scene.selectionChanged.connect(
            self._on_node_selected
        )

    # ==================== 页面布局 ====================

    def _build_ui(self) -> None:
        """创建紧凑型树形可视化布局。"""

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            28, 22, 28, 18
        )

        layout.setSpacing(8)

        title = QLabel("哈夫曼树")

        title.setObjectName("pageTitle")

        layout.addWidget(title)

        description = QLabel(
            "动态展示哈夫曼二叉树、节点权值与编码路径"
        )

        description.setObjectName(
            "pageDescription"
        )

        layout.addWidget(description)

        # 文件选择区域。
        self.input_edit.setPlaceholderText(
            "请选择 TXT 或 COD 文件"
        )

        file_row = QHBoxLayout()

        file_row.addWidget(
            QLabel("输入文件")
        )

        file_row.addWidget(
            self.input_edit,
            1,
        )

        file_row.addWidget(
            self.browse_button
        )

        self.browse_button.clicked.connect(
            self._select_file
        )

        layout.addLayout(file_row)

        # 队列选择及操作按钮。
        populate_queue_combo(self.queue_combo)
        populate_tree_combo(self.tree_combo)
        tree_controls = QHBoxLayout()
        tree_controls.addWidget(QLabel("树存储方式"))
        tree_controls.addWidget(self.tree_combo, 1)
        layout.addLayout(tree_controls)

        self.run_button.setObjectName(
            "primaryButton"
        )

        self.run_button.clicked.connect(
            self._start_build
        )

        self.export_button.clicked.connect(
            self._export_image
        )

        self.export_button.setEnabled(False)

        controls = QHBoxLayout()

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
        controls.addWidget(
            self.open_analysis_button,
            1,
        )

        self.open_analysis_button.clicked.connect(
            self._navigate_analysis
        )

        layout.addLayout(controls)

        self.progress_bar.setRange(
            0, 100
        )

        self.progress_bar.setValue(0)

        layout.addWidget(
            self.progress_bar
        )

        # 树结构统计区域。
        stats = (
            ("leaves", "叶子节点"),
            ("nodes", "总节点数"),
            ("height", "树高（边数）"),
            ("wpl", "带权路径长度"),
        )

        stats_row = QHBoxLayout()

        stats_row.setSpacing(8)

        for key, name in stats:

            stats_row.addWidget(
                self._create_stat_card(
                    key,
                    name,
                ),
                1,
            )

        layout.addLayout(stats_row)

        # 图形操作工具栏。
        toolbar = QHBoxLayout()

        toolbar.addWidget(
            create_legend()
        )

        toolbar.addStretch()

        zoom_out = QPushButton("−")
        zoom_in = QPushButton("+")
        fit_button = QPushButton("适应窗口")
        reset_button = QPushButton("原始比例")

        self.zoom_label.setMinimumWidth(48)

        self.zoom_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        zoom_out.clicked.connect(
            lambda: self.view.zoom(1 / 1.2)
        )

        zoom_in.clicked.connect(
            lambda: self.view.zoom(1.2)
        )

        fit_button.clicked.connect(
            self.view.fit_tree
        )

        reset_button.clicked.connect(
            self.view.reset_zoom
        )

        self.fullscreen_button.clicked.connect(
            self._open_fullscreen
        )

        self.fullscreen_button.setEnabled(False)

        toolbar.addWidget(zoom_out)
        toolbar.addWidget(self.zoom_label)
        toolbar.addWidget(zoom_in)
        toolbar.addWidget(fit_button)
        toolbar.addWidget(reset_button)

        toolbar.addWidget(
            self.fullscreen_button
        )

        layout.addLayout(toolbar)

        array_row = QHBoxLayout()
        array_row.addWidget(self.array_table_button)
        array_row.addStretch()
        layout.addLayout(array_row)

        # 剩余空间优先分配给绘图区。
        layout.addWidget(
            self.view,
            1,
        )

        self.view.zoom_changed.connect(
            self._update_zoom
        )

        # 节点详情。
        self.detail_label.setWordWrap(True)

        self.detail_label.setStyleSheet(
            "background-color: #292b30;"
            "border: 1px solid #393b40;"
            "border-radius: 5px;"
            "padding: 8px;"
            "color: #dfe1e5;"
            "font-size: 12px;"
        )

        layout.addWidget(
            self.detail_label
        )

        self.status_label.setObjectName(
            "pageDescription"
        )

        self.status_label.setWordWrap(True)

        layout.addWidget(
            self.status_label
        )

        self.input_edit.textChanged.connect(
            self._invalidate_tree
        )

        self.queue_combo.currentIndexChanged.connect(
            self._invalidate_tree
        )
        self.tree_combo.currentIndexChanged.connect(self._invalidate_tree)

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

        name.setObjectName("subtitle")

        value = QLabel("—")

        value.setObjectName("statValue")

        value.setStyleSheet(
            "font-size: 20px;"
            "font-weight: bold;"
        )

        layout.addWidget(name)
        layout.addWidget(value)

        self.stat_labels[key] = value

        return card

    @Slot(float)
    def _update_zoom(
        self,
        scale: float,
    ) -> None:
        """显示当前实际缩放比例。"""

        self.zoom_label.setText(
            f"{scale * 100:.1f}%"
        )

    # ==================== 文件与任务管理 ====================

    @Slot()
    def _select_file(self) -> None:
        """选择用于构建哈夫曼树的文件。"""

        if self.is_busy():
            return

        filename, _ = QFileDialog.getOpenFileName(
            self,
            "选择分析文件",
            str(Path.cwd()),
            "支持的文件 (*.txt *.cod);;"
            "文本文件 (*.txt);;"
            "压缩文件 (*.cod)",
        )

        if filename:
            self.input_edit.setText(filename)

    @Slot()
    def _invalidate_tree(self) -> None:
        """清除已经失效的树及统计信息。"""

        self.root = None
        self.array_tree = None
        self.array_table_button.setEnabled(False)

        self.node_items.clear()
        self.edge_items.clear()
        self.node_data.clear()

        self.scene.clear()

        self.scene.setSceneRect(
            QRectF()
        )

        self.view.reset_zoom()

        self.export_button.setEnabled(False)

        self.fullscreen_button.setEnabled(False)

        for label in self.stat_labels.values():
            label.setText("—")

        self.progress_bar.setRange(
            0, 100
        )

        self.progress_bar.setValue(0)

        self.detail_label.setText(
            "点击树中的节点，查看权值及编码路径。"
        )

        self.status_label.setText(
            "请构建当前文件的哈夫曼树。"
        )
        self.open_analysis_button.setEnabled(False)

    @Slot()
    def _start_build(self) -> None:
        """检查参数并启动后台建树线程。"""

        if self.is_busy():
            return

        filename = (
            self.input_edit.text().strip()
        )

        if not filename:

            QMessageBox.warning(
                self,
                "提示",
                "请先选择输入文件。",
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
                "文件错误",
                "仅支持 TXT 和 COD 文件。",
            )

            return

        queue_type = str(
            self.queue_combo.currentData()
        )

        self._invalidate_tree()

        self.worker = TreeWorker(
            source,
            queue_type,
            str(self.tree_combo.currentData()),
        )

        self.worker.succeeded.connect(
            self._show_tree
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
        """管理后台任务期间的控件状态。"""

        self.input_edit.setReadOnly(busy)

        self.browse_button.setEnabled(
            not busy
        )

        self.queue_combo.setEnabled(
            not busy
        )
        self.tree_combo.setEnabled(not busy)
        self.array_table_button.setEnabled(not busy and self.array_tree is not None)

        self.run_button.setEnabled(
            not busy
        )

        self.run_button.setText(
            "正在构建……"
            if busy
            else "构建哈夫曼树"
        )

        has_tree = (
            not busy
            and self.root is not None
        )

        self.export_button.setEnabled(
            has_tree
        )

        self.fullscreen_button.setEnabled(
            has_tree
        )
        self.open_analysis_button.setEnabled(
            has_tree
        )

    # ==================== 树结构统计 ====================

    def _tree_stats(
        self,
        node: Node | ArrayNodeView | None,
        depth: int = 0,
    ) -> tuple[int, int, int, int]:
        """返回叶子数、节点数、最大深度与 WPL。"""

        if node is None:

            return 0, 0, -1, 0

        if node.is_leaf:

            return (
                1,
                1,
                depth,
                node.freq * depth,
            )

        left = self._tree_stats(
            node.left,
            depth + 1,
        )

        right = self._tree_stats(
            node.right,
            depth + 1,
        )

        return (
            left[0] + right[0],
            left[1] + right[1] + 1,
            max(left[2], right[2]),
            left[3] + right[3],
        )

    @Slot(object, float)
    def _show_tree(
        self,
        root: Node | ArrayTree | None,
        elapsed_ms: float,
    ) -> None:
        """显示哈夫曼树和统计结果。"""

        self.array_tree = root if isinstance(root, ArrayTree) else None
        if isinstance(root, ArrayTree):
            root = ArrayNodeView(root, root.root) if root.root >= 0 else None
        self.root = root

        leaves, nodes, height, wpl = (
            self._tree_stats(root)
        )

        self.stat_labels["leaves"].setText(
            str(leaves)
        )

        self.stat_labels["nodes"].setText(
            str(nodes)
        )

        self.stat_labels["height"].setText(
            str(height)
            if root is not None
            else "—"
        )

        self.stat_labels["wpl"].setText(
            f"{wpl:,}"
        )

        if root is None:

            self.detail_label.setText(
                "当前文件为空。"
            )

            self.status_label.setText(
                "空文件不包含符号，因此不会生成哈夫曼树。"
            )

        else:

            try:
                self._draw_tree(root)

            except Exception as error:
                self._show_error(str(error))
                return

            message = (
                f"建树完成 | "
                f"{'静态数组' if self.array_tree is not None else '链式存储'} | "
                f"根节点权值：{root.freq:,} | "
                f"建树耗时：{elapsed_ms:.3f} ms"
            )

            if root.is_leaf:

                message += (
                    " | 单符号编码为 0"
                )

            if (
                Path(self.input_edit.text().strip())
                .suffix.lower() == ".cod"
            ):

                message += (
                    "\n基于 COD 频率表重建，"
                    "未执行完整译码与 CRC32 校验。"
                )

            self.status_label.setText(
                message
            )

        self.progress_bar.setRange(
            0, 100
        )

        self.progress_bar.setValue(100)

    @Slot()
    def _open_array_table(self) -> None:
        """展示当前建树结果，不重新建树或转换存储结构。"""
        if self.is_busy() or self.array_tree is None:
            return
        dialog = ArrayTableDialog(self.array_tree, self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    # ==================== 树结构绘制 ====================

    def _draw_tree(self, root: Node | ArrayNodeView) -> None:
        """递归计算坐标并绘制哈夫曼树。"""

        self.node_items.clear()
        self.edge_items.clear()
        self.node_data.clear()

        self.scene.clear()

        positions: dict[
            str, tuple[float, float]
        ] = {}

        leaf_index = 0

        def place(
            node: Node | ArrayNodeView,
            depth: int,
            path: str,
        ) -> float:
            """递归计算节点坐标。"""

            nonlocal leaf_index

            y = depth * VERTICAL_SPACING

            if node.is_leaf:

                x = (
                    leaf_index
                    * HORIZONTAL_SPACING
                )

                leaf_index += 1

            else:

                child_positions: list[float] = []

                if node.left is not None:

                    child_positions.append(
                        place(
                            node.left,
                            depth + 1,
                            path + "0",
                        )
                    )

                if node.right is not None:

                    child_positions.append(
                        place(
                            node.right,
                            depth + 1,
                            path + "1",
                        )
                    )

                if not child_positions:

                    raise ValueError(
                        "内部节点缺少子树"
                    )

                x = (
                    sum(child_positions)
                    / len(child_positions)
                )

            positions[path] = (x, y)

            self.node_data[path] = node

            return x

        place(root, 0, "")

        # 绘制所有分支。
        for path, (x, y) in positions.items():

            if not path:
                continue

            parent_x, parent_y = (
                positions[path[:-1]]
            )

            edge = self.scene.addLine(
                parent_x,
                parent_y,
                x,
                y,
                QPen(
                    QColor(EDGE_COLOR),
                    2.5,
                ),
            )

            edge.setZValue(0)

            self.edge_items[path] = edge

            # 增大 0/1 分支标签。
            bit_font = QFont(
                "Consolas"
            )

            bit_font.setPixelSize(18)

            bit_font.setBold(True)

            bit_label = self.scene.addSimpleText(
                path[-1],
                bit_font,
            )

            bit_label.setBrush(
                QBrush(
                    QColor("#a5c9ff")
                )
            )

            bit_label.setPos(
                (parent_x + x) / 2 + 9,
                (parent_y + y) / 2 - 24,
            )

            bit_label.setZValue(1)

            bit_label.setAcceptedMouseButtons(
                Qt.MouseButton.NoButton
            )

        # 绘制节点。
        for path, (x, y) in positions.items():

            node = self.node_data[path]

            if node.is_leaf:

                self._draw_leaf(
                    node,
                    path,
                    x,
                    y,
                )

            else:

                self._draw_internal(
                    node,
                    path,
                    x,
                    y,
                )

        rect = (
            self.scene.itemsBoundingRect()
            .adjusted(
                -45, -45, 45, 45
            )
        )

        self.scene.setSceneRect(rect)

        self.view.fit_tree()

    def _draw_leaf(
        self,
        node: Node | ArrayNodeView,
        path: str,
        x: float,
        y: float,
    ) -> None:
        """绘制绿色圆角矩形叶子节点。"""

        rect = QRectF(
            x - 78,
            y - 35,
            156,
            70,
        )

        painter_path = QPainterPath()

        painter_path.addRoundedRect(
            rect,
            10,
            10,
        )

        shape = self.scene.addPath(
            painter_path,
            QPen(
                QColor(LEAF_BORDER),
                2,
            ),
            QBrush(
                QColor(LEAF_FILL)
            ),
        )

        symbol = display_symbol(
            node.symbol
        )

        short_symbols = {
            32: "SPACE",
            10: "LF",
            13: "CR",
        }

        symbol = short_symbols.get(
            node.symbol,
            symbol,
        )

        self._register_node(
            shape,
            node,
            path,
        )

        self._add_centered_text(
            symbol,
            x,
            y - 12,
            19,
            bold=True,
        )

        self._add_centered_text(
            f"权值: {node.freq:,}",
            x,
            y + 13,
            15,
        )

    def _draw_internal(
        self,
        node: Node | ArrayNodeView,
        path: str,
        x: float,
        y: float,
    ) -> None:
        """绘制蓝色圆形内部节点。"""

        shape = self.scene.addEllipse(
            x - 46,
            y - 46,
            92,
            92,
            QPen(
                QColor(INTERNAL_BORDER),
                2,
            ),
            QBrush(
                QColor(INTERNAL_FILL)
            ),
        )

        self._register_node(
            shape,
            node,
            path,
        )

        # 大权值节点采用略小的字体，减少溢出。
        text = f"{node.freq:,}"

        font_size = min(
            21,
            max(
                9,
                int(125 / max(1, len(text))),
            ),
        )

        self._add_centered_text(
            text,
            x,
            y,
            font_size,
            bold=True,
        )

    def _register_node(
        self,
        shape,
        node: Node | ArrayNodeView,
        path: str,
    ) -> None:
        """统一注册可选中的节点图元。"""

        shape.setZValue(2)

        shape.setFlag(
            QGraphicsItem.GraphicsItemFlag
            .ItemIsSelectable,
            True,
        )

        shape.setData(
            0,
            path,
        )

        shape.setToolTip(
            f"权值：{node.freq:,}\n"
            f"路径：{path or '根节点'}\n"
            f"深度：{len(path)}"
        )

        self.node_items[path] = shape

    def _add_centered_text(
        self,
        text: str,
        x: float,
        y: float,
        size: int,
        bold: bool = False,
    ) -> None:
        """在指定坐标绘制居中文本。"""

        font = QFont(
            "Microsoft YaHei UI"
        )

        font.setPixelSize(size)

        font.setBold(bold)

        label = self.scene.addSimpleText(
            text,
            font,
        )

        label.setBrush(
            QBrush(QColor(TEXT_COLOR))
        )

        bounds = label.boundingRect()

        label.setPos(
            x - bounds.width() / 2,
            y - bounds.height() / 2,
        )

        label.setZValue(3)

        label.setAcceptedMouseButtons(
            Qt.MouseButton.NoButton
        )

    # ==================== 节点选择与高亮 ====================

    def _reset_highlight(self) -> None:
        """恢复所有节点和分支的默认配色。"""

        for edge in self.edge_items.values():

            edge.setPen(
                QPen(
                    QColor(EDGE_COLOR),
                    2.5,
                )
            )

        for path, item in self.node_items.items():

            node = self.node_data[path]

            if node.is_leaf:

                fill = LEAF_FILL

                border = LEAF_BORDER

            else:

                fill = INTERNAL_FILL

                border = INTERNAL_BORDER

            item.setBrush(
                QBrush(QColor(fill))
            )

            item.setPen(
                QPen(
                    QColor(border),
                    2,
                )
            )

    @Slot()
    def _on_node_selected(self) -> None:
        """高亮选中节点及从根节点出发的完整路径。"""

        self._reset_highlight()

        selected_items = (
            self.scene.selectedItems()
        )

        if not selected_items:

            self._set_detail(
                "点击树中的节点，查看权值及编码路径。"
            )

            return

        selected = selected_items[0]

        path = selected.data(0)

        if not isinstance(path, str):
            return

        node = self.node_data.get(path)

        if node is None:
            return

        # 只遍历所选路径的前缀进行高亮。
        for depth in range(
            len(path) + 1
        ):

            prefix = path[:depth]

            item = self.node_items.get(
                prefix
            )

            if item is not None:

                item.setBrush(
                    QBrush(
                        QColor(SELECTED_FILL)
                    )
                )

                item.setPen(
                    QPen(
                        QColor(SELECTED_BORDER),
                        3,
                    )
                )

            edge = self.edge_items.get(
                prefix
            )

            if edge is not None:

                edge.setPen(
                    QPen(
                        QColor(SELECTED_BORDER),
                        4,
                    )
                )

        if node.is_leaf:

            symbol = display_symbol(
                node.symbol
            )

            code = path or "0"

            message = (
                f"叶子节点 | "
                f"符号：{symbol} | "
                f"字节值：{node.symbol} | "
                f"权值：{node.freq:,} | "
                f"编码：{code} | "
                f"码长：{len(code)} | "
                f"深度：{len(path)}"
            )

        else:

            message = (
                f"内部节点 | "
                f"权值：{node.freq:,} | "
                f"路径：{path or '根节点'} | "
                f"深度：{len(path)}"
            )

        self._set_detail(message)

    def _set_detail(
        self,
        message: str,
    ) -> None:
        """同步更新普通页面与全屏窗口的节点详情。"""

        self.detail_label.setText(
            message
        )

        if self.fullscreen_dialog is not None:

            self.fullscreen_dialog.set_detail(
                message
            )

    # ==================== 全屏查看 ====================

    @Slot()
    def _open_fullscreen(self) -> None:
        """打开共享同一个树形场景的全屏窗口。"""

        if self.root is None or self.is_busy():
            return

        dialog = FullscreenTreeDialog(
            self.scene,
            self,
        )

        self.fullscreen_dialog = dialog

        dialog.set_detail(
            self.detail_label.text()
        )

        try:

            dialog.showFullScreen()

            dialog.exec()

        finally:

            self.fullscreen_dialog = None

            # 仅销毁全屏视图，不销毁原场景。
            dialog.view.setScene(None)

            dialog.deleteLater()

    # ==================== PNG 图片导出 ====================

    @Slot()
    def _export_image(self) -> None:
        """将完整哈夫曼树导出为 PNG。"""

        if self.root is None or self.is_busy():
            return

        source = Path(
            self.input_edit.text().strip()
        )

        default_path = source.with_name(
            f"{source.stem}_tree.png"
        )

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "导出哈夫曼树",
            str(default_path),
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

        rect = self.scene.sceneRect()

        if rect.isEmpty():
            return

        # 默认提高绘图分辨率，
        # 同时限制边长及总像素数量。
        max_dimension = 8192

        max_pixels = 24_000_000

        scale = min(
            3.0,
            max_dimension / max(
                rect.width(),
                rect.height(),
            ),
            (
                max_pixels
                / (
                    rect.width()
                    * rect.height()
                )
            ) ** 0.5,
        )

        width = max(
            1,
            int(rect.width() * scale),
        )

        height = max(
            1,
            int(rect.height() * scale),
        )

        image = QImage(
            width,
            height,
            QImage.Format.Format_ARGB32,
        )

        if image.isNull():

            QMessageBox.warning(
                self,
                "导出失败",
                "无法分配图像内存。",
            )

            return

        image.fill(
            QColor(BACKGROUND_COLOR)
        )

        # 导出前清除选中状态，避免将选择框写入报告图片。
        selected_items = list(
            self.scene.selectedItems()
        )

        self.scene.clearSelection()

        painter = QPainter(image)

        try:

            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            painter.setRenderHint(
                QPainter.RenderHint.TextAntialiasing
            )

            self.scene.render(
                painter,
                QRectF(
                    0,
                    0,
                    width,
                    height,
                ),
                rect,
                Qt.AspectRatioMode.KeepAspectRatio,
            )

        finally:

            painter.end()

            # 恢复用户原来的选中节点。
            for item in selected_items:

                item.setSelected(True)

        if image.save(
            str(target),
            "PNG",
        ):

            QMessageBox.information(
                self,
                "导出成功",
                f"树结构图片已保存至：\n"
                f"{target}\n\n"
                f"图片尺寸：{width} × {height}",
            )

        else:

            QMessageBox.warning(
                self,
                "导出失败",
                "无法保存 PNG 图片。",
            )

    # ==================== 异常与线程管理 ====================

    @Slot(str)
    def _show_error(
        self,
        message: str,
    ) -> None:
        """展示建树失败信息。"""

        self._invalidate_tree()

        self.status_label.setText(
            f"建树失败：{message}"
        )

        QMessageBox.critical(
            self,
            "建树失败",
            message,
        )

    @Slot()
    def _on_finished(self) -> None:
        """释放线程对象并恢复操作控件。"""

        if self.worker is not None:

            self.worker.deleteLater()

            self.worker = None

        self._set_busy(False)

        self.busy_changed.emit(False)


    def is_busy(self) -> bool:
        """判断是否存在尚未结束的后台任务。"""

        return self.worker is not None

    def set_input_file(
        self,
        filename: str,
        queue_type: str = "heap",
        tree_type: str = "pointer",
    ) -> None:
        """接收其他页面传入的哈夫曼树分析文件。"""

        if self.is_busy():

            raise RuntimeError(
                "当前正在构建哈夫曼树。"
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

        tree_index = self.tree_combo.findData(tree_type)
        if tree_index >= 0:
            self.tree_combo.setCurrentIndex(tree_index)

        index = self.queue_combo.findData(
            queue_type
        )

        if index >= 0:

            self.queue_combo.setCurrentIndex(
                index
            )

        self._invalidate_tree()

        self.status_label.setText(
            "已接收其他页面传入的文件，"
            "请点击构建哈夫曼树。"
        )

    @Slot()
    def _navigate_analysis(self) -> None:
        """将当前建树文件传递给编码分析页面。"""

        if self.is_busy() or self.root is None:
            return

        source = Path(
            self.input_edit.text().strip()
        )

        if not source.is_file():

            QMessageBox.warning(
                self,
                "文件不存在",
                "当前文件可能已被移动或删除。",
            )

            self._invalidate_tree()

            return

        queue_type = str(self.queue_combo.currentData())
        tree_type = str(self.tree_combo.currentData())
        if tree_type == "pointer":
            self.navigate_requested.emit("analysis", str(source.absolute()), queue_type)
        else:
            self.navigate_with_tree_requested.emit("analysis", str(source.absolute()), queue_type, tree_type)

