
"""哈夫曼树可视化页面。"""

from collections import Counter
from pathlib import Path
from time import perf_counter_ns

from PySide6.QtCore import Qt, QThread, Signal, Slot
from PySide6.QtGui import (
    QColor,
    QPen,
    QBrush,
    QFont,
    QPainter,
    QImage,
    QWheelEvent,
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
)

from main import read_text
from codfile import read_cod
from huffman import Node, build_tree
from ui.analysis_page import display_symbol


class TreeWorker(QThread):
    """后台读取文件并构建哈夫曼树。"""

    succeeded = Signal(object, float)
    failed = Signal(str)

    def __init__(
        self,
        source: Path,
        queue_type: str,
    ) -> None:
        """初始化后台建树任务。"""

        super().__init__()

        self.source = source
        self.queue_type = queue_type

    def run(self) -> None:
        """构建真实哈夫曼树并返回建树耗时。"""

        try:
            suffix = self.source.suffix.lower()

            if suffix == ".txt":
                freqs = dict(
                    Counter(read_text(self.source))
                )

            elif suffix == ".cod":
                freqs = read_cod(self.source).freqs

            else:
                raise ValueError(
                    "仅支持 TXT 和 COD 文件"
                )

            start = perf_counter_ns()

            root = build_tree(
                freqs,
                self.queue_type,
            )

            elapsed_ms = (
                perf_counter_ns() - start
            ) / 1_000_000

            self.succeeded.emit(
                root,
                elapsed_ms,
            )

        except Exception as error:
            self.failed.emit(str(error))


class TreeView(QGraphicsView):
    """支持缩放与拖动的哈夫曼树图形视图。"""

    def __init__(
        self,
        scene: QGraphicsScene,
    ) -> None:
        """初始化图形场景及交互方式。"""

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
            QBrush(QColor("#17181b"))
        )

        self.setMinimumHeight(240)

        self.setStyleSheet(
            "border: 1px solid #393b40;"
            "border-radius: 6px;"
        )

    def wheelEvent(
        self,
        event: QWheelEvent,
    ) -> None:
        """使用鼠标滚轮控制树结构缩放。"""

        delta = event.angleDelta().y()

        if delta == 0:
            super().wheelEvent(event)
            return

        factor = 1.2 if delta > 0 else 1 / 1.2

        self.zoom(factor)

        event.accept()

    def zoom(self, factor: float) -> None:
        """在合理缩放范围内调整视图比例。"""

        current_scale = self.transform().m11()

        target_scale = current_scale * factor

        if 0.001 <= target_scale <= 8.0:
            self.scale(factor, factor)

    def fit_tree(self) -> None:
        """调整视图，使完整哈夫曼树适应窗口。"""

        scene = self.scene()

        if scene is None or not scene.items():
            return

        self.resetTransform()

        self.fitInView(
            scene.sceneRect(),
            Qt.AspectRatioMode.KeepAspectRatio,
        )


