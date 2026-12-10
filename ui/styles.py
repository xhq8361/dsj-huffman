
"""Huffman Studio 全局深色主题样式。"""

DARK_STYLE = """
/* ==================== 全局样式 ==================== */

QWidget {
    background-color: #1e1f22;
    color: #dfe1e5;
    font-family: "Microsoft YaHei UI";
    font-size: 13px;
}

QLabel {
    background-color: transparent;
}

QLabel#brand {
    color: #a5c9ff;
    font-size: 20px;
    font-weight: bold;
}

QLabel#subtitle {
    color: #9298a3;
    font-size: 12px;
}

QLabel#pageTitle {
    font-size: 24px;
    font-weight: bold;
    color: #e5e7eb;
}

QLabel#pageDescription {
    color: #9298a3;
    font-size: 12px;
}

QLabel#statValue {
    color: #a5c9ff;
    font-size: 21px;
    font-weight: bold;
}


/* ==================== 侧边导航 ==================== */

QFrame#sidebar {
    background-color: #25262b;
    border-right: 1px solid #393b40;
}

QFrame#sidebar QLabel {
    background-color: transparent;
}

QListWidget {
    background-color: #25262b;
    border: none;
    outline: none;
    padding: 4px;
}

QListWidget::item {
    padding: 10px 14px;
    margin: 2px;
    border-radius: 5px;
}

QListWidget::item:hover {
    background-color: #303239;
}

QListWidget::item:selected {
    background-color: #314966;
    color: #a5c9ff;
}

QListWidget::item:disabled {
    color: #777b85;
}


/* ==================== 输入控件 ==================== */

QLineEdit,
QComboBox,
QSpinBox {
    background-color: #292b30;
    border: 1px solid #474950;
    border-radius: 5px;
    padding: 6px 10px;
    min-height: 18px;
    selection-background-color: #3574c5;
    selection-color: #ffffff;
}

QLineEdit:hover,
QComboBox:hover,
QSpinBox:hover {
    border-color: #60636b;
}

QLineEdit:focus,
QComboBox:focus,
QSpinBox:focus {
    border-color: #6395dc;
}

QLineEdit:read-only {
    color: #a0a5af;
}

QLineEdit:disabled,
QComboBox:disabled,
QSpinBox:disabled {
    background-color: #25262b;
    color: #777b85;
    border-color: #393b40;
}

QComboBox QAbstractItemView {
    background-color: #292b30;
    selection-background-color: #314966;
    selection-color: #a5c9ff;
    border: 1px solid #474950;
    outline: none;
}


/* ==================== 按钮 ==================== */

QPushButton {
    background-color: #35373d;
    border: 1px solid #474950;
    border-radius: 5px;
    padding: 6px 14px;
    min-height: 18px;
}

QPushButton:hover {
    background-color: #454850;
    border-color: #60636b;
}

QPushButton:pressed {
    background-color: #292b30;
}

QPushButton:focus {
    border-color: #6395dc;
}

QPushButton#primaryButton {
    background-color: #3574c5;
    border: 1px solid transparent;
    color: #ffffff;
    font-size: 13px;
    font-weight: bold;
    min-height: 20px;
}

QPushButton#primaryButton:hover {
    background-color: #4386dc;
}

QPushButton#primaryButton:pressed {
    background-color: #2c62a8;
}

QPushButton#primaryButton:focus {
    border-color: #a5c9ff;
}

QPushButton:disabled,
QPushButton#primaryButton:disabled {
    background-color: #303239;
    color: #777b85;
    border-color: #393b40;
}


/* ==================== 统计卡片 ==================== */

QFrame#statCard {
    background-color: #292b30;
    border: 1px solid #3b3d44;
    border-radius: 6px;
}

QFrame#statCard QLabel {
    background-color: transparent;
    border: none;
}


/* ==================== 进度条 ==================== */

QProgressBar {
    background-color: #292b30;
    border: none;
    border-radius: 3px;
    text-align: center;
    min-height: 14px;
    max-height: 18px;
    font-size: 11px;
    color: #e5e7eb;
}

QProgressBar::chunk {
    background-color: #3574c5;
    border-radius: 3px;
}


/* ==================== 日志区域 ==================== */

QPlainTextEdit {
    background-color: #17181b;
    border: 1px solid #393b40;
    border-radius: 5px;
    padding: 8px;
    color: #92c5a5;
    font-family: "Consolas", "Microsoft YaHei UI";
    font-size: 12px;
    selection-background-color: #314966;
}


/* ==================== 数据表格 ==================== */

QTableWidget {
    background-color: #25262b;
    alternate-background-color: #2b2d32;
    border: 1px solid #3b3d44;
    border-radius: 5px;
    gridline-color: #393b40;
    selection-background-color: #314966;
    selection-color: #dfe1e5;
    outline: none;
}

QTableWidget::item {
    padding: 3px 5px;
}

QTableWidget::item:selected {
    background-color: #314966;
    color: #a5c9ff;
}

QHeaderView::section {
    background-color: #34373e;
    color: #dfe1e5;
    border: none;
    border-right: 1px solid #474950;
    border-bottom: 1px solid #474950;
    padding: 6px 8px;
    font-weight: bold;
    font-size: 12px;
}

QTableCornerButton::section {
    background-color: #34373e;
    border: none;
}


/* ==================== 垂直滚动条 ==================== */

QScrollBar:vertical {
    background-color: #25262b;
    width: 10px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #555861;
    border-radius: 5px;
    min-height: 25px;
}

QScrollBar::handle:vertical:hover {
    background-color: #707580;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {
    background-color: transparent;
}


/* ==================== 水平滚动条 ==================== */

QScrollBar:horizontal {
    background-color: #25262b;
    height: 10px;
    margin: 0;
}

QScrollBar::handle:horizontal {
    background-color: #555861;
    border-radius: 5px;
    min-width: 25px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #707580;
}

QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal {
    width: 0;
}

QScrollBar::add-page:horizontal,
QScrollBar::sub-page:horizontal {
    background-color: transparent;
}


/* ==================== 可拖动分隔器 ==================== */

QSplitter::handle {
    background-color: #393b40;
}

QSplitter::handle:vertical {
    height: 6px;
}

QSplitter::handle:horizontal {
    width: 6px;
}

QSplitter::handle:hover {
    background-color: #6395dc;
}

QSplitter::handle:pressed {
    background-color: #3574c5;
}


/* ==================== 图形视图 ==================== */

QGraphicsView {
    background-color: #17181b;
    border: 1px solid #393b40;
    border-radius: 5px;
}


/* ==================== 状态栏 ==================== */

QStatusBar {
    background-color: #25262b;
    border-top: 1px solid #393b40;
    color: #a0a5af;
    font-size: 12px;
}

QStatusBar::item {
    border: none;
}

QStatusBar QLabel {
    background-color: transparent;
    color: #a0a5af;
    font-size: 12px;
}


/* ==================== 对话框 ==================== */

QMessageBox {
    background-color: #25262b;
}

QMessageBox QLabel {
    background-color: transparent;
    color: #dfe1e5;
}

QToolTip {
    background-color: #35373d;
    color: #dfe1e5;
    border: 1px solid #555861;
    padding: 5px;
    font-size: 12px;
}

"""
