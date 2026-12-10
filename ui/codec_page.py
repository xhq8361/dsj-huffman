
"""文件压缩与解压页面。"""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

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


# ==================== 文件路径工具 ====================


def path_exists(path: Path) -> bool:
    """检查路径是否存在，包括失效的符号链接。"""

    return os.path.lexists(path)


def unique_path(path: Path) -> Path:
    """生成不与已有文件冲突的新路径。"""

    if not path_exists(path):
        return path

    index = 1

    while True:
        candidate = path.with_name(
            f"{path.stem} ({index}){path.suffix}"
        )

        if not path_exists(candidate):
            return candidate

        index += 1


def same_file(source: Path, target: Path) -> bool:
    """判断两个路径是否指向同一个文件。"""

    if source.resolve() == target.resolve():
        return True

    if target.exists():
        return source.samefile(target)

    return False


def publish_file(
    temporary: Path,
    target: Path,
    overwrite: bool = False,
) -> None:
    """将成功生成的临时文件发布到最终路径。"""

    if not temporary.is_file():
        raise FileNotFoundError(
            "后台任务未生成有效的输出文件"
        )

    if overwrite:
        # 不提前删除旧文件。
        # 临时文件位于同一文件系统，可直接替换。
        os.replace(temporary, target)

    elif os.name == "nt":
        # Windows 下 rename 不会覆盖已有目标。
        os.rename(temporary, target)

    else:
        # 在支持硬链接的其他平台上，
        # 使用独占目标名称的发布方式。
        os.link(temporary, target)
        temporary.unlink()


# ==================== 文件冲突处理 ====================


def ask_file_conflict(
    parent: QWidget,
    target: Path,
) -> str:
    """询问用户如何处理已经存在的输出文件。"""

    dialog = QMessageBox(parent)

    dialog.setWindowTitle("输出文件已存在")

    dialog.setIcon(
        QMessageBox.Icon.Warning
    )

    dialog.setText(
        f"文件 {target.name} 已经存在。"
    )

    size = target.stat().st_size

    dialog.setInformativeText(
        f"目标路径：\n{target}\n\n"
        f"现有文件大小：{size:,} 字节\n\n"
        "请选择文件冲突处理方式。"
    )

    overwrite_button = dialog.addButton(
        "覆盖文件",
        QMessageBox.ButtonRole.DestructiveRole,
    )

    rename_button = dialog.addButton(
        "自动重命名",
        QMessageBox.ButtonRole.AcceptRole,
    )

    cancel_button = dialog.addButton(
        "取消",
        QMessageBox.ButtonRole.RejectRole,
    )

    # 默认推荐自动重命名，避免误覆盖。
    dialog.setDefaultButton(rename_button)

    dialog.setEscapeButton(cancel_button)

    dialog.exec()

    clicked = dialog.clickedButton()

    if clicked == overwrite_button:
        return "overwrite"

    if clicked == rename_button:
        return "rename"

    return "cancel"


# ==================== 压缩与解压页面 ====================


