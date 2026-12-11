"""GUI 树存储选项及静态数组节点的只读绘图视图。"""
from __future__ import annotations
from dataclasses import dataclass
from PySide6.QtWidgets import QComboBox
from array_tree import ArrayTree
from services.tree_service import TREE_TYPES

TREE_LABELS = {"pointer": "链式存储（默认）", "array": "静态数组存储"}


def populate_tree_combo(combo: QComboBox) -> None:
    combo.clear()
    for tree_type in TREE_TYPES:
        combo.addItem(TREE_LABELS[tree_type], tree_type)
    combo.setCurrentIndex(combo.findData("pointer"))
    combo.setToolTip("选择哈夫曼树自身的存储结构")


@dataclass(frozen=True)
class ArrayNodeView:
    """仅持有数组和下标；绘图时按游标访问，不重建链式树。"""
    tree: ArrayTree
    index: int

    @property
    def freq(self) -> int:
        return self.tree.nodes[self.index].freq

    @property
    def symbol(self) -> int | None:
        return self.tree.nodes[self.index].symbol

    @property
    def is_leaf(self) -> bool:
        return self.tree.nodes[self.index].is_leaf

    @property
    def left(self) -> ArrayNodeView | None:
        index = self.tree.nodes[self.index].left
        return ArrayNodeView(self.tree, index) if index >= 0 else None

    @property
    def right(self) -> ArrayNodeView | None:
        index = self.tree.nodes[self.index].right
        return ArrayNodeView(self.tree, index) if index >= 0 else None
