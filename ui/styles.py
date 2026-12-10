
"""Huffman Studio 全局界面样式。"""

DARK_STYLE = """
QWidget {
    background-color: #1e1f22;
    color: #dfe1e5;
    font-family: "Microsoft YaHei UI";
    font-size: 13px;
}

QFrame#sidebar {
    background-color: #25262b;
    border-right: 1px solid #393b40;
}

QLabel#brand {
    color: #a5c9ff;
    font-size: 22px;
    font-weight: bold;
}

QLabel#subtitle {
    color: #858b98;
    font-size: 12px;
}

QLabel#pageTitle {
    font-size: 26px;
    font-weight: bold;
}

QLabel#pageDescription {
    color: #9298a3;
    font-size: 13px;
}

QLabel#statValue {
    color: #a5c9ff;
    font-size: 25px;
    font-weight: bold;
}

QListWidget {
    background-color: #25262b;
    border: none;
    outline: none;
    padding: 5px;
}

QListWidget::item {
    padding: 13px 16px;
    margin: 3px;
    border-radius: 6px;
}

QListWidget::item:hover {
    background-color: #303239;
}

QListWidget::item:selected {
    background-color: #314966;
    color: #a5c9ff;
}

QLineEdit, QComboBox, QSpinBox {
    background-color: #292b30;
    border: 1px solid #474950;
    border-radius: 5px;
    padding: 9px;
    min-height: 22px;
    selection-background-color: #3574c5;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #6395dc;
}

QComboBox QAbstractItemView {
    background-color: #292b30;
    selection-background-color: #314966;
    border: 1px solid #474950;
}

QPushButton {
    background-color: #35373d;
    border: 1px solid #474950;
    border-radius: 5px;
    padding: 9px 16px;
}

QPushButton:hover {
    background-color: #454850;
}

QPushButton:pressed {
    background-color: #292b30;
}

QPushButton#primaryButton {
    background-color: #3574c5;
    border: none;
    color: white;
    font-size: 14px;
    font-weight: bold;
    min-height: 28px;
}

QPushButton#primaryButton:hover {
    background-color: #4386dc;
}

QPushButton:disabled, QPushButton#primaryButton:disabled {
    background-color: #303239;
    color: #777b85;
}

QFrame#statCard {
    background-color: #292b30;
    border: 1px solid #3b3d44;
    border-radius: 8px;
}

QFrame#statCard QLabel {
    background-color: transparent;
}

QPlainTextEdit {
    background-color: #17181b;
    border: 1px solid #393b40;
    border-radius: 5px;
    padding: 10px;
    color: #92c5a5;
    font-family: "Consolas", "Microsoft YaHei UI";
    font-size: 12px;
}

QStatusBar {
    background-color: #25262b;
    border-top: 1px solid #393b40;
    color: #a0a5af;
}

QStatusBar::item {
    border: none;
}

QProgressBar {
    background-color: #292b30;
    border: none;
    border-radius: 4px;
    text-align: center;
    min-height: 8px;
}

QProgressBar::chunk {
    background-color: #3574c5;
    border-radius: 4px;
}

QToolTip {
    background-color: #35373d;
    color: #dfe1e5;
    border: 1px solid #555861;
    padding: 5px;
}
"""

# 编码分析表格的统一样式。
DARK_STYLE += """
QTableWidget {
    background-color: #25262b;
    alternate-background-color: #2b2d32;
    border: 1px solid #3b3d44;
    border-radius: 6px;
    gridline-color: #3b3d44;
    selection-background-color: #314966;
    selection-color: #dfe1e5;
    outline: none;
}

QTableWidget::item {
    padding: 6px;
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
    padding: 10px;
    font-weight: bold;
}

QTableCornerButton::section {
    background-color: #34373e;
    border: none;
}

QScrollBar:vertical {
    background: #25262b;
    width: 10px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #555861;
    border-radius: 5px;
    min-height: 25px;
}

QScrollBar::handle:vertical:hover {
    background: #707580;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {
    background: transparent;
}

QFrame#sidebar QLabel {
    background-color: transparent;
}
"""
