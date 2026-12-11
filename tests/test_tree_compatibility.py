"""验证链式树与静态数组树的结构、编码及跨实现译码兼容性。"""
from collections import Counter
import random

import pytest

from array_tree import ArrayTree, build_array_tree, build_array_codes, decode_array
from huffman import Node, build_tree, build_codes, encode, decode

QUEUE_TYPES = ('heap', 'list', 'linked', 'circular', 'doubly',
               'circular_doubly', 'static')


def _random_bytes() -> bytes:
    rng = random.Random(42)
    return bytes(rng.randrange(256) for _ in range(4096))


CASES = [
    pytest.param(b'', id='empty'),
    pytest.param(b'A' * 37, id='single'),
    pytest.param(b'AAAAABBCD', id='demo'),
    pytest.param(b'AB' * 31, id='two-equal'),
    pytest.param(bytes(range(32)) * 3, id='equal-weights'),
    pytest.param(bytes(range(256)), id='all-256'),
    pytest.param(bytes(range(256)) * 2 + b'\x00' * 1000, id='skewed'),
    pytest.param('哈夫曼编码 Huffman\n'.encode('utf-8'), id='utf8'),
    pytest.param(_random_bytes(), id='random'),
]


def _linked_signature(node: Node | None) -> tuple | None:
    if node is None:
        return None
    return (node.freq, node.symbol, node.order,
            _linked_signature(node.left), _linked_signature(node.right))


def _array_signature(tree: ArrayTree, index: int) -> tuple | None:
    if index == -1:
        return None
    node = tree.nodes[index]
    return (node.freq, node.symbol, node.order,
            _array_signature(tree, node.left), _array_signature(tree, node.right))


@pytest.mark.parametrize('array_queue', QUEUE_TYPES)
@pytest.mark.parametrize('linked_queue', QUEUE_TYPES)
@pytest.mark.parametrize('data', CASES)
def test_cross_tree_compatibility(data, linked_queue, array_queue):
    freqs = Counter(data)
    linked = build_tree(freqs, linked_queue)
    array = build_array_tree(freqs, array_queue)
    assert _linked_signature(linked) == _array_signature(array, array.root)
    linked_codes = build_codes(linked)
    array_codes = build_array_codes(array)
    assert linked_codes == array_codes
    assert set(array_codes) == set(freqs)
    linked_stream, linked_padding = encode(data, linked_codes)
    array_stream, array_padding = encode(data, array_codes)
    assert (linked_stream, linked_padding) == (array_stream, array_padding)
    # 两个方向分别使用另一种存储结构直接译码。
    assert decode_array(linked_stream, array, len(data), linked_padding) == data
    assert decode(array_stream, linked, len(data), array_padding) == data
    assert len(array_stream) * 8 - array_padding == sum(
        freqs[symbol] * len(code) for symbol, code in array_codes.items()
    )


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
def test_known_demo_cross_decode(queue_type):
    data = b'AAAAABBCD'
    freqs = Counter(data)
    linked = build_tree(freqs, queue_type)
    array = build_array_tree(freqs, queue_type)
    expected = {65: '1', 66: '00', 67: '010', 68: '011'}
    assert build_codes(linked) == build_array_codes(array) == expected
    assert encode(data, expected) == (bytes.fromhex('F826'), 1)
    assert decode(bytes.fromhex('F826'), linked, 9, 1) == data
    assert decode_array(bytes.fromhex('F826'), array, 9, 1) == data


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
@pytest.mark.parametrize('stream,length,padding,freqs', [
    (b'\x00', 1, 7, {}),  # 空树与非空数据不匹配
    (b'\x80', 1, 7, {65: 1}),  # 单字符非法编码
    (b'\x00', 2, 7, {65: 1, 66: 1}),  # 译码数量不足
    (bytes.fromhex('F826'), 10, 1, {65: 5, 66: 2, 67: 1, 68: 1}),  # 长度错误
])
def test_both_decoders_reject_invalid_stream(queue_type, stream, length, padding, freqs):
    linked = build_tree(freqs, queue_type)
    array = build_array_tree(freqs, queue_type)
    with pytest.raises(ValueError):
        decode(stream, linked, length, padding)
    with pytest.raises(ValueError):
        decode_array(stream, array, length, padding)
