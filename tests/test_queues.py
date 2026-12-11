
"""优先队列的统一功能测试。"""

import random

import pytest

from queues import (
    UnsortedListQueue,
    SortedLinkedQueue,
    MinHeapQueue,
    CircularSinglyLinkedQueue,
    DoublyLinkedQueue,
    CircularDoublyLinkedQueue,
    StaticLinkedQueue,
)


QueueType = (
    type[UnsortedListQueue[int]]
    | type[SortedLinkedQueue[int]]
    | type[MinHeapQueue[int]]
    | type[CircularSinglyLinkedQueue[int]]
    | type[DoublyLinkedQueue[int]]
    | type[CircularDoublyLinkedQueue[int]]
    | type[StaticLinkedQueue[int]]
)


@pytest.fixture(
    params=[
        UnsortedListQueue,
        SortedLinkedQueue,
        MinHeapQueue,
        CircularSinglyLinkedQueue,
        DoublyLinkedQueue,
        CircularDoublyLinkedQueue,
        StaticLinkedQueue,
    ]
)
def queue_type(request: pytest.FixtureRequest) -> QueueType:
    """为每种优先队列提供相同的测试条件。"""
    return request.param


def test_empty(queue_type: QueueType) -> None:
    """验证空队列长度和异常处理。"""
    queue = queue_type()

    assert len(queue) == 0

    with pytest.raises(IndexError):
        queue.pop()

    with pytest.raises(IndexError):
        queue.peek()


def test_single_item(queue_type: QueueType) -> None:
    """验证单元素的入队和出队。"""
    queue = queue_type()
    queue.push(10)

    assert len(queue) == 1
    assert queue.peek() == 10
    assert queue.pop() == 10
    assert len(queue) == 0


def test_order(queue_type: QueueType) -> None:
    """验证元素按照优先级从小到大出队。"""
    queue = queue_type()
    values = [7, 3, 8, 1, 6, 4]

    for value in values:
        queue.push(value)

    result = [
        queue.pop()
        for _ in range(len(values))
    ]

    assert result == sorted(values)


def test_duplicate_items(queue_type: QueueType) -> None:
    """验证重复优先级的元素不会丢失。"""
    queue = queue_type()
    values = [3, 1, 3, 2, 1, 2]

    for value in values:
        queue.push(value)

    result = [
        queue.pop()
        for _ in range(len(values))
    ]

    assert result == sorted(values)


def test_negative_items(queue_type: QueueType) -> None:
    """验证负数、零和正数的混合排序。"""
    queue = queue_type()
    values = [-5, 0, 3, -1, 8, -9]

    for value in values:
        queue.push(value)

    result = [
        queue.pop()
        for _ in range(len(values))
    ]

    assert result == sorted(values)


def test_peek(queue_type: QueueType) -> None:
    """验证查看最小值不会删除元素。"""
    queue = queue_type()

    queue.push(5)
    queue.push(2)
    queue.push(8)

    assert queue.peek() == 2
    assert queue.peek() == 2
    assert len(queue) == 3


def test_mixed_operations(queue_type: QueueType) -> None:
    """验证入队和出队交替执行的正确性。"""
    queue = queue_type()

    queue.push(8)
    queue.push(4)

    assert queue.pop() == 4

    queue.push(2)
    queue.push(6)

    assert queue.pop() == 2

    queue.push(1)

    assert queue.pop() == 1
    assert queue.pop() == 6
    assert queue.pop() == 8
    assert len(queue) == 0


def test_random_items(queue_type: QueueType) -> None:
    """验证大量随机元素的优先级顺序。"""
    rng = random.Random(42)

    values = [
        rng.randint(-1000, 1000)
        for _ in range(1000)
    ]

    queue = queue_type()

    for value in values:
        queue.push(value)

    result = [
        queue.pop()
        for _ in range(len(values))
    ]

    assert result == sorted(values)


