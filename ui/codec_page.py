
"""文件压缩与解压页面。"""

from pathlib import Path

from PySide6.QtCore import Slot, Signal
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QPlainTextEdit,
    QProgressBar,
    QFrame,
    QFileDialog,
    QVBoxLayout,
    QHBoxLayout,
    QMessageBox,
)

from ui.worker import CodecWorker


class CodecPage(QWidget):
    """通过统一布局实现压缩和解压页面。"""

    busy_changed = Signal(bool)

    def __init__(self, is_encode: bool = True) -> None:
        """根据操作类型初始化页面。"""
        super().__init__()

        self.is_encode = is_encode
        self.action = "压缩" if is_encode else "解压"

        self.input_edit = QLineEdit()
        self.output_edit = QLineEdit()

        self.input_button = QPushButton("浏览文件")
        self.output_button = QPushButton("保存位置")

        self.queue_combo = QComboBox()
        self.run_button = QPushButton(f"开始{self.action}")
        self.progress_bar = QProgressBar()
        self.log_edit = QPlainTextEdit()

        self.stat_labels: dict[str, QLabel] = {}
        self.worker: CodecWorker | None = None

        self._build_ui()

    def _build_ui(self) -> None:
        """构建页面布局与交互控件。"""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(14)

        # 页面标题
        title = QLabel(f"文件{self.action}")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        description = QLabel(
            "使用哈夫曼编码实现无损文本压缩"
            if self.is_encode
            else "还原原始文本并验证文件完整性"
        )

        description.setObjectName("pageDescription")
        layout.addWidget(description)

        layout.addSpacing(12)

        # 输入文件
        layout.addWidget(QLabel("输入文件"))

        self.input_edit.setPlaceholderText(
            "请选择 TXT 文本文件"
            if self.is_encode
            else "请选择 COD 压缩文件"
        )

        self.input_button.clicked.connect(
            self._select_input
        )

        input_row = QHBoxLayout()
        input_row.addWidget(self.input_edit, 1)
        input_row.addWidget(self.input_button)

        layout.addLayout(input_row)

        # 输出文件
        layout.addWidget(QLabel("输出文件"))

        self.output_edit.setPlaceholderText(
            "请选择保存路径"
        )

        self.output_button.clicked.connect(
            self._select_output
        )

        output_row = QHBoxLayout()
        output_row.addWidget(self.output_edit, 1)
        output_row.addWidget(self.output_button)

        layout.addLayout(output_row)

        # 解压采用统一的确定性建树规则，
        # 无须再次选择优先队列。
        if self.is_encode:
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

        layout.addSpacing(6)

        # 运行按钮
        self.run_button.setObjectName("primaryButton")

        self.run_button.clicked.connect(
            self._start_task
        )

        layout.addWidget(self.run_button)

        # 任务进度条
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        layout.addWidget(self.progress_bar)

        # 统计卡片
        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)

        if self.is_encode:
            stats = [
                ("original", "原始文件大小"),
                ("compressed", "压缩文件大小"),
                ("saving", "空间节省率"),
            ]
        else:
            stats = [
                ("compressed", "压缩文件大小"),
                ("restored", "还原文件大小"),
                ("integrity", "完整性校验"),
            ]

        for key, label in stats:
            stats_row.addWidget(
                self._create_stat_card(key, label),
                1,
            )

        layout.addLayout(stats_row)

        # 日志区域
        layout.addWidget(QLabel("运行日志"))

        self.log_edit.setReadOnly(True)
        self.log_edit.setMinimumHeight(100)

        self.log_edit.setPlainText(
            "[INFO] 页面初始化成功\n"
            "[INFO] 系统就绪，请选择文件。"
        )

        layout.addWidget(self.log_edit, 1)

    def _create_stat_card(
        self,
        key: str,
        title: str,
    ) -> QFrame:
        """创建统计卡片并保存数值标签的引用。"""

        card = QFrame()
        card.setObjectName("statCard")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)

        label = QLabel(title)
        label.setObjectName("subtitle")

        value = QLabel("—")
        value.setObjectName("statValue")

        layout.addWidget(label)
        layout.addWidget(value)

        self.stat_labels[key] = value

        return card

    @Slot()
    def _select_input(self) -> None:
        """打开文件选择器并生成默认输出路径。"""

        if self.is_busy():
            return

        file_filter = (
            "文本文件 (*.txt)"
            if self.is_encode
            else "压缩文件 (*.cod)"
        )

        filename, _ = QFileDialog.getOpenFileName(
            self,
            f"选择待{self.action}文件",
            str(Path.cwd()),
            file_filter,
        )

        if not filename:
            return

        source = Path(filename)

        self.input_edit.setText(str(source))

        if self.is_encode:
            target = source.with_suffix(".cod")
        else:
            # 使用不同文件名，避免覆盖原始文本。
            target = source.with_name(
                f"{source.stem}_restored.txt"
            )

        self.output_edit.setText(str(target))

        self.log_edit.appendPlainText(
            f"[INFO] 已选择：{source.name}"
        )

    @Slot()
    def _select_output(self) -> None:
        """打开保存对话框并设置输出文件路径。"""

        if self.is_busy():
            return

        file_filter = (
            "压缩文件 (*.cod)"
            if self.is_encode
            else "文本文件 (*.txt)"
        )

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "选择保存位置",
            self.output_edit.text() or str(Path.cwd()),
            file_filter,
        )

        if not filename:
            return

        suffix = ".cod" if self.is_encode else ".txt"

        target = Path(filename)

        if target.suffix.lower() != suffix:
            target = target.with_suffix(suffix)

        self.output_edit.setText(str(target))

    @Slot()
    def _start_task(self) -> None:
        """验证输入参数并启动后台工作线程。"""

        if self.is_busy():
            return

        input_text = self.input_edit.text().strip()
        output_text = self.output_edit.text().strip()

        if not input_text:
            QMessageBox.warning(
                self,
                "提示",
                "请先选择输入文件。",
            )
            return

        if not output_text:
            QMessageBox.warning(
                self,
                "提示",
                "请选择输出文件的保存位置。",
            )
            return

        source = Path(input_text)
        target = Path(output_text)

        if not source.is_file():
            QMessageBox.warning(
                self,
                "文件错误",
                "输入文件不存在或不是普通文件。",
            )
            return

        # 检查输入文件后缀。
        expected_input_suffix = (
            ".txt" if self.is_encode else ".cod"
        )

        if source.suffix.lower() != expected_input_suffix:
            QMessageBox.warning(
                self,
                "文件类型错误",
                f"输入文件必须为 {expected_input_suffix} 文件。",
            )
            return

        # 检查输出文件后缀。
        expected_output_suffix = (
            ".cod" if self.is_encode else ".txt"
        )

        if target.suffix.lower() != expected_output_suffix:
            QMessageBox.warning(
                self,
                "文件类型错误",
                f"输出文件必须为 {expected_output_suffix} 文件。",
            )
            return

        if source.resolve() == target.resolve():
            QMessageBox.warning(
                self,
                "路径错误",
                "输入文件与输出文件不能相同。",
            )
            return

        if target.exists():
            QMessageBox.warning(
                self,
                "文件已存在",
                "输出文件已经存在，请选择其他保存位置。",
            )
            return

        if not target.parent.is_dir():
            QMessageBox.warning(
                self,
                "路径错误",
                "输出文件所在目录不存在。",
            )
            return

        queue_type = (
            str(self.queue_combo.currentData())
            if self.is_encode
            else "heap"
        )

        # 清除上一次任务的统计结果。
        for label in self.stat_labels.values():
            label.setText("—")

        self.log_edit.clear()

        self.log_edit.appendPlainText(
            f"[INFO] 开始{self.action}任务"
        )

        self.log_edit.appendPlainText(
            f"[INFO] 输入：{source}"
        )

        self.log_edit.appendPlainText(
            f"[INFO] 输出：{target}"
        )

        # 锁定操作控件，防止任务运行期间修改参数。
        self._set_controls_busy(True)

        # 当前算法没有精确的进度回调，
        # 因此采用不确定进度模式。
        self.progress_bar.setRange(0, 0)

        self.worker = CodecWorker(
            source=source,
            target=target,
            is_encode=self.is_encode,
            queue_type=queue_type,
        )

        # 工作线程只发送信号，不直接修改 GUI 控件。
        self.worker.log.connect(
            self._append_log
        )

        self.worker.succeeded.connect(
            self._on_success
        )

        self.worker.failed.connect(
            self._on_failure
        )

        self.worker.finished.connect(
            self._on_finished
        )

        self.busy_changed.emit(True)

        self.worker.start()

    def _set_controls_busy(self, busy: bool) -> None:
        """根据任务状态统一启用或禁用操作控件。"""

        self.run_button.setEnabled(not busy)

        self.run_button.setText(
            f"正在{self.action}……"
            if busy
            else f"开始{self.action}"
        )

        self.input_edit.setReadOnly(busy)
        self.output_edit.setReadOnly(busy)

        self.input_button.setEnabled(not busy)
        self.output_button.setEnabled(not busy)

        self.queue_combo.setEnabled(not busy)

    @Slot(str)
    def _append_log(self, message: str) -> None:
        """在主线程中追加后台任务日志。"""

        self.log_edit.appendPlainText(message)

    @Slot(dict)
    def _on_success(self, result: dict) -> None:
        """显示任务成功后的实际统计数据。"""

        if self.is_encode:
            original = int(
                result["original_size"]
            )

            compressed = int(
                result["compressed_size"]
            )

            self.stat_labels["original"].setText(
                self._format_size(original)
            )

            self.stat_labels["compressed"].setText(
                self._format_size(compressed)
            )

            saving = float(result["saving"])

            self.stat_labels["saving"].setText(
                f"{saving:.2f}%"
                if original
                else "不适用"
            )

        else:
            compressed = int(
                result["compressed_size"]
            )

            restored = int(
                result["restored_size"]
            )

            self.stat_labels["compressed"].setText(
                self._format_size(compressed)
            )

            self.stat_labels["restored"].setText(
                self._format_size(restored)
            )

            self.stat_labels["integrity"].setText(
                "校验通过"
            )

        # 任务真正成功后才显示 100%。
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)

        elapsed_ms = float(result["elapsed_ms"])

        self.log_edit.appendPlainText(
            f"[SUCCESS] {self.action}完成"
        )

        self.log_edit.appendPlainText(
            f"[INFO] 总耗时：{elapsed_ms:.3f} ms"
        )

        self.log_edit.appendPlainText(
            f"[INFO] 输出文件：{result['output']}"
        )

    @Slot(str)
    def _on_failure(self, message: str) -> None:
        """显示错误信息并重置进度条。"""

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        if not self.is_encode:
            self.stat_labels["integrity"].setText(
                "未通过"
            )

        self.log_edit.appendPlainText(
            f"[ERROR] {message}"
        )

        QMessageBox.critical(
            self,
            f"{self.action}失败",
            message,
        )

    @Slot()
    def _on_finished(self) -> None:
        """在线程结束后恢复控件并释放线程对象。"""

        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None

        self._set_controls_busy(False)

        self.busy_changed.emit(False)

    @staticmethod
    def _format_size(size: int) -> str:
        """将字节数转换为易于阅读的文件大小。"""

        if size >= 1024 ** 3:
            return f"{size / 1024 ** 3:.2f} GiB"

        if size >= 1024 ** 2:
            return f"{size / 1024 ** 2:.2f} MiB"

        if size >= 1024:
            return f"{size / 1024:.2f} KiB"

        return f"{size} B"

    def is_busy(self) -> bool:
        """判断当前页面是否存在尚未结束的任务。"""

        return self.worker is not None
