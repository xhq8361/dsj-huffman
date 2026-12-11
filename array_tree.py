"""静态数组哈夫曼树：使用整数下标连接节点，建树期间不扩容。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from queues import (
    MinHeapQueue, UnsortedListQueue, SortedLinkedQueue,
    CircularSinglyLinkedQueue, DoublyLinkedQueue,
    CircularDoublyLinkedQueue, StaticLinkedQueue,
)

NULL_INDEX = -1


@dataclass(frozen=True)
class ArrayNode:
    """数组节点；parent、left、right 均为数组下标。"""

    freq: int
    symbol: int | None = None
    parent: int = NULL_INDEX
    left: int = NULL_INDEX
    right: int = NULL_INDEX
    order: int = 0

    @property
    def is_leaf(self) -> bool:
        return self.symbol is not None

    def priority(self) -> tuple[int, int, int]:
        if self.symbol is not None:
            return self.freq, 0, self.symbol
        return self.freq, 1, self.order


@dataclass(frozen=True)
class ArrayTree:
    """建树完成后的只读节点表；空树的根下标为 -1。"""

    nodes: tuple[ArrayNode, ...]
    root: int = NULL_INDEX


@dataclass(frozen=True)
class _QueueEntry:
    """队列只保存节点下标及比较键，不持有子树引用。"""

    index: int
    key: tuple[int, int, int]

    def __lt__(self, other: _QueueEntry) -> bool:
        return self.key < other.key


def build_array_tree(
    freqs: Mapping[int, int], queue_type: str = "heap"
) -> ArrayTree:
    """直接在预分配的 2n-1 个槽位中构造哈夫曼树。"""
    factories = {
        "heap": MinHeapQueue,
        "list": UnsortedListQueue,
        "linked": SortedLinkedQueue,
        "circular": CircularSinglyLinkedQueue,
        "doubly": DoublyLinkedQueue,
        "circular_doubly": CircularDoublyLinkedQueue,
    }
    n = len(freqs)
    if queue_type == "static":
        queue = StaticLinkedQueue[_QueueEntry](capacity=n)
    elif queue_type in factories:
        queue = factories[queue_type]()
    else:
        raise ValueError(f"未知的优先队列类型：{queue_type}")

    # 一次性分配全部节点槽位，不使用 append 或动态扩容。
    nodes: list[ArrayNode | None] = [None] * max(0, 2 * n - 1)
    used = 0

    def get(index: int) -> ArrayNode:
        node = nodes[index]
        assert node is not None
        return node

    def set_parent(index: int, parent: int) -> None:
        node = get(index)
        nodes[index] = ArrayNode(
            freq=node.freq, symbol=node.symbol, parent=parent,
            left=node.left, right=node.right, order=node.order,
        )

    for symbol, freq in sorted(freqs.items()):
        if not 0 <= symbol <= 255:
            raise ValueError("符号必须在 0～255 之间")
        if freq <= 0:
            raise ValueError("字符频率必须为正数")
        node = ArrayNode(freq=freq, symbol=symbol)
        nodes[used] = node
        queue.push(_QueueEntry(used, node.priority()))
        used += 1

    if n == 0:
        return ArrayTree(())

    order = 0
    while len(queue) > 1:
        left = queue.pop().index
        right = queue.pop().index
        parent = ArrayNode(
            freq=get(left).freq + get(right).freq,
            left=left, right=right, order=order,
        )
        nodes[used] = parent
        set_parent(left, used)
        set_parent(right, used)
        queue.push(_QueueEntry(used, parent.priority()))
        used += 1
        order += 1

    root = queue.pop().index
    assert used == len(nodes)
    # 冻结已填满的节点表，避免调用方改变树的容量或节点内容。
    return ArrayTree(tuple(get(i) for i in range(used)), root)


def build_array_codes(tree: ArrayTree) -> dict[int, str]:
    """沿叶节点的双亲游标回溯，生成与链式树一致的编码表。"""
    if tree.root == NULL_INDEX:
        if tree.nodes:
            raise ValueError("空树不能包含节点")
        return {}
    if not 0 <= tree.root < len(tree.nodes):
        raise ValueError("根节点下标越界")
    if tree.nodes[tree.root].parent != NULL_INDEX:
        raise ValueError("根节点不能存在双亲")

    codes: dict[int, str] = {}
    for index, node in enumerate(tree.nodes):
        if not node.is_leaf:
            continue
        assert node.symbol is not None
        if node.symbol in codes:
            raise ValueError("重复的叶节点符号")
        bits: list[str] = []
        current = index
        while current != tree.root:
            parent = tree.nodes[current].parent
            # 建树时父节点总在子节点之后，亦可防止循环回溯。
            if not current < parent < len(tree.nodes):
                raise ValueError("无效的双亲节点下标")
            parent_node = tree.nodes[parent]
            if parent_node.left == current and parent_node.right != current:
                bits.append("0")
            elif parent_node.right == current and parent_node.left != current:
                bits.append("1")
            else:
                raise ValueError("双亲与孩子的游标关系不一致")
            current = parent
        codes[node.symbol] = "".join(reversed(bits)) or "0"
    return codes