class CodecPage(QWidget):
    """通过统一布局实现压缩和解压页面。"""

    busy_changed = Signal(bool)

    # 参数：目标页面、文件路径、优先队列类型
    navigate_requested = Signal(str, str, str)

    def __init__(
        self,
        is_encode: bool = True,
    ) -> None:

        super().__init__()

        self.is_encode = is_encode

        self.action = (
            "压缩" if is_encode else "解压"
        )

        self.input_edit = QLineEdit()
        self.output_edit = QLineEdit()

        self.input_button = QPushButton(
            "浏览文件"
        )

        self.output_button = QPushButton(
            "保存位置"
        )

        self.queue_combo = QComboBox()

        self.run_button = QPushButton(
            f"开始{self.action}"
        )

        self.progress_bar = QProgressBar()

        self.log_edit = QPlainTextEdit()

        self.stat_labels: dict[str, QLabel] = {}

        self.worker: CodecWorker | None = None

        # 保存当前任务的文件发布状态。
        self._source: Path | None = None

        self._final_target: Path | None = None

        self._temporary_target: Path | None = None

        self._temporary_dir: TemporaryDirectory | None = None

        self._overwrite = False

        self._result: dict | None = None

        self._error: str | None = None

        # 保存最近一次成功发布的输出文件。
        self._last_output: Path | None = None
        self._last_queue = "heap"

        self.quick_codec_button = QPushButton(
            "转到文件解压"
            if self.is_encode
            else "转到文件压缩"
        )

        self.quick_analysis_button = QPushButton(
            "查看编码分析"
        )

        self.quick_tree_button = QPushButton(
            "查看哈夫曼树"
        )

        self.quick_panel = QWidget()

        self._build_ui()
        self.input_edit.textChanged.connect(
            self._clear_quick_actions
        )

        self.output_edit.textChanged.connect(
            self._clear_quick_actions
        )

        self.queue_combo.currentIndexChanged.connect(
            self._clear_quick_actions
        )

    # ==================== 页面布局 ====================

    def _build_ui(self) -> None:
        """创建紧凑型文件操作页面。"""

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            28, 22, 28, 18
        )

        layout.setSpacing(10)

        title = QLabel(
            f"文件{self.action}"
        )

        title.setObjectName("pageTitle")

        layout.addWidget(title)

        description = QLabel(
            "使用哈夫曼编码实现无损文本压缩"
            if self.is_encode
            else "还原原始文本并验证文件完整性"
        )

        description.setObjectName(
            "pageDescription"
        )

        layout.addWidget(description)

        layout.addSpacing(4)

        # 输入文件。
        layout.addWidget(
            QLabel("输入文件")
        )

        self.input_edit.setPlaceholderText(
            "请选择 TXT 文本文件"
            if self.is_encode
            else "请选择 COD 压缩文件"
        )

        input_row = QHBoxLayout()

        input_row.addWidget(
            self.input_edit, 1
        )

        input_row.addWidget(
            self.input_button
        )

        layout.addLayout(input_row)

        # 输出文件。
        layout.addWidget(
            QLabel("输出文件")
        )

        self.output_edit.setPlaceholderText(
            "请选择保存路径"
        )

        output_row = QHBoxLayout()

        output_row.addWidget(
            self.output_edit, 1
        )

        output_row.addWidget(
            self.output_button
        )

        layout.addLayout(output_row)

        # 优先队列选择。
        if self.is_encode:

            layout.addWidget(
                QLabel("优先队列实现")
            )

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

            layout.addWidget(
                self.queue_combo
            )

        self.run_button.setObjectName(
            "primaryButton"
        )

        layout.addWidget(
            self.run_button
        )

        self.progress_bar.setRange(
            0, 100
        )

        self.progress_bar.setValue(0)

        layout.addWidget(
            self.progress_bar
        )

        # 统计卡片。
        stats_row = QHBoxLayout()

        stats_row.setSpacing(10)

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

        for key, name in stats:

            stats_row.addWidget(
                self._create_stat_card(
                    key, name
                ),
                1,
            )

        layout.addLayout(stats_row)
        layout.addWidget(
            self._build_quick_actions()
        )

        # 日志区域。
        layout.addWidget(
            QLabel("运行日志")
        )

        self.log_edit.setReadOnly(True)

        self.log_edit.setMinimumHeight(100)

        self.log_edit.setPlainText(
            "[INFO] 页面初始化成功\n"
            "[INFO] 系统就绪，请选择文件。\n"
            "[INFO] 已启用安全文件覆盖保护。"
        )

        layout.addWidget(
            self.log_edit, 1
        )

        self.input_button.clicked.connect(
            self._select_input
        )

        self.output_button.clicked.connect(
            self._select_output
        )

        self.run_button.clicked.connect(
            self._start_task
        )

        self.input_edit.textChanged.connect(
            self._update_run_button
        )

        self.output_edit.textChanged.connect(
            self._update_run_button
        )

        self._update_run_button()

    def _create_stat_card(
        self,
        key: str,
        title: str,
    ) -> QFrame:
        """创建统计卡片。"""

        card = QFrame()

        card.setObjectName("statCard")

        layout = QVBoxLayout(card)

        layout.setContentsMargins(
            12, 8, 12, 8
        )

        layout.setSpacing(3)

        name = QLabel(title)

        name.setObjectName("subtitle")

        value = QLabel("—")

        value.setObjectName("statValue")

        layout.addWidget(name)

        layout.addWidget(value)

        self.stat_labels[key] = value

        return card

    @Slot()
    def _update_run_button(self) -> None:
        """仅在输入输出路径均已填写时允许执行。"""

        ready = (
            bool(self.input_edit.text().strip())
            and bool(self.output_edit.text().strip())
            and not self.is_busy()
        )

        self.run_button.setEnabled(ready)

    # ==================== 文件选择 ====================

    @Slot()
    def _select_input(self) -> None:
        """选择源文件并生成默认输出路径。"""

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
            self.input_edit.text() or str(Path.cwd()),
            file_filter,
        )

        if not filename:
            return

        source = Path(filename)

        self.input_edit.setText(str(source))

        if self.is_encode:

            target = source.with_suffix(
                ".cod"
            )

        else:

            target = source.with_name(
                f"{source.stem}_restored.txt"
            )

        self.output_edit.setText(
            str(target)
        )

        self._append_log(
            f"[INFO] 已选择：{source.name}"
        )

    @Slot()
    def _select_output(self) -> None:
        """选择输出路径，由统一冲突对话框处理覆盖。"""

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
            self.output_edit.text()
            or str(Path.cwd()),
            file_filter,
            options=(
                QFileDialog.Option.DontConfirmOverwrite
            ),
        )

        if not filename:
            return

        suffix = (
            ".cod"
            if self.is_encode
            else ".txt"
        )

        target = Path(filename)

        if target.suffix.lower() != suffix:

            target = target.with_suffix(
                suffix
            )

        self.output_edit.setText(
            str(target)
        )

    # ==================== 输入验证 ====================

    def _validate_paths(
        self,
        source: Path,
        target: Path,
    ) -> None:
        """检查文件类型和路径安全性。"""

        if not source.is_file():

            raise ValueError(
                "输入文件不存在或不是普通文件。"
            )

        input_suffix = (
            ".txt"
            if self.is_encode
            else ".cod"
        )

        output_suffix = (
            ".cod"
            if self.is_encode
            else ".txt"
        )

        if source.suffix.lower() != input_suffix:

            raise ValueError(
                f"输入文件必须为 {input_suffix} 文件。"
            )

        if target.suffix.lower() != output_suffix:

            raise ValueError(
                f"输出文件必须为 {output_suffix} 文件。"
            )

        if not target.parent.is_dir():

            raise ValueError(
                "输出文件所在目录不存在。"
            )

        if target.is_symlink():

            raise ValueError(
                "不允许将符号链接作为输出文件。"
            )

        if path_exists(target) and not target.is_file():

            raise ValueError(
                "输出路径不是普通文件。"
            )

        if same_file(source, target):

            raise ValueError(
                "输入文件与输出文件不能相同。"
            )

    # ==================== 后台任务 ====================

    @Slot()
    def _start_task(self) -> None:
        """检查文件冲突并启动后台任务。"""

        if self.is_busy():
            return

        input_text = (
            self.input_edit.text().strip()
        )

        output_text = (
            self.output_edit.text().strip()
        )

        if not input_text or not output_text:

            QMessageBox.warning(
                self,
                "提示",
                "请填写输入和输出文件路径。",
            )

            return

        source = Path(input_text).absolute()

        target = Path(output_text).absolute()

        overwrite = False

        conflict_message = ""

        try:

            self._validate_paths(
                source, target
            )

            # 检查目标文件冲突。
            if path_exists(target):

                choice = ask_file_conflict(
                    self, target
                )

                if choice == "cancel":

                    self._append_log(
                        "[INFO] 用户取消操作，"
                        "未修改任何文件。"
                    )

                    return

                if choice == "rename":

                    target = unique_path(target)

                    self.output_edit.setText(
                        str(target)
                    )

                    conflict_message = (
                        f"[INFO] 已自动重命名为："
                        f"{target.name}"
                    )

                elif choice == "overwrite":

                    overwrite = True

                    conflict_message = (
                        "[INFO] 已确认覆盖，"
                        "将在任务成功后替换旧文件。"
                    )

            self._validate_paths(
                source, target
            )

            # 临时目录必须位于目标文件所在目录，
            # 保证最终替换处于同一个文件系统。
            self._temporary_dir = TemporaryDirectory(
                prefix=".huffman-",
                dir=str(target.parent),
            )

            # 临时文件保留原扩展名，
            # 兼容原有 CodecWorker 接口。
            temporary_target = (
                Path(self._temporary_dir.name)
                / target.name
            )

        except (OSError, ValueError) as error:

            self._cleanup_temporary()

            QMessageBox.warning(
                self,
                "文件错误",
                str(error),
            )

            return

        self._source = source

        self._final_target = target

        self._temporary_target = temporary_target

        self._overwrite = overwrite

        self._result = None

        self._error = None

        queue_type = (
            str(self.queue_combo.currentData())
            if self.is_encode
            else "heap"
        )
        self._clear_quick_actions()

        self._last_queue = queue_type
        for label in self.stat_labels.values():

            label.setText("—")

        self.log_edit.clear()

        self._append_log(
            f"[INFO] 开始{self.action}任务"
        )

        self._append_log(
            f"[INFO] 输入：{source}"
        )

        self._append_log(
            f"[INFO] 最终输出：{target}"
        )

        if conflict_message:

            self._append_log(
                conflict_message
            )

        self._append_log(
            "[INFO] 启用临时文件安全写入机制。"
        )

        self.progress_bar.setRange(0, 0)

        try:

            self.worker = CodecWorker(
                source=source,
                target=temporary_target,
                is_encode=self.is_encode,
                queue_type=queue_type,
            )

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

            self._set_controls_busy(True)

            self.busy_changed.emit(True)

            self.worker.start()

        except Exception as error:

            self._error = str(error)

            self._on_finished()

    def _set_controls_busy(
        self,
        busy: bool,
    ) -> None:
        """统一管理任务执行期间的操作控件。"""

        self.input_edit.setReadOnly(busy)

        self.output_edit.setReadOnly(busy)

        self.input_button.setEnabled(
            not busy
        )

        self.output_button.setEnabled(
            not busy
        )

        self.queue_combo.setEnabled(
            not busy
        )

        self.run_button.setText(
            f"正在{self.action}……"
            if busy
            else f"开始{self.action}"
        )

        if busy:

            self.run_button.setEnabled(False)

        else:

            self._update_run_button()

    @Slot(str)
    def _append_log(
        self,
        message: str,
    ) -> None:
        """追加运行日志。"""

        self.log_edit.appendPlainText(message)

    @Slot(dict)
    def _on_success(
        self,
        result: dict,
    ) -> None:
        """暂存后台任务结果，等待线程完全结束。"""

        self._result = dict(result)

    @Slot(str)
    def _on_failure(
        self,
        message: str,
    ) -> None:
        """暂存后台任务异常。"""

        self._error = message

    @Slot()
    def _on_finished(self) -> None:
        """在线程结束后安全发布文件并恢复界面。"""

        failure = self._error

        published = False

        try:

            if failure is not None:

                raise RuntimeError(failure)

            if self._result is None:

                raise RuntimeError(
                    "后台任务未返回有效结果。"
                )

            if (
                self._source is None
                or self._final_target is None
                or self._temporary_target is None
            ):

                raise RuntimeError(
                    "文件任务状态不完整。"
                )

            # 发布前再次验证，防止任务运行期间
            # 目标路径被其他程序修改。
            self._validate_paths(
                self._source,
                self._final_target,
            )

            # 先确认后台返回的统计数据有效。
            stats = self._prepare_stats(
                self._result
            )

            elapsed_ms = float(
                self._result["elapsed_ms"]
            )

            # 只有完整任务成功后才发布最终文件。
            publish_file(
                self._temporary_target,
                self._final_target,
                self._overwrite,
            )

            published = True

            self._result["output"] = str(
                self._final_target
            )

            self._show_success(
                stats,
                elapsed_ms,
            )

        except Exception as error:

            failure = str(error)

            self.progress_bar.setRange(
                0, 100
            )

            self.progress_bar.setValue(
                100 if published else 0
            )

            if not self.is_encode and not published:

                self.stat_labels[
                    "integrity"
                ].setText("未完成")

            self._append_log(
                f"[ERROR] {failure}"
            )

            if published:

                self._append_log(
                    "[WARN] 文件已成功保存，"
                    "但结果展示发生异常。"
                )

            else:

                self._append_log(
                    "[INFO] 未发布临时输出文件。"
                )

        finally:

            self._cleanup_temporary()

            if self.worker is not None:

                self.worker.deleteLater()

                self.worker = None

            self._source = None

            self._final_target = None

            self._temporary_target = None

            self._result = None

            self._error = None

            self._overwrite = False

            self._set_controls_busy(False)
            self._update_quick_actions()
            self.busy_changed.emit(False)

        if failure is not None:

            QMessageBox.critical(
                self,
                "结果展示异常"
                if published
                else f"{self.action}失败",
                failure,
            )

    def _cleanup_temporary(self) -> None:
        """清理临时目录及未发布的输出文件。"""

        if self._temporary_dir is None:
            return

        try:

            self._temporary_dir.cleanup()

        except OSError as error:

            self._append_log(
                f"[WARN] 临时文件清理失败：{error}"
            )

        finally:

            self._temporary_dir = None

    # ==================== 结果展示 ====================

    def _prepare_stats(
        self,
        result: dict,
    ) -> dict[str, str]:
        """将后台结果转换为界面统计数据。"""

        compressed = int(
            result["compressed_size"]
        )

        if self.is_encode:

            original = int(
                result["original_size"]
            )

            saving = (
                float(result["saving"])
                if original
                else 0.0
            )

            return {
                "original": self._format_size(
                    original
                ),
                "compressed": self._format_size(
                    compressed
                ),
                "saving": (
                    f"{saving:.2f}%"
                    if original
                    else "不适用"
                ),
            }

        restored = int(
            result["restored_size"]
        )

        return {
            "compressed": self._format_size(
                compressed
            ),
            "restored": self._format_size(
                restored
            ),
            "integrity": "校验通过",
        }


    def _show_success(
        self,
        stats: dict[str, str],
        elapsed_ms: float,
    ) -> None:
        """展示成功发布文件后的最终结果。"""

        for key, value in stats.items():

            self.stat_labels[key].setText(
                value
            )

        self.progress_bar.setRange(
            0, 100
        )

        self.progress_bar.setValue(100)

        if self._overwrite:

            self._append_log(
                "[SUCCESS] 已安全替换原有文件。"
            )

        self._append_log(
            f"[SUCCESS] {self.action}完成"
        )

        self._append_log(
            f"[INFO] 编解码任务耗时："
            f"{elapsed_ms:.3f} ms"
        )

        self._append_log(
            f"[INFO] 最终输出文件："
            f"{self._final_target}"
        )

        # 只保存成功发布后的真实文件路径。
        self._last_output = self._final_target

        self._append_log(
            "[INFO] 可以通过快捷操作进入其他功能页面。"
        )

        """展示成功发布文件后的最终结果。"""

        for key, value in stats.items():

            self.stat_labels[key].setText(
                value
            )

        self.progress_bar.setRange(
            0, 100
        )

        self.progress_bar.setValue(100)

        if self._overwrite:

            self._append_log(
                "[SUCCESS] 已安全替换原有文件。"
            )

        self._append_log(
            f"[SUCCESS] {self.action}完成"
        )

        self._append_log(
            f"[INFO] 编解码任务耗时："
            f"{elapsed_ms:.3f} ms"
        )

        self._append_log(
            f"[INFO] 最终输出文件："
            f"{self._final_target}"
        )

    @staticmethod
    def _format_size(size: int) -> str:
        """格式化文件大小。"""

        if size >= 1024 ** 3:

            return (
                f"{size / 1024 ** 3:.2f} GiB"
            )

        if size >= 1024 ** 2:

            return (
                f"{size / 1024 ** 2:.2f} MiB"
            )

        if size >= 1024:

            return (
                f"{size / 1024:.2f} KiB"
            )

        return f"{size} B"

    def is_busy(self) -> bool:
        """判断当前页面是否存在后台任务。"""

        return self.worker is not None

    def _build_quick_actions(self) -> QWidget:
        """创建压缩或解压完成后的快捷操作区域。"""

        panel_layout = QHBoxLayout(
            self.quick_panel
        )

        panel_layout.setContentsMargins(
            0, 0, 0, 0
        )

        panel_layout.setSpacing(8)

        label = QLabel("快捷操作")

        label.setObjectName("subtitle")

        panel_layout.addWidget(label)

        panel_layout.addWidget(
            self.quick_codec_button, 1
        )

        panel_layout.addWidget(
            self.quick_analysis_button, 1
        )

        panel_layout.addWidget(
            self.quick_tree_button, 1
        )

        self.quick_codec_button.clicked.connect(
            self._navigate_codec
        )

        self.quick_analysis_button.clicked.connect(
            lambda: self._request_navigation(
                "analysis"
            )
        )

        self.quick_tree_button.clicked.connect(
            lambda: self._request_navigation(
                "tree"
            )
        )

        # 文件任务成功前不显示快捷操作区域。
        self.quick_panel.hide()

        return self.quick_panel

    @Slot()
    def _navigate_codec(self) -> None:
        """跳转到对应的压缩或解压页面。"""

        destination = (
            "decode"
            if self.is_encode
            else "encode"
        )

        self._request_navigation(destination)

    def _request_navigation(
        self,
        destination: str,
    ) -> None:
        """向主窗口发送页面跳转请求。"""

        if self.is_busy():
            return

        if self._last_output is None:
            return

        if not self._last_output.is_file():

            QMessageBox.warning(
                self,
                "文件不存在",
                "输出文件可能已被移动或删除。",
            )

            self._clear_quick_actions()

            return

        self.navigate_requested.emit(
            destination,
            str(self._last_output),
            self._last_queue,
        )

    @Slot()
    def _clear_quick_actions(self) -> None:
        """清除已经失效的快捷操作状态。"""

        self._last_output = None

        self.quick_panel.hide()

    def _update_quick_actions(self) -> None:
        """根据任务状态显示或隐藏快捷操作。"""

        ready = (
            self._last_output is not None
            and not self.is_busy()
        )

        self.quick_panel.setVisible(ready)

    def set_input_file(
        self,
        filename: str,
        queue_type: str = "heap",
    ) -> None:
        """接收其他功能页面传入的文件路径。"""

        if self.is_busy():

            raise RuntimeError(
                "当前页面正在执行任务。"
            )

        source = Path(filename).absolute()

        expected_suffix = (
            ".txt"
            if self.is_encode
            else ".cod"
        )

        if not source.is_file():

            raise FileNotFoundError(
                f"文件不存在：{source}"
            )

        if source.suffix.lower() != expected_suffix:

            raise ValueError(
                f"当前页面仅支持 {expected_suffix} 文件。"
            )

        self._clear_quick_actions()

        self.input_edit.setText(
            str(source)
        )

        if self.is_encode:

            target = source.with_suffix(
                ".cod"
            )

            index = self.queue_combo.findData(
                queue_type
            )

            if index >= 0:

                self.queue_combo.setCurrentIndex(
                    index
                )

        else:

            target = source.with_name(
                f"{source.stem}_restored.txt"
            )

        self.output_edit.setText(
            str(target)
        )

        for label in self.stat_labels.values():

            label.setText("—")

        self.progress_bar.setRange(
            0, 100
        )

        self.progress_bar.setValue(0)

        self.log_edit.clear()

        self._append_log(
            "[INFO] 已接收其他页面传入的文件。"
        )

        self._append_log(
            f"[INFO] 输入文件：{source}"
        )

        self._append_log(
            f"[INFO] 建议输出路径：{target}"
        )

        self._append_log(
            f"[INFO] 请确认参数后点击开始{self.action}。"
        )

        self._update_run_button()