class TreePage(QWidget):
    """动态绘制哈夫曼树并展示节点信息。"""

    busy_changed = Signal(bool)

    def __init__(self) -> None:
        """初始化树结构页面及任务状态。"""

        super().__init__()

        self.worker: TreeWorker | None = None
        self.root: Node | None = None

        self.input_edit = QLineEdit()
        self.browse_button = QPushButton("浏览文件")

        self.queue_combo = QComboBox()

        self.run_button = QPushButton(
            "构建哈夫曼树"
        )

        self.export_button = QPushButton(
            "导出 PNG"
        )

        self.progress_bar = QProgressBar()

        self.scene = QGraphicsScene(self)
        self.view = TreeView(self.scene)

        self.stat_labels: dict[str, QLabel] = {}

        # 使用编码路径作为节点和分支的唯一标识。
        self.node_items: dict[
            str, QGraphicsItem
        ] = {}

        self.edge_items: dict[
            str, QGraphicsLineItem
        ] = {}

        self.node_data: dict[str, Node] = {}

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

    def _build_ui(self) -> None:
        """创建文件选择、统计区域及树形视图。"""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 20)
        layout.setSpacing(10)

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

        layout.addWidget(QLabel("输入文件"))

        self.input_edit.setPlaceholderText(
            "请选择 TXT 或 COD 文件"
        )

        self.browse_button.clicked.connect(
            self._select_file
        )

        file_row = QHBoxLayout()

        file_row.addWidget(self.input_edit, 1)
        file_row.addWidget(self.browse_button)

        layout.addLayout(file_row)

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

        button_row = QHBoxLayout()

        button_row.addWidget(
            self.run_button,
            3,
        )

        button_row.addWidget(
            self.export_button,
            1,
        )

        layout.addLayout(button_row)

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        layout.addWidget(self.progress_bar)

        # 统计区域使用单行布局，为树结构保留更多空间。
        stats = [
            ("leaves", "叶子节点"),
            ("nodes", "总节点数"),
            ("height", "树高（边数）"),
            ("wpl", "带权路径长度"),
        ]

        stats_row = QHBoxLayout()
        stats_row.setSpacing(10)

        for key, name in stats:
            stats_row.addWidget(
                self._create_stat_card(key, name),
                1,
            )

        layout.addLayout(stats_row)

        # 树结构工具栏。
        toolbar = QHBoxLayout()

        legend = QLabel(
            "● 内部节点    ■ 叶子节点"
        )

        legend.setStyleSheet(
            "color: #a5c9ff;"
        )

        toolbar.addWidget(legend)
        toolbar.addStretch()

        zoom_in = QPushButton("放大 +")
        zoom_out = QPushButton("缩小 −")
        fit_button = QPushButton("适应窗口")

        zoom_in.clicked.connect(
            lambda: self.view.zoom(1.2)
        )

        zoom_out.clicked.connect(
            lambda: self.view.zoom(1 / 1.2)
        )

        fit_button.clicked.connect(
            self.view.fit_tree
        )

        toolbar.addWidget(zoom_in)
        toolbar.addWidget(zoom_out)
        toolbar.addWidget(fit_button)

        layout.addLayout(toolbar)

        layout.addWidget(self.view, 1)

        self.detail_label.setWordWrap(True)

        self.detail_label.setStyleSheet(
            "background-color: #292b30;"
            "border: 1px solid #393b40;"
            "border-radius: 5px;"
            "padding: 10px;"
            "color: #dfe1e5;"
        )

        layout.addWidget(self.detail_label)

        self.status_label.setObjectName(
            "pageDescription"
        )

        self.status_label.setWordWrap(True)

        layout.addWidget(self.status_label)

        self.input_edit.textChanged.connect(
            self._invalidate_tree
        )

        self.queue_combo.currentIndexChanged.connect(
            self._invalidate_tree
        )

    def _create_stat_card(
        self,
        key: str,
        title: str,
    ) -> QFrame:
        """创建紧凑的树结构统计卡片。"""

        card = QFrame()
        card.setObjectName("statCard")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)

        name = QLabel(title)
        name.setObjectName("subtitle")

        value = QLabel("—")
        value.setObjectName("statValue")

        value.setStyleSheet(
            "font-size: 21px;"
        )

        layout.addWidget(name)
        layout.addWidget(value)

        self.stat_labels[key] = value

        return card

    @Slot()
    def _select_file(self) -> None:
        """选择用于构建哈夫曼树的文件。"""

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
        """输入改变后清除旧树及统计数据。"""

        self.root = None

        # 先清除映射，避免场景清空时访问已经销毁的图元。
        self.node_items.clear()
        self.edge_items.clear()
        self.node_data.clear()

        self.scene.clear()

        self.export_button.setEnabled(False)

        for label in self.stat_labels.values():
            label.setText("—")

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        self.detail_label.setText(
            "点击树中的节点，查看权值及编码路径。"
        )

        self.status_label.setText(
            "请构建当前文件的哈夫曼树。"
        )

    @Slot()
    def _start_build(self) -> None:
        """验证文件路径并启动后台建树任务。"""

        if self.is_busy():
            return

        filename = self.input_edit.text().strip()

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

        self._set_busy(True)

        self.progress_bar.setRange(0, 0)

        self.status_label.setText(
            "正在统计频率并构建哈夫曼树……"
        )

        self.worker = TreeWorker(
            source,
            queue_type,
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

        self.busy_changed.emit(True)

        self.worker.start()

    def _set_busy(self, busy: bool) -> None:
        """统一控制后台任务期间的控件状态。"""

        self.input_edit.setReadOnly(busy)
        self.browse_button.setEnabled(not busy)
        self.queue_combo.setEnabled(not busy)
        self.run_button.setEnabled(not busy)

        self.run_button.setText(
            "正在构建……"
            if busy
            else "构建哈夫曼树"
        )

        self.export_button.setEnabled(
            not busy and self.root is not None
        )

    def _tree_stats(
        self,
        node: Node | None,
        depth: int = 0,
    ) -> tuple[int, int, int, int]:
        """返回叶子数、节点数、最大深度和 WPL。"""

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
        root: Node | None,
        elapsed_ms: float,
    ) -> None:
        """显示实际树结构和统计数据。"""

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
            str(height) if root else "—"
        )

        self.stat_labels["wpl"].setText(
            f"{wpl:,}"
        )

        if root is None:
            self.status_label.setText(
                "空文件不包含符号，"
                "因此不会生成哈夫曼树。"
            )

            self.detail_label.setText(
                "当前文件为空。"
            )

        else:
            self._draw_tree(root)

            message = (
                f"建树完成 | "
                f"根节点权值：{root.freq:,} | "
                f"建树耗时：{elapsed_ms:.3f} ms"
            )

            if root.is_leaf:
                message += (
                    " | 单符号编码为 0"
                )

            if (
                Path(self.input_edit.text())
                .suffix.lower() == ".cod"
            ):
                message += (
                    "\n基于 COD 频率表重建，"
                    "未执行完整译码与 CRC32 校验。"
                )

            self.status_label.setText(message)

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)

    def _draw_tree(self, root: Node) -> None:
        """通过递归布局绘制真实哈夫曼二叉树。"""

        self.node_items.clear()
        self.edge_items.clear()
        self.node_data.clear()

        self.scene.clear()

        positions: dict[
            str, tuple[float, float]
        ] = {}

        leaf_index = 0

        horizontal_spacing = 150
        vertical_spacing = 115

        def place(
            node: Node,
            depth: int,
            path: str,
        ) -> float:
            """按叶节点顺序递归计算节点坐标。"""

            nonlocal leaf_index

            y = depth * vertical_spacing

            if node.is_leaf:
                x = (
                    leaf_index
                    * horizontal_spacing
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

                # 父节点放在子节点中间，保持树形布局。
                x = sum(
                    child_positions
                ) / len(child_positions)

            positions[path] = (x, y)
            self.node_data[path] = node

            return x

        place(root, 0, "")

        # 先绘制连线，节点随后覆盖在线条上方。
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
                    QColor("#778391"),
                    2,
                ),
            )

            edge.setZValue(0)

            self.edge_items[path] = edge

            bit_label = self.scene.addSimpleText(
                path[-1],
                QFont("Consolas", 12),
            )

            bit_label.setBrush(
                QBrush(QColor("#a5c9ff"))
            )

            bit_label.setPos(
                (parent_x + x) / 2 + 8,
                (parent_y + y) / 2 - 20,
            )

            bit_label.setZValue(1)

            bit_label.setAcceptedMouseButtons(
                Qt.MouseButton.NoButton
            )

        # 根据节点类型绘制不同的形状和颜色。
        for path, (x, y) in positions.items():

            node = self.node_data[path]

            if node.is_leaf:

                shape = self.scene.addRect(
                    x - 64,
                    y - 28,
                    128,
                    56,
                    QPen(
                        QColor("#65b99b"),
                        1.5,
                    ),
                    QBrush(
                        QColor("#24483d")
                    ),
                )

                symbol = display_symbol(
                    node.symbol
                )

                if node.symbol == 32:
                    symbol = "SPACE"

                elif node.symbol == 10:
                    symbol = "LF"

                elif node.symbol == 13:
                    symbol = "CR"

                text = (
                    f"{symbol}\n"
                    f"权值：{node.freq}"
                )

            else:

                shape = self.scene.addEllipse(
                    x - 36,
                    y - 36,
                    72,
                    72,
                    QPen(
                        QColor("#6395dc"),
                        1.5,
                    ),
                    QBrush(
                        QColor("#314966")
                    ),
                )

                text = str(node.freq)

            shape.setZValue(2)

            shape.setFlag(
                QGraphicsItem.GraphicsItemFlag
                .ItemIsSelectable,
                True,
            )

            # 将编码路径存入图元，点击时可以定位节点。
            shape.setData(0, path)

            shape.setToolTip(
                f"权值：{node.freq}\n"
                f"路径：{path or '根节点'}"
            )

            self.node_items[path] = shape

            label = self.scene.addSimpleText(
                text,
                QFont("Consolas", 10),
            )

            label.setBrush(
                QBrush(QColor("#e5e7eb"))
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

        rect = (
            self.scene.itemsBoundingRect()
            .adjusted(-35, -35, 35, 35)
        )

        self.scene.setSceneRect(rect)

        self.view.fit_tree()

    @Slot()
    def _on_node_selected(self) -> None:
        """显示选中节点信息并高亮根到节点的路径。"""

        selected_items = (
            self.scene.selectedItems()
        )

        # 恢复所有分支的默认颜色。
        for edge in self.edge_items.values():
            edge.setPen(
                QPen(
                    QColor("#778391"),
                    2,
                )
            )

        if not selected_items:
            self.detail_label.setText(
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

        # 选中路径的所有前缀都是根到该节点的分支。
        for edge_path, edge in (
            self.edge_items.items()
        ):

            if path.startswith(edge_path):
                edge.setPen(
                    QPen(
                        QColor("#e9b65a"),
                        3.5,
                    )
                )

        if node.is_leaf:

            symbol = display_symbol(
                node.symbol
            )

            code = path or "0"

            self.detail_label.setText(
                f"叶子节点 | "
                f"符号：{symbol} | "
                f"字节值：{node.symbol} | "
                f"权值：{node.freq:,} | "
                f"编码：{code} | "
                f"码长：{len(code)} | "
                f"深度：{len(path)}"
            )

        else:

            self.detail_label.setText(
                f"内部节点 | "
                f"权值：{node.freq:,} | "
                f"路径：{path or '根节点'} | "
                f"深度：{len(path)}"
            )

    @Slot()
    def _export_image(self) -> None:
        """将完整树形场景导出为 PNG 图片。"""

        if self.root is None:
            return

        default_path = Path(
            self.input_edit.text()
        ).with_suffix(".png")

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
            target = target.with_suffix(".png")

        if target.exists():
            QMessageBox.warning(
                self,
                "文件已存在",
                "请选择其他保存文件名。",
            )
            return

        rect = self.scene.sceneRect()

        # 限制图像最大边长，避免大树导出时占用过多内存。
        scale = min(
            2.0,
            8192 / max(
                rect.width(),
                rect.height(),
            ),
        )

        width = max(
            1,
            int(rect.width() * scale + 0.5),
        )

        height = max(
            1,
            int(rect.height() * scale + 0.5),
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
            QColor("#17181b")
        )

        painter = QPainter(image)
        try:
            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )
            painter.setRenderHint(
                QPainter.RenderHint.TextAntialiasing
            )
            self.scene.render(painter)
        finally:
            painter.end()
        if image.save(str(target), "PNG"):
            QMessageBox.information(
                self,
                "导出成功",
                f"树结构图片已保存至：\n{target}",
            )
        else:
            QMessageBox.warning(
                self,
                "导出失败",
                "无法保存 PNG 图片。",
            )
    @Slot(str)
    def _show_error(
        self,
        message: str,
    ) -> None:
        """展示后台任务失败信息。"""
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
        """释放后台线程并恢复页面状态。"""
        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None
        self._set_busy(False)
        self.busy_changed.emit(False)
    def is_busy(self) -> bool:
        """判断当前是否存在尚未完成的任务。"""
        return self.worker is not None
