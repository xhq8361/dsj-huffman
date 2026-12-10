
"""哈夫曼核心算法的单元测试。"""

from collections import Counter

import pytest

from huffman import (
    Node,
    build_tree,
    build_codes,
    encode,
    decode,
)


@pytest.fixture(params=["heap", "list", "linked"])
def queue_type(request: pytest.FixtureRequest) -> str:
    """使用相同测试验证三种优先队列。"""
    return request.param


def test_two_symbols(queue_type: str) -> None:
    """验证两个符号的编码及根节点权值。"""
    root = build_tree({65: 3, 66: 7}, queue_type)

    assert root is not None
    assert root.freq == 10
    assert build_codes(root) == {65: "0", 66: "1"}


def test_single_symbol(queue_type: str) -> None:
    """验证单字符文件使用一位零编码。"""
    data = b"AAAAA"
    root = build_tree(Counter(data), queue_type)

    assert root is not None
    assert root.is_leaf

    codes = build_codes(root)

    assert codes == {65: "0"}

    stream, padding = encode(data, codes)

    assert stream == b"\x00"
    assert padding == 3
    assert decode(stream, root, len(data), padding) == data


def test_empty_data(queue_type: str) -> None:
    """验证空数据不产生哈夫曼树和位流。"""
    root = build_tree({}, queue_type)

    assert root is None
    assert build_codes(root) == {}

    stream, padding = encode(b"", {})

    assert stream == b""
    assert padding == 0
    assert decode(stream, root, 0, padding) == b""


def test_equal_frequency(queue_type: str) -> None:
    """验证相同权值的叶子节点按符号值排序。"""
    freqs = {68: 1, 66: 1, 65: 1, 67: 1}
    root = build_tree(freqs, queue_type)

    assert build_codes(root) == {
        65: "00",
        66: "01",
        67: "10",
        68: "11",
    }


def test_leaf_internal_tie(queue_type: str) -> None:
    """验证权值相同时叶子节点优先于内部节点。"""
    root = build_tree({65: 1, 66: 1, 67: 2}, queue_type)

    assert build_codes(root) == {
        67: "0",
        65: "10",
        66: "11",
    }


def test_prefix_property(queue_type: str) -> None:
    """验证任何编码都不是其他编码的前缀。"""
    freqs = {
        65: 5,
        66: 9,
        67: 12,
        68: 13,
        69: 16,
        70: 45,
    }

    codes = list(
        build_codes(build_tree(freqs, queue_type)).values()
    )

    for i, first in enumerate(codes):
        for j, second in enumerate(codes):
            if i != j:
                assert not second.startswith(first)


def test_weighted_path_length(queue_type: str) -> None:
    """验证经典哈夫曼树的带权路径长度为 224。"""
    freqs = {
        65: 5,
        66: 9,
        67: 12,
        68: 13,
        69: 16,
        70: 45,
    }

    codes = build_codes(build_tree(freqs, queue_type))

    cost = sum(
        freq * len(codes[symbol])
        for symbol, freq in freqs.items()
    )

    assert cost == 224


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"A",
        b"AAAAABBCD",
        b"Hello, World!",
        b"The quick brown fox jumps over the lazy dog.",
        "你好，哈夫曼编码！".encode("utf-8"),
        bytes(range(256)),
        b"ABCD" * 1000,
    ],
)
def test_roundtrip(data: bytes, queue_type: str) -> None:
    """验证各种原始字节序列均可无损还原。"""
    root = build_tree(Counter(data), queue_type)
    codes = build_codes(root)

    stream, padding = encode(data, codes)
    result = decode(stream, root, len(data), padding)

    assert result == data


def test_all_queues_same_tree() -> None:
    """验证不同优先队列构建的树完全一致。"""
    data = b"AAAABBBBCCDDDEEFF"
    freqs = Counter(data)

    heap_tree = build_tree(freqs, "heap")
    list_tree = build_tree(freqs, "list")
    linked_tree = build_tree(freqs, "linked")

    assert heap_tree == list_tree == linked_tree


def test_invalid_queue_type() -> None:
    """验证未知的优先队列类型会被拒绝。"""
    with pytest.raises(ValueError):
        build_tree({65: 1}, "unknown")


@pytest.mark.parametrize(
    "freqs",
    [
        {-1: 1},
        {256: 1},
        {65: 0},
        {65: -1},
    ],
)
def test_invalid_frequency(freqs: dict[int, int]) -> None:
    """验证非法符号和频率不能用于建树。"""
    with pytest.raises(ValueError):
        build_tree(freqs)


def test_missing_code() -> None:
    """验证缺少编码的符号不能被编码。"""
    with pytest.raises(ValueError):
        encode(b"AB", {65: "0"})


@pytest.mark.parametrize("code", ["", "102", "abc"])
def test_invalid_code(code: str) -> None:
    """验证非法编码字符串会被拒绝。"""
    with pytest.raises(ValueError):
        encode(b"A", {65: code})


def test_invalid_length() -> None:
    """验证非法原始数据长度会被拒绝。"""
    with pytest.raises(ValueError):
        decode(b"", None, -1, 0)


def test_truncated_stream() -> None:
    """验证截断后的位流不能被正常译码。"""
    data = b"ABABABAB"
    root = build_tree(Counter(data))

    with pytest.raises(ValueError):
        decode(b"", root, len(data), 0)


def test_extra_bits() -> None:
    """验证多余的有效位不能被静默忽略。"""
    root = build_tree({65: 1, 66: 1})

    with pytest.raises(ValueError):
        decode(b"\x00", root, 2, 5)


def test_incomplete_code() -> None:
    """验证位流末尾的不完整编码。"""
    root = build_tree({65: 1, 66: 1, 67: 2})

    # 只有一个有效位 1，无法完成该分支的译码。
    with pytest.raises(ValueError):
        decode(b"\x80", root, 4, 7)


def test_invalid_single_symbol_stream() -> None:
    """验证单字符位流中的非法编码。"""
    root = Node(freq=1, symbol=65)

    with pytest.raises(ValueError):
        decode(b"\x80", root, 1, 7)
