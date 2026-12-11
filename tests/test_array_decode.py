"""静态数组哈夫曼译码及位流异常测试。"""
from collections import Counter
from dataclasses import replace
import random

import pytest

from array_tree import ArrayTree, build_array_tree, build_array_codes, decode_array
from huffman import encode

QUEUE_TYPES = ('heap', 'list', 'linked', 'circular', 'doubly',
               'circular_doubly', 'static')


def pack(bits: str) -> tuple[bytes, int]:
    """独立构造高位在前的测试位流，不依赖生产编码函数。"""
    padding = (-len(bits)) % 8
    padded = bits + '0' * padding
    return bytes(int(padded[i:i + 8], 2) for i in range(0, len(padded), 8)), padding


def random_data() -> bytes:
    rng = random.Random(42)
    return bytes(rng.randrange(256) for _ in range(4096))


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
@pytest.mark.parametrize('data', [
    pytest.param(b'', id='empty'),
    pytest.param(b'A' * 37, id='single'),
    pytest.param(b'AAAAABBCD', id='demo'),
    pytest.param(b'AB' * 31, id='two-equal'),
    pytest.param(bytes(range(32)) * 3, id='equal'),
    pytest.param(bytes(range(256)), id='all-256'),
    pytest.param(bytes(range(256)) * 2 + b'\x00' * 1000, id='skewed'),
    pytest.param('哈夫曼编码 Huffman\n'.encode('utf-8'), id='utf8'),
    pytest.param(random_data(), id='random'),
])
def test_array_roundtrip(queue_type, data):
    tree = build_array_tree(Counter(data), queue_type)
    codes = build_array_codes(tree)
    stream, padding = encode(data, codes)
    assert (stream, padding) == pack(''.join(codes[s] for s in data))
    assert decode_array(stream, tree, len(data), padding) == data
    assert tree == build_array_tree(Counter(data), queue_type)


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
def test_known_stream(queue_type):
    tree = build_array_tree({65: 5, 66: 2, 67: 1, 68: 1}, queue_type)
    # 111110000010011 + 一位补零 = F8 26。
    assert decode_array(bytes.fromhex('F826'), tree, 9, 1) == b'AAAAABBCD'


@pytest.mark.parametrize('freqs,bits,length', [
    ({}, '', 1),                     # 空树、非零长度
    ({}, '0', 0),                    # 空树、非空位流
    ({65: 3}, '000', -1),            # 负长度
    ({65: 3}, '000', 0),             # 非空树、零长度
    ({65: 3}, '000', 4),             # 根权值不匹配
    ({65: 3}, '00', 3),              # 单字符位数不足
    ({65: 3}, '0000', 3),            # 单字符位数过多
    ({65: 3}, '010', 3),             # 单字符非法位
    ({65: 1, 66: 1}, '0', 2),        # 译码数量不足
    ({65: 1, 66: 1}, '010', 2),      # 译码数量过多
    ({65: 5, 66: 2, 67: 1, 68: 1}, '11111000001001', 9),  # 末尾不完整
])
def test_invalid_stream(freqs, bits, length):
    stream, padding = pack(bits)
    with pytest.raises(ValueError):
        decode_array(stream, build_array_tree(freqs), length, padding)


@pytest.mark.parametrize('stream,padding', [(b'\x00', -1), (b'\x00', 8), (b'', 1)])
def test_invalid_padding(stream, padding):
    with pytest.raises(ValueError):
        decode_array(stream, build_array_tree({65: 1}), 1, padding)


@pytest.mark.parametrize('kind', [
    'root', 'empty_root', 'root_parent', 'negative_child', 'large_child',
    'self_child', 'same_children', 'wrong_parent', 'orphan', 'leaf_child',
    'duplicate_symbol', 'invalid_symbol', 'invalid_weight', 'weight_sum',
])
def test_invalid_tree(kind):
    tree = build_array_tree({65: 1, 66: 2})
    nodes = list(tree.nodes)
    root = tree.root
    if kind == 'root':
        root = len(nodes)
    elif kind == 'empty_root':
        root = -1
    elif kind == 'root_parent':
        nodes[root] = replace(nodes[root], parent=0)
    elif kind == 'negative_child':
        nodes[root] = replace(nodes[root], left=-1)
    elif kind == 'large_child':
        nodes[root] = replace(nodes[root], right=len(nodes))
    elif kind == 'self_child':
        nodes[root] = replace(nodes[root], left=root)
    elif kind == 'same_children':
        nodes[root] = replace(nodes[root], right=nodes[root].left)
    elif kind == 'wrong_parent':
        nodes[0] = replace(nodes[0], parent=0)
    elif kind == 'orphan':
        nodes[0] = replace(nodes[0], parent=-1)
    elif kind == 'leaf_child':
        nodes[0] = replace(nodes[0], left=1)
    elif kind == 'duplicate_symbol':
        nodes[1] = replace(nodes[1], symbol=nodes[0].symbol)
    elif kind == 'invalid_symbol':
        nodes[0] = replace(nodes[0], symbol=256)
    elif kind == 'invalid_weight':
        nodes[0] = replace(nodes[0], freq=0)
    else:
        nodes[root] = replace(nodes[root], freq=4)
    with pytest.raises(ValueError):
        decode_array(b'\x60', ArrayTree(tuple(nodes), root), 3, 5)
