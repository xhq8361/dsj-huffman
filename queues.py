
"""优先队列的数据结构实现。"""

from dataclasses import dataclass
from typing import Generic, TypeVar, Protocol, Self


class Comparable(Protocol):
    """定义队列元素需要支持的比较操作。"""

    def __lt__(self, other: Self, /) -> bool:
        """判断当前元素是否小于另一个元素。"""
        ...


T = TypeVar("T", bound=Comparable)


class UnsortedListQueue(Generic[T]):
    """基于无序顺序表的优先队列。"""

    def __init__(self) -> None:
        """初始化空顺序表。"""
        self._items: list[T] = []

    def __len__(self) -> int:
        """返回队列中的元素数量。"""
        return len(self._items)

    def push(self, item: T) -> None:
        """将元素插入队列末尾。"""
        self._items.append(item)

    def _min_index(self) -> int:
        """返回最小元素下标，空队列引发 IndexError。"""
        if not self._items:
            raise IndexError("优先队列为空")

        min_index = 0

        for i in range(1, len(self._items)):
            if self._items[i] < self._items[min_index]:
                min_index = i

        return min_index

    def peek(self) -> T:
        """返回最小元素但不删除，空队列引发 IndexError。"""
        return self._items[self._min_index()]

    def pop(self) -> T:
        """删除并返回最小元素，空队列引发 IndexError。"""
        index = self._min_index()
        result = self._items[index]

        # 顺序无需保持，因此用末尾元素填补空位，
        # 避免删除中间元素时产生大量移动操作。
        self._items[index] = self._items[-1]
        self._items.pop()

        return result


@dataclass
class _LinkNode(Generic[T]):
    """单链表内部节点。"""

    value: T
    next: "_LinkNode[T] | None" = None


class SortedLinkedQueue(Generic[T]):
    """基于有序单链表的优先队列。"""

    def __init__(self) -> None:
        """初始化空链表和长度计数器。"""
        self._head: _LinkNode[T] | None = None
        self._size: int = 0

    def __len__(self) -> int:
        """返回队列中的元素数量。"""
        return self._size

    def push(self, item: T) -> None:
        """按照优先级插入元素，保持链表升序。"""
        node = _LinkNode(item)

        if self._head is None or item < self._head.value:
            node.next = self._head
            self._head = node
        else:
            current = self._head

            # 相等元素插入已有相等元素之后，
            # 避免改变链表中同优先级元素的先后关系。
            while (
                current.next is not None
                and not item < current.next.value
            ):
                current = current.next

            node.next = current.next
            current.next = node

        self._size += 1

    def peek(self) -> T:
        """返回头节点的值，空队列引发 IndexError。"""
        if self._head is None:
            raise IndexError("优先队列为空")

        return self._head.value

    def pop(self) -> T:
        """删除并返回头节点的值，空队列引发 IndexError。"""
        if self._head is None:
            raise IndexError("优先队列为空")

        result = self._head.value
        self._head = self._head.next
        self._size -= 1

        return result


class MinHeapQueue(Generic[T]):
    """基于完全二叉树的手写最小堆优先队列。"""

    def __init__(self) -> None:
        """初始化空堆。"""
        self._items: list[T] = []

    def __len__(self) -> int:
        """返回堆中的元素数量。"""
        return len(self._items)

    def push(self, item: T) -> None:
        """插入元素并通过上浮恢复堆性质。"""
        self._items.append(item)
        self._sift_up(len(self._items) - 1)

    def peek(self) -> T:
        """返回堆顶元素，空堆引发 IndexError。"""
        if not self._items:
            raise IndexError("优先队列为空")

        return self._items[0]

    def pop(self) -> T:
        """删除堆顶并通过下沉恢复堆性质。"""
        if not self._items:
            raise IndexError("优先队列为空")

        result = self._items[0]
        last = self._items.pop()

        # 使用最后一个元素替换堆顶，
        # 保证删除后依然满足完全二叉树结构。
        if self._items:
            self._items[0] = last
            self._sift_down(0)

        return result

    def _sift_up(self, index: int) -> None:
        """将指定节点上浮至满足最小堆性质的位置。"""
        while index > 0:
            parent = (index - 1) // 2

            if not self._items[index] < self._items[parent]:
                break

            self._items[index], self._items[parent] = (
                self._items[parent],
                self._items[index],
            )

            index = parent

    def _sift_down(self, index: int) -> None:
        """将指定节点下沉至满足最小堆性质的位置。"""
        size = len(self._items)

        while True:
            left = 2 * index + 1
            right = 2 * index + 2
            smallest = index

            if (
                left < size
                and self._items[left] < self._items[smallest]
            ):
                smallest = left

            if (
                right < size
                and self._items[right] < self._items[smallest]
            ):
                smallest = right

            if smallest == index:
                break

            self._items[index], self._items[smallest] = (
                self._items[smallest],
                self._items[index],
            )

            index = smallest