def test_random_operations(queue_type: QueueType) -> None:
    """通过随机交替操作验证队列的正确性。"""
    rng = random.Random(42)
    queue = queue_type()
    reference: list[int] = []

    for _ in range(1000):
        if not reference or rng.random() < 0.6:
            value = rng.randint(-100, 100)

            queue.push(value)
            reference.append(value)
        else:
            expected = min(reference)
            reference.remove(expected)

            assert queue.pop() == expected

        assert len(queue) == len(reference)

        if reference:
            assert queue.peek() == min(reference)

    while reference:
        expected = min(reference)
        reference.remove(expected)

        assert queue.pop() == expected

    assert len(queue) == 0


def _assert_circular(queue: CircularSinglyLinkedQueue[int], expected: list[int]) -> None:
    """检查节点数量、升序、头尾及真实的循环链接。"""
    assert len(queue) == len(expected)
    if not expected:
        assert queue._head is None and queue._tail is None
        return

    head, tail = queue._head, queue._tail
    assert head is not None and tail is not None
    assert tail.next is head
    current = head
    seen = set()
    for i, value in enumerate(expected):
        assert current is not None
        assert id(current) not in seen
        seen.add(id(current))
        assert current.value == value
        if i == len(expected) - 1:
            assert current is tail
        current = current.next
    assert current is head


def test_circular_single_and_reuse() -> None:
    queue = CircularSinglyLinkedQueue[int]()
    _assert_circular(queue, [])
    for value in (10, -1, 0):
        queue.push(value)
        _assert_circular(queue, [value])
        assert queue.pop() == value
        _assert_circular(queue, [])


def test_circular_insert_positions() -> None:
    queue = CircularSinglyLinkedQueue[int]()
    expected = []
    for value in (5, 2, 8, 4, 8, 2, 0, 9):
        queue.push(value)
        expected.append(value)
        expected.sort()
        _assert_circular(queue, expected)


def test_circular_pop_links() -> None:
    queue = CircularSinglyLinkedQueue[int]()
    expected = [1, 2, 3, 4]
    for value in expected:
        queue.push(value)
    while expected:
        assert queue.pop() == expected.pop(0)
        _assert_circular(queue, expected)


def test_circular_equal_priority_stability() -> None:
    class Item:
        def __init__(self, priority: int, label: str) -> None:
            self.priority = priority
            self.label = label

        def __lt__(self, other: "Item") -> bool:
            return self.priority < other.priority

    queue = CircularSinglyLinkedQueue[Item]()
    for priority, label in ((2, "a"), (1, "b"), (2, "c"), (1, "d")):
        queue.push(Item(priority, label))
    assert [queue.pop().label for _ in range(4)] == ["b", "d", "a", "c"]


def test_circular_random_links() -> None:
    rng = random.Random(42)
    queue = CircularSinglyLinkedQueue[int]()
    expected = []
    for _ in range(500):
        if not expected or rng.random() < 0.6:
            value = rng.randint(-20, 20)
            queue.push(value)
            expected.append(value)
            expected.sort()
        else:
            assert queue.pop() == expected.pop(0)
        _assert_circular(queue, expected)


def _assert_doubly(queue: DoublyLinkedQueue[int], expected: list[int]) -> None:
    """检查双向链接、头尾边界、节点身份及升序。"""
    assert len(queue) == len(expected)
    if not expected:
        assert queue._head is None and queue._tail is None
        return

    head, tail = queue._head, queue._tail
    assert head is not None and tail is not None
    assert head.prev is None and tail.next is None

    current = head
    previous = None
    nodes = []
    seen = set()
    for value in expected:
        assert current is not None
        assert id(current) not in seen
        seen.add(id(current))
        assert current.value == value
        assert current.prev is previous
        nodes.append(current)
        previous, current = current, current.next
    assert current is None and previous is tail

    current = tail
    following = None
    for node in reversed(nodes):
        assert current is node
        assert current.next is following
        following, current = current, current.prev
    assert current is None and following is head


