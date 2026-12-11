"""直接展示静态数组哈夫曼树的真实节点表。"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QDialogButtonBox,
)
from array_tree import ArrayTree
from services.analysis_service import display_symbol


class ArrayTableDialog(QDialog):
    """只读节点表；行号与原始数组下标一一对应。"""

    def __init__(self, tree: ArrayTree, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("静态数组节点表")
        self.resize(820, 460)
        layout = QVBoxLayout(self)
        self.summary_label = QLabel(
            f"节点数：{len(tree.nodes)} | 根节点下标：{tree.root} | -1 表示空游标"
        )
        layout.addWidget(self.summary_label)
        self.table = QTableWidget(len(tree.nodes), 6, self)
        self.table.setHorizontalHeaderLabels(
            ["下标", "符号", "权值", "双亲下标", "左孩子下标", "右孩子下标"]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(False)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for index, node in enumerate(tree.nodes):
            values = (index, display_symbol(node.symbol) if node.symbol is not None else "—",
                      node.freq, node.parent, node.left, node.right)
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if index == tree.root:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                    item.setToolTip("根节点")
                self.table.setItem(index, column, item)
        layout.addWidget(self.table, 1)
        if not tree.nodes:
            layout.addWidget(QLabel("空文件：没有节点，根下标为 -1。"))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
