
"""Huffman Studio 主窗口与页面导航。"""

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
    """管理软件主窗口及全部功能页面。"""

    def __init__(self) -> None:
        """初始化主窗口及导航容器。"""

        super().__init__()

        self.setWindowTitle(
            "Huffman Studio v1.0 | "
            "哈夫曼编码与译码系统"
        )

        self.resize(1120, 780)

        self.setMinimumSize(
            900, 680
        )

        self.navigation = QListWidget()

        self.pages = QStackedWidget()

        self._build_ui()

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
            self.pages,
            1,
        )

        self._create_pages()

        self._create_status_bar()

        self.navigation.currentRowChanged.connect(
            self._switch_page
        )

        self.navigation.setCurrentRow(0)

    def _create_sidebar(self) -> QFrame:
        """创建软件品牌区域和功能导航。"""

        sidebar = QFrame()

        sidebar.setObjectName("sidebar")

        sidebar.setFixedWidth(220)

        layout = QVBoxLayout(sidebar)

        layout.setContentsMargins(
            12, 24, 12, 16
        )

        layout.setSpacing(8)

        brand = QLabel(
            "Huffman Studio"
        )

        brand.setObjectName("brand")

        brand.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        subtitle = QLabel(
            "数据结构课程设计"
        )

        subtitle.setObjectName(
            "subtitle"
        )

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
            self.navigation,
            1,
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

    def _create_pages(self) -> None:
        """注册全部功能页面及任务状态信号。"""

        self.encode_page = CodecPage(
            is_encode=True
        )

        self.decode_page = CodecPage(
            is_encode=False
        )

        self.analysis_page = AnalysisPage()

        self.tree_page = TreePage()

        self.benchmark_page = BenchmarkPage()

        # 统一管理所有具有后台线程的页面。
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

    def _about_page(self) -> QWidget:
        """创建软件介绍及技术信息页面。"""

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

        name = QLabel(
            "Huffman Studio"
        )

        name.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        name.setStyleSheet(
            "font-size: 30px;"
            "font-weight: bold;"
        )

        layout.addWidget(name)

        info = QLabel(
            "Version 1.0\n\n"
            "哈夫曼编码与译码系统\n"
            "数据结构课程设计 · 选题 4.5\n\n"
            "开发语言：Python\n"
            "图形界面：PySide6\n"
            "文件格式：HUF1 (.cod)\n\n"
            "无序顺序表 · 有序单链表 · 二叉最小堆\n"
            "自主实现哈夫曼编码与译码算法\n"
            "CRC32 文件完整性校验\n"
            "字节频率与编码效率分析\n"
            "哈夫曼树动态可视化\n"
            "多规模数据结构性能对比实验"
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

    def _create_status_bar(self) -> None:
        """创建底部状态栏。"""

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

    @Slot(int)
    def _switch_page(
        self,
        index: int,
    ) -> None:
        """根据导航索引切换功能页面。"""

        if 0 <= index < self.pages.count():

            self.pages.setCurrentIndex(index)

            item = self.navigation.item(index)

            if item is not None:

                self.statusBar().showMessage(
                    f"当前页面：{item.text()[5:]}"
                )

    def _has_busy_task(self) -> bool:
        """检查所有页面的后台任务状态。"""

        return any(
            page.is_busy()
            for page in self.task_pages
        )

    @Slot(bool)
    def _on_busy_changed(
        self,
        busy: bool,
    ) -> None:
        """根据后台任务状态控制导航与状态栏。"""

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
        """防止后台线程尚未结束时关闭程序。"""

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
