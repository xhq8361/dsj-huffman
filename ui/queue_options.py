"""统一管理 GUI 优先队列选项。"""

from PySide6.QtWidgets import QComboBox
from services.tree_service import QUEUE_TYPES

QUEUE_LABELS = {
    "heap": "二叉最小堆（推荐）",
    "list": "无序顺序表",
    "linked": "有序单链表",
    "circular": "有序循环单链表",
    "doubly": "有序双向链表",
    "circular_doubly": "有序循环双链表",
    "static": "有序静态链表",
}


def populate_queue_combo(combo: QComboBox, *, show_complexity: bool = False) -> None:
    """按统一顺序填充队列选项，默认使用最小堆。"""
    combo.clear()
    for queue_type in QUEUE_TYPES:
        label = QUEUE_LABELS[queue_type]
        if show_complexity:
            complexity = "O(n log n)" if queue_type == "heap" else "O(n²)"
            label += f" — {complexity}"
        combo.addItem(label, queue_type)
    combo.setCurrentIndex(combo.findData("heap"))
    combo.setToolTip("选择构建哈夫曼树使用的优先队列")
