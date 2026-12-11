"""统一的哈夫曼树存储方式选择与核心算法调用接口。"""
from collections.abc import Mapping

from huffman import Node, build_tree, build_codes, decode
from array_tree import ArrayTree, build_array_tree, build_array_codes, decode_array

QUEUE_TYPES = ("heap", "list", "linked", "circular", "doubly", "circular_doubly", "static")
TREE_TYPES = ("pointer", "array")
Tree = Node | ArrayTree | None


def build_selected_tree(freqs: Mapping[int, int], queue_type: str = "heap", tree_type: str = "pointer") -> Tree:
    """按指定存储结构直接建树，不进行两种树之间的转换。"""
    if tree_type == "pointer":
        return build_tree(freqs, queue_type)
    if tree_type == "array":
        return build_array_tree(freqs, queue_type)
    raise ValueError(f"未知的哈夫曼树存储类型：{tree_type}")


def selected_codes(tree: Tree) -> dict[int, str]:
    """根据实际树类型选择编码算法。"""
    if isinstance(tree, ArrayTree):
        return build_array_codes(tree)
    return build_codes(tree)


def decode_selected(stream: bytes, tree: Tree, length: int, padding: int) -> bytes:
    """根据实际树类型选择译码算法。"""
    if isinstance(tree, ArrayTree):
        return decode_array(stream, tree, length, padding)
    return decode(stream, tree, length, padding)
