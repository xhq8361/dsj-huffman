"""静态数组哈夫曼树建树测试（不依赖位流模块）。"""

import random

import pytest

from array_tree import ArrayTree, build_array_tree

QUEUE_TYPES = ('heap', 'list', 'linked', 'circular', 'doubly',
               'circular_doubly', 'static')


def _signature(tree: ArrayTree, index: int):
    if index == -1:
        return None
    node = tree.nodes[index]
    return (node.freq, node.symbol, node.order,
            _signature(tree, node.left), _signature(tree, node.right))


def _reference(freqs):
    """独立的排序合并参考算法，不调用项目优先队列。"""
    items = [((f, 0, s), (f, s, 0, None, None))
             for s, f in freqs.items()]
    order = 0
    while len(items) > 1:
        items.sort(key=lambda item: item[0])
        _, left = items.pop(0)
        _, right = items.pop(0)
        freq = left[0] + right[0]
        items.append(((freq, 1, order), (freq, None, order, left, right)))
        order += 1
    return items[0][1] if items else None


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
@pytest.mark.parametrize('freqs', [
    {}, {65: 37}, {65: 5, 66: 2, 67: 1, 68: 1},
    dict.fromkeys(range(32), 3), dict.fromkeys(range(256), 1),
    {i: 1 + (i * 73) % 97 for i in range(256)},
    {i: 1 << i for i in range(32)},
])
def test_array_tree_structure(queue_type, freqs):
    tree = build_array_tree(freqs, queue_type)
    n = len(freqs)
    assert len(tree.nodes) == max(0, 2 * n - 1)
    assert isinstance(tree.nodes, tuple)
    assert _signature(tree, tree.root) == _reference(freqs)
    if not n:
        assert tree.root == -1
        return
    assert tree.root == len(tree.nodes) - 1
    assert tree.nodes[tree.root].parent == -1
    assert tree.nodes[tree.root].freq == sum(freqs.values())
    visited = set()
    leaves = {}
    stack = [tree.root]
    while stack:
        i = stack.pop()
        assert 0 <= i < len(tree.nodes) and i not in visited
        visited.add(i)
        node = tree.nodes[i]
        if node.is_leaf:
            assert node.left == node.right == -1
            assert node.symbol not in leaves
            leaves[node.symbol] = node.freq
        else:
            assert 0 <= node.left < i and 0 <= node.right < i
            assert node.left != node.right
            left, right = tree.nodes[node.left], tree.nodes[node.right]
            assert left.parent == right.parent == i
            assert node.freq == left.freq + right.freq
            stack.extend((node.left, node.right))
    assert visited == set(range(len(tree.nodes)))
    assert leaves == freqs


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
def test_demo_indices(queue_type):
    tree = build_array_tree({65: 5, 66: 2, 67: 1, 68: 1}, queue_type)
    assert tree.root == 6
    assert [(n.freq, n.parent, n.left, n.right) for n in tree.nodes] == [
        (5, 6, -1, -1), (2, 5, -1, -1), (1, 4, -1, -1),
        (1, 4, -1, -1), (2, 5, 2, 3), (4, 6, 1, 4), (9, -1, 5, 0),
    ]


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
def test_array_frequency_order(queue_type):
    items = [(i, 1 + i % 7) for i in range(256)]
    expected = build_array_tree(dict(items))
    random.Random(42).shuffle(items)
    assert build_array_tree(dict(items), queue_type) == expected


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
@pytest.mark.parametrize('freqs', [{-1: 1}, {256: 1}, {0: 0}, {0: -1}])
def test_array_invalid_frequency(queue_type, freqs):
    with pytest.raises(ValueError):
        build_array_tree(freqs, queue_type)


def test_unknown_queue():
    with pytest.raises(ValueError):
        build_array_tree({}, 'unknown')