def test_doubly_single_and_reuse() -> None:
    queue = DoublyLinkedQueue[int]()
    _assert_doubly(queue, [])
    for value in (10, -1, 0):
        queue.push(value)
        _assert_doubly(queue, [value])
        assert queue._head is queue._tail
        assert queue.pop() == value
        _assert_doubly(queue, [])


def test_doubly_insert_positions() -> None:
    queue = DoublyLinkedQueue[int]()
    expected = []
    for value in (5, 2, 8, 4, 8, 2, 0, 9):
        queue.push(value)
        expected.append(value)
        expected.sort()
        _assert_doubly(queue, expected)


def test_doubly_pop_links() -> None:
    queue = DoublyLinkedQueue[int]()
    expected = [1, 2, 3, 4]
    for value in expected:
        queue.push(value)
    while expected:
        removed = queue._head
        assert removed is not None
        assert queue.pop() == expected.pop(0)
        assert removed.prev is None and removed.next is None
        _assert_doubly(queue, expected)


def test_doubly_equal_priority_stability() -> None:
    class Item:
        def __init__(self, priority: int, label: str) -> None:
            self.priority = priority
            self.label = label

        def __lt__(self, other: "Item") -> bool:
            return self.priority < other.priority

    queue = DoublyLinkedQueue[Item]()
    for priority, label in ((2, "a"), (1, "b"), (2, "c"), (1, "d")):
        queue.push(Item(priority, label))
    assert [queue.pop().label for _ in range(4)] == ["b", "d", "a", "c"]


def test_doubly_random_links() -> None:
    rng = random.Random(42)
    queue = DoublyLinkedQueue[int]()
    expected = []
    for _ in range(500):
        if not expected or rng.random() < 0.6:
            value = rng.randint(-20, 20)
            queue.push(value)
            expected.append(value)
            expected.sort()
        else:
            assert queue.pop() == expected.pop(0)
        _assert_doubly(queue, expected)


def _assert_circular_doubly(queue: CircularDoublyLinkedQueue[int], expected: list[int]) -> None:
    """检查正反向闭环、节点身份、长度及排序。"""
    assert len(queue) == len(expected)
    head, tail = queue._head, queue._tail
    if not expected:
        assert head is None and tail is None
        return
    assert head is not None and tail is not None
    assert head.prev is tail and tail.next is head
    nodes = []
    seen = set()
    current, previous = head, tail
    for value in expected:
        assert current is not None and id(current) not in seen
        seen.add(id(current))
        assert current.value == value and current.prev is previous
        nodes.append(current)
        previous, current = current, current.next
    assert current is head and previous is tail
    current, following = tail, head
    for node in reversed(nodes):
        assert current is node and current.next is following
        following, current = current, current.prev
    assert current is tail and following is head


def test_circular_doubly_single_and_reuse() -> None:
    queue = CircularDoublyLinkedQueue[int]()
    _assert_circular_doubly(queue, [])
    for value in (10, -1, 0):
        queue.push(value)
        _assert_circular_doubly(queue, [value])
        assert queue._head is queue._tail
        assert queue.pop() == value
        _assert_circular_doubly(queue, [])


def test_circular_doubly_insert_positions() -> None:
    queue = CircularDoublyLinkedQueue[int]()
    expected = []
    for value in (5, 2, 8, 4, 8, 2, 0, 9):
        queue.push(value)
        expected.append(value)
        expected.sort()
        _assert_circular_doubly(queue, expected)


def test_circular_doubly_pop_links() -> None:
    queue = CircularDoublyLinkedQueue[int]()
    expected = [1, 2, 3, 4]
    for value in expected:
        queue.push(value)
    while expected:
        removed = queue._head
        assert removed is not None
        assert queue.pop() == expected.pop(0)
        assert removed.prev is None and removed.next is None
        _assert_circular_doubly(queue, expected)


