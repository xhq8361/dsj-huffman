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


def _validate_decode_tree(tree: ArrayTree) -> None:
    """检查静态树的游标、权值和节点连接，防止错误结构进入译码。"""
    nodes = tree.nodes
    root = tree.root
    if root == NULL_INDEX:
        if nodes:
            raise ValueError("空树不能包含节点")
        return
    if not 0 <= root < len(nodes):
        raise ValueError("根节点下标越界")

    symbols: set[int] = set()
    for index, node in enumerate(nodes):
        if node.freq <= 0:
            raise ValueError("节点权值必须为正数")
        if index == root:
            if node.parent != NULL_INDEX:
                raise ValueError("根节点不能存在双亲")
        else:
            # 父节点总在子节点之后；每条双亲路径必须到达唯一的根。
            if not index < node.parent < len(nodes):
                raise ValueError("无效的双亲节点下标")
            parent = nodes[node.parent]
            if parent.is_leaf or (parent.left == index) == (parent.right == index):
                raise ValueError("双亲与孩子的游标关系不一致")

        if node.is_leaf:
            assert node.symbol is not None
            if not 0 <= node.symbol <= 255 or node.symbol in symbols:
                raise ValueError("叶节点符号非法或重复")
            symbols.add(node.symbol)
            if node.left != NULL_INDEX or node.right != NULL_INDEX:
                raise ValueError("叶节点不能包含孩子")
        else:
            left, right = node.left, node.right
            if not (0 <= left < index and 0 <= right < index and left != right):
                raise ValueError("无效的孩子节点下标")
            if nodes[left].parent != index or nodes[right].parent != index:
                raise ValueError("双亲与孩子的游标关系不一致")
            if node.freq != nodes[left].freq + nodes[right].freq:
                raise ValueError("内部节点权值与孩子权值之和不一致")


def decode_array(
    stream: bytes,
    tree: ArrayTree,
    length: int,
    padding: int,
) -> bytes:
    """沿左右孩子游标解析位流，不构造链式树；非法输入引发 ValueError。"""
    # 延迟导入，使静态数组的建树和编码表操作不依赖位流模块。
    from bitio import BitReader

    if length < 0:
        raise ValueError("原始数据长度不能为负数")

    reader = BitReader(stream, padding)
    _validate_decode_tree(tree)
    root = tree.root
    if root == NULL_INDEX:
        if length != 0 or reader.remaining() != 0:
            raise ValueError("空哈夫曼树与编码数据不匹配")
        return b""

    nodes = tree.nodes
    root_node = nodes[root]
    if length == 0 or root_node.freq != length:
        raise ValueError("哈夫曼树权值与原始数据长度不匹配")

    # 单字符树没有分支，仍按原格式规定使用一位 0 表示一个字符。
    if root_node.symbol is not None:
        if reader.remaining() != length:
            raise ValueError("单字符编码长度错误")
        while reader.remaining() > 0:
            if reader.read_bit() != 0:
                raise ValueError("单字符编码必须为 0")
        return bytes([root_node.symbol]) * length

    result = bytearray()
    current = root
    while reader.remaining() > 0:
        node = nodes[current]
        current = node.left if reader.read_bit() == 0 else node.right
        # 结构已预先验证，孩子游标均在合法范围内。
        symbol = nodes[current].symbol
        if symbol is not None:
            result.append(symbol)
            current = root
            if len(result) > length:
                raise ValueError("译码结果超过原始数据长度")

    if current != root:
        raise ValueError("位流末尾存在不完整的哈夫曼编码")
    if len(result) != length:
        raise ValueError("译码结果与原始数据长度不一致")
    return bytes(result)
