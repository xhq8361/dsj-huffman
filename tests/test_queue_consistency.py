"""七种优先队列的哈夫曼建树、编码与译码一致性测试。"""

from collections import Counter
import random

import pytest

from huffman import build_tree, build_codes, encode, decode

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


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
@pytest.mark.parametrize('data', CASES)
def test_queue_codec_consistency(queue_type: str, data: bytes) -> None:
    freqs = Counter(data)
    reference = build_tree(freqs, 'heap')
    root = build_tree(freqs, queue_type)
    assert root == reference
    codes = build_codes(root)
    reference_codes = build_codes(reference)
    assert codes == reference_codes
    assert set(codes) == set(freqs)
    stream, padding = encode(data, codes)
    reference_stream, reference_padding = encode(data, reference_codes)
    assert (stream, padding) == (reference_stream, reference_padding)
    assert decode(stream, root, len(data), padding) == data
    assert decode(stream, reference, len(data), padding) == data
    assert decode(reference_stream, root, len(data), reference_padding) == data
    assert len(stream) * 8 - padding == sum(freqs[s] * len(c) for s, c in codes.items())


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
def test_frequency_order_independence(queue_type: str) -> None:
    freqs = {i: 1 + i % 7 for i in range(256)}
    items = list(freqs.items())
    random.Random(73).shuffle(items)
    assert build_tree(dict(items), queue_type) == build_tree(freqs, 'heap')


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
@pytest.mark.parametrize('freqs', [{-1: 1}, {256: 1}, {0: 0}, {0: -1}])
def test_queue_rejects_invalid_frequencies(queue_type: str, freqs: dict[int, int]) -> None:
    with pytest.raises(ValueError):
        build_tree(freqs, queue_type)


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
def test_known_demo_codes(queue_type: str) -> None:
    root = build_tree({65: 5, 66: 2, 67: 1, 68: 1}, queue_type)
    assert root is not None and root.freq == 9
    assert build_codes(root) == {65: '1', 66: '00', 67: '010', 68: '011'}