class CircularSinglyLinkedQueue(Generic[T]):
    """基于有序循环单链表的优先队列。"""

    def __init__(self) -> None:
        """空队列的头、尾均为空；非空时尾节点指向头节点。"""
        self._head: _LinkNode[T] | None = None
        self._tail: _LinkNode[T] | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def push(self, item: T) -> None:
        """按升序插入，相等元素放在已有相等元素之后。"""
        node = _LinkNode(item)
        head = self._head
        tail = self._tail

        if head is None:
            node.next = node
            self._head = self._tail = node
        else:
            assert tail is not None

            if item < head.value:
                node.next = head
                self._head = node
                tail.next = node
            else:
                current = head
                # 到达尾节点时停止，避免循环链表无限遍历。
                while current is not tail:
                    following = current.next
                    assert following is not None
                    if item < following.value:
                        break
                    current = following

                node.next = current.next
                current.next = node
                if current is tail:
                    self._tail = node

        self._size += 1

    def peek(self) -> T:
        """返回最小元素但不删除。"""
        if self._head is None:
            raise IndexError("优先队列为空")
        return self._head.value

    def pop(self) -> T:
        """删除最小元素，并维护循环关系。"""
        head = self._head
        if head is None:
            raise IndexError("优先队列为空")

        if self._size == 1:
            self._head = self._tail = None
        else:
            tail = self._tail
            assert tail is not None and head.next is not None
            self._head = head.next
            tail.next = self._head

        self._size -= 1
        head.next = None
        return head.value

@dataclass(eq=False)
class _DoublyLinkNode(Generic[T]):
    """双向链表内部节点。"""

    value: T
    prev: "_DoublyLinkNode[T] | None" = None
    next: "_DoublyLinkNode[T] | None" = None


class DoublyLinkedQueue(Generic[T]):
    """基于有序非循环双向链表的优先队列。"""

    def __init__(self) -> None:
        self._head: _DoublyLinkNode[T] | None = None
        self._tail: _DoublyLinkNode[T] | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def push(self, item: T) -> None:
        """按升序插入，相等元素插入已有相等元素之后。"""
        node = _DoublyLinkNode(item)
        # 从尾部反向寻找最后一个不大于新元素的节点。
        # 仅依赖 __lt__，与其他优先队列的比较接口一致。
        current = self._tail
        while current is not None and item < current.value:
            current = current.prev

        if current is None:
            node.next = self._head
            if self._head is None:
                self._tail = node
            else:
                self._head.prev = node
            self._head = node
        else:
            following = current.next
            node.prev = current
            node.next = following
            current.next = node
            if following is None:
                self._tail = node
            else:
                following.prev = node

        self._size += 1

    def peek(self) -> T:
        """返回头节点的值，不删除元素。"""
        if self._head is None:
            raise IndexError("优先队列为空")
        return self._head.value

    def pop(self) -> T:
        """删除头节点，并维护正向与反向链接。"""
        head = self._head
        if head is None:
            raise IndexError("优先队列为空")

        self._head = head.next
        if self._head is None:
            self._tail = None
        else:
            self._head.prev = None

        head.next = None
        head.prev = None
        self._size -= 1
        return head.value


class CircularDoublyLinkedQueue(Generic[T]):
    """基于有序循环双链表的优先队列。"""

    def __init__(self) -> None:
        self._head: _DoublyLinkNode[T] | None = None
        self._tail: _DoublyLinkNode[T] | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def push(self, item: T) -> None:
        """升序插入，同优先级元素保持插入顺序。"""
        node = _DoublyLinkNode(item)
        head, tail = self._head, self._tail
        if head is None:
            node.prev = node.next = node
            self._head = self._tail = node
        else:
            assert tail is not None
            if item < head.value:
                # 在首尾之间插入，并更新头节点。
                previous, following = tail, head
                self._head = node
            else:
                # 反向查找；到达头节点即停止，避免循环遍历。
                previous = tail
                while previous is not head and item < previous.value:
                    assert previous.prev is not None
                    previous = previous.prev
                following = previous.next
                assert following is not None
                if previous is tail:
                    self._tail = node
            node.prev, node.next = previous, following
            previous.next = node
            following.prev = node
        self._size += 1

    def peek(self) -> T:
        """返回最小元素但不删除。"""
        if self._head is None:
            raise IndexError("优先队列为空")
        return self._head.value

    def pop(self) -> T:
        """删除头节点，维护双向循环关系并断开旧节点。"""
        head = self._head
        if head is None:
            raise IndexError("优先队列为空")
        if self._size == 1:
            self._head = self._tail = None
        else:
            tail, following = self._tail, head.next
            assert tail is not None and following is not None
            tail.next = following
            following.prev = tail
            self._head = following
        head.prev = head.next = None
        self._size -= 1
        return head.value


class StaticLinkedQueue(Generic[T]):
    """固定容量的有序静态链表：使用数组下标及空闲游标链。"""

    def __init__(self, capacity: int = 1024) -> None:
        if not isinstance(capacity, int) or capacity < 0:
            raise ValueError("容量必须为非负整数")
        self._capacity = capacity
        self._values: list[T | None] = [None] * capacity
        self._next = [i + 1 for i in range(capacity)]
        if capacity:
            self._next[-1] = -1
        self._free = 0 if capacity else -1
        self._head = -1
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def push(self, item: T) -> None:
        """先查找有序插入位置，再从空闲链分配一个槽位。"""
        if self._free == -1:
            raise OverflowError("静态优先队列已满")
        previous, current = -1, self._head
        while current != -1:
            value = self._values[current]
            assert value is not None
            if item < value:
                break
            previous, current = current, self._next[current]

        index = self._free
        self._free = self._next[index]
        self._values[index] = item
        self._next[index] = current
        if previous == -1:
            self._head = index
        else:
            self._next[previous] = index
        self._size += 1

    def peek(self) -> T:
        if self._head == -1:
            raise IndexError("优先队列为空")
        value = self._values[self._head]
        assert value is not None
        return value

    def pop(self) -> T:
        """删除头结点，将槽位归还空闲链供后续复用。"""
        value = self.peek()
        index = self._head
        self._head = self._next[index]
        self._values[index] = None
        self._next[index] = self._free
        self._free = index
        self._size -= 1
        return value
