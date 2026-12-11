"""静态数组树编码表测试；不依赖位流模块。"""
from dataclasses import replace

import pytest

from array_tree import ArrayTree, build_array_tree, build_array_codes

QUEUE_TYPES = ('heap', 'list', 'linked', 'circular', 'doubly',
               'circular_doubly', 'static')


def reference_codes(tree):
    """独立使用左右孩子游标从根向下遍历。"""
    result = {}
    def visit(index, prefix):
        node = tree.nodes[index]
        if node.is_leaf:
            result[node.symbol] = prefix or '0'
        else:
            visit(node.left, prefix + '0')
            visit(node.right, prefix + '1')
    if tree.root != -1:
        visit(tree.root, '')
    return result


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
@pytest.mark.parametrize('freqs', [
    {}, {65: 37}, {65: 5, 66: 2, 67: 1, 68: 1},
    {0: 1, 255: 1}, dict.fromkeys(range(32), 3),
    dict.fromkeys(range(256), 1),
    {i: 1 + (i * 73) % 97 for i in range(256)},
    {i: 1 << i for i in range(32)},
])
def test_array_codes(queue_type, freqs):
    tree = build_array_tree(freqs, queue_type)
    codes = build_array_codes(tree)
    assert codes == reference_codes(tree)
    assert codes == build_array_codes(build_array_tree(freqs, 'heap'))
    assert set(codes) == set(freqs)
    assert all(code and set(code) <= {'0', '1'} for code in codes.values())
    ordered = sorted(codes.values())
    assert all(not b.startswith(a) for a, b in zip(ordered, ordered[1:]))
    assert tree == build_array_tree(freqs, queue_type)
    if len(freqs) > 1:
        assert sum(freqs[s] * len(c) for s, c in codes.items()) == sum(
            node.freq for node in tree.nodes if not node.is_leaf)


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
def test_demo_codes(queue_type):
    codes = build_array_codes(build_array_tree({65:5, 66:2, 67:1, 68:1}, queue_type))
    assert codes == {65:'1', 66:'00', 67:'010', 68:'011'}
    assert ''.join(codes[s] for s in b'AAAAABBCD') == '111110000010011'


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
def test_single_code(queue_type):
    assert build_array_codes(build_array_tree({255: 37}, queue_type)) == {255:'0'}


@pytest.mark.parametrize('kind', ['root', 'empty_root', 'root_parent', 'parent', 'child', 'duplicate'])
def test_invalid_cursor(kind):
    tree = build_array_tree({65: 1, 66: 2})
    nodes = list(tree.nodes)
    root = tree.root
    if kind == 'root':
        root = len(nodes)
    elif kind == 'empty_root':
        root = -1
    elif kind == 'root_parent':
        nodes[root] = replace(nodes[root], parent=0)
    elif kind == 'parent':
        nodes[0] = replace(nodes[0], parent=0)
    elif kind == 'child':
        nodes[root] = replace(nodes[root], left=1)
    else:
        nodes[1] = replace(nodes[1], symbol=65)
    with pytest.raises(ValueError):
        build_array_codes(ArrayTree(tuple(nodes), root))