def test_circular_doubly_equal_priority_stability() -> None:
    class Item:
        def __init__(self, priority: int, label: str) -> None:
            self.priority = priority
            self.label = label

        def __lt__(self, other: "Item") -> bool:
            return self.priority < other.priority

    queue = CircularDoublyLinkedQueue[Item]()
    for priority, label in ((2, "a"), (1, "b"), (2, "c"), (1, "d")):
        queue.push(Item(priority, label))
    assert [queue.pop().label for _ in range(4)] == ["b", "d", "a", "c"]


def test_circular_doubly_random_links() -> None:
    rng = random.Random(42)
    queue = CircularDoublyLinkedQueue[int]()
    expected = []
    for _ in range(500):
        if not expected or rng.random() < 0.6:
            value = rng.randint(-20, 20)
            queue.push(value)
            expected.append(value)
            expected.sort()
        else:
            assert queue.pop() == expected.pop(0)
        _assert_circular_doubly(queue, expected)
    while expected:
        assert queue.pop() == expected.pop(0)
        _assert_circular_doubly(queue, expected)


def _assert_static_links(queue: StaticLinkedQueue[int]) -> None:
    """验证活动链与空闲链无环、互斥且覆盖全部槽位。"""
    seen: set[int] = set()
    values: list[int] = []
    index = queue._head
    while index != -1:
        assert 0 <= index < queue._capacity and index not in seen
        seen.add(index)
        value = queue._values[index]
        assert value is not None
        values.append(value)
        index = queue._next[index]
    assert values == sorted(values)
    assert len(values) == len(queue)
    index = queue._free
    while index != -1:
        assert 0 <= index < queue._capacity and index not in seen
        seen.add(index)
        assert queue._values[index] is None
        index = queue._next[index]
    assert seen == set(range(queue._capacity))
    assert len(queue._values) == len(queue._next) == queue._capacity


def test_static_capacity_boundaries() -> None:
    with pytest.raises(ValueError):
        StaticLinkedQueue(-1)
    queue = StaticLinkedQueue[int](0)
    with pytest.raises(OverflowError):
        queue.push(1)
    _assert_static_links(queue)
    queue = StaticLinkedQueue[int](1)
    queue.push(3)
    with pytest.raises(OverflowError):
        queue.push(2)
    assert queue.pop() == 3
    _assert_static_links(queue)


def test_static_slot_reuse() -> None:
    queue = StaticLinkedQueue[int](2)
    queue.push(3)
    queue.push(5)
    index = queue._head
    assert queue.pop() == 3
    assert queue._free == index
    queue.push(1)
    assert queue._head == index
    assert queue.pop() == 1
    assert queue.pop() == 5
    _assert_static_links(queue)


def test_static_insert_positions() -> None:
    queue = StaticLinkedQueue[int](5)
    for value in [4, 2, 8, 6, 4]:
        queue.push(value)
        _assert_static_links(queue)
    assert [queue.pop() for _ in range(5)] == [2, 4, 4, 6, 8]
    _assert_static_links(queue)


def test_static_equal_priority_stability() -> None:
    class Item:
        def __init__(self, priority: int) -> None:
            self.priority = priority

        def __lt__(self, other: 'Item') -> bool:
            return self.priority < other.priority

    queue = StaticLinkedQueue[Item](3)
    first, second, third = Item(2), Item(2), Item(1)
    for item in (first, second, third):
        queue.push(item)
    assert queue.pop() is third
    assert queue.pop() is first
    assert queue.pop() is second


def test_static_random_links() -> None:
    rng = random.Random(42)
    queue = StaticLinkedQueue[int](32)
    reference: list[int] = []
    for _ in range(1000):
        if not reference or (len(reference) < 32 and rng.random() < 0.6):
            value = rng.randint(-20, 20)
            queue.push(value)
            reference.append(value)
        else:
            value = min(reference)
            reference.remove(value)
            assert queue.pop() == value
        _assert_static_links(queue)
    while reference:
        value = min(reference)
        reference.remove(value)
        assert queue.pop() == value
        _assert_static_links(queue)
