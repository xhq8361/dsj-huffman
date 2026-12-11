
"""哈夫曼树构建、编码表生成以及编码译码模块。"""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping

from bitio import BitWriter, BitReader
from queues import (
    UnsortedListQueue,
    SortedLinkedQueue,
    MinHeapQueue,
    CircularSinglyLinkedQueue,
    DoublyLinkedQueue,
    CircularDoublyLinkedQueue,
    StaticLinkedQueue,
)


@dataclass(frozen=True)
class Node:
    """哈夫曼树节点，包含权值、符号及左右子树。"""

    freq: int
    symbol: int | None = None
    left: Node | None = None
    right: Node | None = None
    order: int = 0

    @property
    def is_leaf(self) -> bool:
        """判断当前节点是否为叶子节点。"""
        return self.symbol is not None

    def priority(self) -> tuple[int, int, int]:
        """返回确定性的节点优先级。"""
        if self.symbol is not None:
            return self.freq, 0, self.symbol

        return self.freq, 1, self.order

    def __lt__(self, other: Node) -> bool:
        """根据统一规则比较两个节点的优先级。"""
        return self.priority() < other.priority()


def build_tree(
    freqs: Mapping[int, int],
    queue_type: str = "heap",
) -> Node | None:
    """根据频率表构建哈夫曼树，非法参数引发 ValueError。"""

    queue: (
        MinHeapQueue[Node]
        | UnsortedListQueue[Node]
        | SortedLinkedQueue[Node]
        | CircularSinglyLinkedQueue[Node]
        | DoublyLinkedQueue[Node]
        | CircularDoublyLinkedQueue[Node]
        | StaticLinkedQueue[Node]
    )

    if queue_type == "heap":
        queue = MinHeapQueue()
    elif queue_type == "list":
        queue = UnsortedListQueue()
    elif queue_type == "linked":
        queue = SortedLinkedQueue()
    elif queue_type == "circular":
        queue = CircularSinglyLinkedQueue()
    elif queue_type == "doubly":
        queue = DoublyLinkedQueue()
    elif queue_type == "circular_doubly":
        queue = CircularDoublyLinkedQueue()
    elif queue_type == "static":
        queue = StaticLinkedQueue(capacity=len(freqs))
    else:
        raise ValueError(f"未知的优先队列类型：{queue_type}")

    # 对符号进行排序，使初始节点的插入顺序固定。
    for symbol, freq in sorted(freqs.items()):
        if not 0 <= symbol <= 255:
            raise ValueError("符号必须在 0～255 之间")

        if freq <= 0:
            raise ValueError("字符频率必须为正数")

        queue.push(Node(freq=freq, symbol=symbol))

    if len(queue) == 0:
        return None

    order = 0

    # 每次合并权值最小的两个节点，以最小化带权路径长度。
    while len(queue) > 1:
        left = queue.pop()
        right = queue.pop()

        parent = Node(
            freq=left.freq + right.freq,
            left=left,
            right=right,
            order=order,
        )

        queue.push(parent)
        order += 1

    return queue.pop()


def build_codes(root: Node | None) -> dict[int, str]:
    """遍历哈夫曼树并返回符号到编码的映射。"""

    codes: dict[int, str] = {}

    def visit(node: Node, prefix: str) -> None:
        """递归遍历子树，记录根节点到叶子的路径。"""
        if node.symbol is not None:
            # 单字符文件需要至少一位编码，避免产生空编码。
            codes[node.symbol] = prefix or "0"
            return

        if node.left is not None:
            visit(node.left, prefix + "0")

        if node.right is not None:
            visit(node.right, prefix + "1")

    if root is not None:
        visit(root, "")

    return codes


def encode(
    data: bytes,
    codes: Mapping[int, str],
) -> tuple[bytes, int]:
    """编码原始字节，返回位流和补齐位数。

    符号缺少编码或编码格式非法时引发 ValueError。
    """

    writer = BitWriter()

    # 提前将字符串编码转换为整数和位宽，
    # 避免对重复出现的字符反复进行转换。
    packed_codes: dict[int, tuple[int, int]] = {}

    for symbol, code in codes.items():
        if not code or any(bit not in "01" for bit in code):
            raise ValueError("哈夫曼编码必须为非空二进制序列")

        packed_codes[symbol] = (int(code, 2), len(code))

    for symbol in data:
        if symbol not in packed_codes:
            raise ValueError(f"符号 {symbol} 缺少哈夫曼编码")

        value, width = packed_codes[symbol]
        writer.write_bits(value, width)

    return writer.finish(), writer.padding


def decode(
    stream: bytes,
    root: Node | None,
    length: int,
    padding: int,
) -> bytes:
    """根据哈夫曼树还原原始字节。

    数据长度、树结构或位流不合法时引发 ValueError。
    """

    if length < 0:
        raise ValueError("原始数据长度不能为负数")

    reader = BitReader(stream, padding)

    if root is None:
        if length != 0 or reader.remaining() != 0:
            raise ValueError("空哈夫曼树与编码数据不匹配")

        return b""

    if length == 0 or root.freq != length:
        raise ValueError("哈夫曼树权值与原始数据长度不匹配")

    # 单字符树没有左右分支，需要单独处理。
    if root.symbol is not None:
        if reader.remaining() != length:
            raise ValueError("单字符编码长度错误")

        while reader.remaining() > 0:
            if reader.read_bit() != 0:
                raise ValueError("单字符编码必须为 0")

        return bytes([root.symbol]) * length

    result = bytearray()
    current = root

    while reader.remaining() > 0:
        bit = reader.read_bit()

        next_node = current.left if bit == 0 else current.right

        if next_node is None:
            raise ValueError("位流包含无效的哈夫曼编码")

        current = next_node

        # 到达叶节点后，一个符号译码完成，
        # 必须回到根节点开始解析下一个符号。
        if current.symbol is not None:
            result.append(current.symbol)
            current = root

            if len(result) > length:
                raise ValueError("译码结果超过原始数据长度")

    if current is not root:
        raise ValueError("位流末尾存在不完整的哈夫曼编码")

    if len(result) != length:
        raise ValueError("译码结果与原始数据长度不一致")

    return bytes(result)
