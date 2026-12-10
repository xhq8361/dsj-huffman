
"""三种优先队列的统一功能测试。"""

import random

import pytest

from queues import (
    UnsortedListQueue,
    SortedLinkedQueue,
    MinHeapQueue,
)


QueueType = (
    type[UnsortedListQueue[int]]
    | type[SortedLinkedQueue[int]]
    | type[MinHeapQueue[int]]
)


@pytest.fixture(
    params=[
        UnsortedListQueue,
        SortedLinkedQueue,
        MinHeapQueue,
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
