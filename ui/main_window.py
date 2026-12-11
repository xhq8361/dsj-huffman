
"""Huffman Studio 主窗口与页面联动管理。"""

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QCloseEvent

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QFrame,
    QLabel,
    QListWidget,
    QStackedWidget,
    QVBoxLayout,
    QHBoxLayout,
    QStatusBar,
    QMessageBox,
)

from ui.codec_page import CodecPage
from ui.analysis_page import AnalysisPage
from ui.tree_page import TreePage
from ui.benchmark_page import BenchmarkPage


class MainWindow(QMainWindow):
    """管理软件主窗口、功能页面及页面联动。"""

    def __init__(self) -> None:

        super().__init__()

        self.setWindowTitle(
            "Huffman Studio v1.1.0 | "
            "哈夫曼编码与译码系统"
        )

        self.resize(1120, 780)

        self.setMinimumSize(900, 680)

        self.navigation = QListWidget()

        self.pages = QStackedWidget()

        self._build_ui()

    # ==================== 主窗口布局 ====================

    def _build_ui(self) -> None:
        """创建主窗口整体布局。"""

        central = QWidget()

        self.setCentralWidget(central)

        layout = QHBoxLayout(central)

        layout.setContentsMargins(
            0, 0, 0, 0
        )

        layout.setSpacing(0)

        sidebar = self._create_sidebar()

        layout.addWidget(sidebar)

        layout.addWidget(
            self.pages, 1
        )

        self._create_pages()

        self._create_status_bar()

        self.navigation.currentRowChanged.connect(
            self._switch_page
        )

        self.navigation.setCurrentRow(0)

    def _create_sidebar(self) -> QFrame:
        """创建左侧品牌及功能导航区域。"""

        sidebar = QFrame()

        sidebar.setObjectName("sidebar")

        sidebar.setFixedWidth(220)

        layout = QVBoxLayout(sidebar)

        layout.setContentsMargins(
            12, 24, 12, 16
        )

        layout.setSpacing(8)

        brand = QLabel("Huffman Studio")

        brand.setObjectName("brand")

        brand.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        subtitle = QLabel(
            "数据结构课程设计"
        )

        subtitle.setObjectName("subtitle")

        subtitle.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(brand)

        layout.addWidget(subtitle)

        layout.addSpacing(28)

        navigation_title = QLabel(
            "  功能导航"
        )

        navigation_title.setObjectName(
            "subtitle"
        )

        layout.addWidget(
            navigation_title
        )

        self.navigation.addItems([
            "01   文件压缩",
            "02   文件解压",
            "03   编码分析",
            "04   哈夫曼树",
            "05   性能对比",
            "06   关于系统",
        ])

        layout.addWidget(
            self.navigation, 1
        )

        version = QLabel(
            "HUF1  ·  Version 1.0"
        )

        version.setObjectName(
            "subtitle"
        )

        version.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(version)

        return sidebar

    # ==================== 页面注册 ====================

    def _create_pages(self) -> None:
        """创建功能页面并连接统一管理信号。"""

        self.encode_page = CodecPage(
            is_encode=True
        )

        self.decode_page = CodecPage(
            is_encode=False
        )

        self.analysis_page = AnalysisPage()

        self.tree_page = TreePage()

        self.benchmark_page = BenchmarkPage()

        self.task_pages = (
            self.encode_page,
            self.decode_page,
            self.analysis_page,
            self.tree_page,
            self.benchmark_page,
        )

        for page in self.task_pages:

            page.busy_changed.connect(
                self._on_busy_changed
            )

            self.pages.addWidget(page)

        self.pages.addWidget(
            self._about_page()
        )

        # 页面路由映射。
        # 统一管理页面名称及目标对象。
        self.page_routes = {
            "encode": self.encode_page,
            "decode": self.decode_page,
            "analysis": self.analysis_page,
            "tree": self.tree_page,
            "benchmark": self.benchmark_page,
        }

        # 支持文件传递的功能页面。
        linked_pages = (
            self.encode_page,
            self.decode_page,
            self.analysis_page,
            self.tree_page,
        )

        for page in linked_pages:

            page.navigate_requested.connect(
                self._navigate_with_file
            )
            page.navigate_with_tree_requested.connect(self._navigate_with_file)

    # ==================== 页面联动 ====================

    @Slot(str, str, str)
    @Slot(str, str, str, str)
    def _navigate_with_file(
        self,
        destination: str,
        filename: str,
        queue_type: str,
        tree_type: str = "pointer",
    ) -> None:
        """向目标页面传递文件及优先队列参数。"""

        if self._has_busy_task():

            QMessageBox.warning(
                self,
                "任务正在运行",
                "当前后台任务尚未结束，"
                "暂时无法切换页面。",
            )

            return

        target = self.page_routes.get(
            destination
        )

        if target is None:

            QMessageBox.warning(
                self,
                "页面错误",
                f"未知的目标页面：{destination}",
            )

            return

        # 当前性能对比页面未接入文件路由。
        if destination not in (
            "encode",
            "decode",
            "analysis",
            "tree",
        ):

            QMessageBox.warning(
                self,
                "页面错误",
                "该页面暂不支持文件路径联动。",
            )

            return

        try:

            # 先传递并验证文件，再执行页面切换。
            target.set_input_file(
                filename,
                queue_type,
                tree_type,
            )

            index = self.pages.indexOf(
                target
            )

            if index < 0:

                raise RuntimeError(
                    "目标页面尚未注册。"
                )

            self.navigation.setCurrentRow(
                index
            )

            self.pages.setCurrentIndex(
                index
            )

            item = self.navigation.item(
                index
            )

            name = (
                item.text()[5:]
                if item is not None
                else destination
            )

            self.statusBar().showMessage(
                f"已切换至{name}，"
                "文件路径已自动填入"
            )

        except (
            OSError,
            ValueError,
            RuntimeError,
        ) as error:

            QMessageBox.warning(
                self,
                "页面联动失败",
                str(error),
            )

    @Slot(int)
    def _switch_page(
        self,
        index: int,
    ) -> None:
        """根据导航索引切换功能页面。"""

        if 0 <= index < self.pages.count():

            self.pages.setCurrentIndex(
                index
            )

            item = self.navigation.item(
                index
            )

            if item is not None:

                self.statusBar().showMessage(
                    f"当前页面：{item.text()[5:]}"
                )

    # ==================== 关于系统 ====================

    def _about_page(self) -> QWidget:
        """创建系统介绍及技术信息页面。"""

        page = QWidget()

        layout = QVBoxLayout(page)

        layout.setContentsMargins(
            32, 28, 32, 24
        )

        layout.setSpacing(14)

        heading = QLabel("关于系统")

        heading.setObjectName(
            "pageTitle"
        )

        layout.addWidget(heading)

        layout.addStretch()

        logo = QLabel("HF")

        logo.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        logo.setStyleSheet(
            "font-size: 72px;"
            "font-weight: bold;"
            "color: #6395dc;"
        )

        layout.addWidget(logo)

        name = QLabel("Huffman Studio")

        name.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        name.setStyleSheet(
            "font-size: 30px;"
            "font-weight: bold;"
        )

        layout.addWidget(name)

        info = QLabel(
            "Version 1.1.0\n\n"
            "哈夫曼编码与译码系统\n"
            "数据结构课程设计 · 选题 4.5\n\n"
            "开发语言：Python\n"
            "图形界面：PySide6\n"
            "文件格式：HUF1 (.cod)\n\n"
            "七种优先队列 · 两种哈夫曼树存储方式\n"
            "十四种数据结构组合方案\n"
            "自主实现哈夫曼编码与译码算法\n"
            "CRC32 文件完整性校验\n"
            "字节频率与编码效率分析\n"
            "多哈夫曼树可视化与静态数组节点表\n"
            "多规模控制变量性能对比实验\n"
            "54000 次正式性能实验\n"
            "1478 项自动化测试\n"
            "安全文件覆盖与功能页面联动"
        )

        info.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        info.setWordWrap(True)

        info.setStyleSheet(
            "color: #a0a5af;"
            "font-size: 15px;"
        )

        layout.addWidget(info)

        layout.addStretch()

        return page

    # ==================== 状态栏 ====================

    def _create_status_bar(self) -> None:
        """创建底部系统状态栏。"""

        status = QStatusBar()

        self.setStatusBar(status)

        status.showMessage(
            "系统就绪"
        )

        version = QLabel(
            "Python  |  PySide6  |  HUF1"
        )

        status.addPermanentWidget(
            version
        )

    # ==================== 后台任务保护 ====================

    def _has_busy_task(self) -> bool:
        """检查全部页面的后台任务状态。"""

        return any(
            page.is_busy()
            for page in self.task_pages
        )

    @Slot(bool)
    def _on_busy_changed(
        self,
        busy: bool,
    ) -> None:
        """根据后台任务状态管理导航栏。"""

        has_task = (
            busy or self._has_busy_task()
        )

        self.navigation.setEnabled(
            not has_task
        )

        if has_task:

            self.statusBar().showMessage(
                "后台任务正在运行……"
            )

        else:

            self.statusBar().showMessage(
                "任务已结束，系统就绪"
            )

    def closeEvent(
        self,
        event: QCloseEvent,
    ) -> None:
        """防止后台任务运行期间关闭程序。"""

        if self._has_busy_task():

            QMessageBox.warning(
                self,
                "任务正在运行",
                "当前任务尚未结束，"
                "请在任务完成后关闭程序。",
            )

            event.ignore()

            return

        event.accept()
