
"""二进制位流读写模块。"""


class BitWriter:
    """将连续的二进制位打包为字节序列。"""

    def __init__(self) -> None:
        """初始化空缓冲区和位计数器。"""
        self._buffer: bytearray = bytearray()
        self._current: int = 0
        self._count: int = 0

    @property
    def padding(self) -> int:
        """返回末尾需要补齐的零位数量，范围为 0～7。"""
        return (8 - self._count) % 8

    def write_bit(self, b: int) -> None:
        """写入一个二进制位，非法位值引发 ValueError。"""
        if b not in (0, 1):
            raise ValueError("二进制位必须为 0 或 1")

        # 左移为新写入的二进制位腾出位置，保证高位在前。
        self._current = (self._current << 1) | b
        self._count += 1

        if self._count == 8:
            self._buffer.append(self._current)
            self._current = 0
            self._count = 0

    def write_bits(self, value: int, n: int) -> None:
        """从高位到低位写入 n 位，非法参数引发 ValueError。"""
        if n < 0:
            raise ValueError("位数不能为负数")

        if value < 0 or value.bit_length() > n:
            raise ValueError("数值超出指定位数的表示范围")

        for i in range(n - 1, -1, -1):
            self.write_bit((value >> i) & 1)

    def finish(self) -> bytes:
        """返回补零后的完整字节序列，不改变内部状态。"""
        if self._count == 0:
            return bytes(self._buffer)

        # 未满一个字节时，在低位补零，避免改变已有位的顺序。
        last_byte = self._current << self.padding

        return bytes(self._buffer) + bytes([last_byte])


class BitReader:
    """按照高位在前的顺序读取字节序列中的有效位。"""

    def __init__(self, data: bytes, padding: int = 0) -> None:
        """初始化位流，非法补位参数引发 ValueError。"""
        if not 0 <= padding <= 7:
            raise ValueError("padding 必须在 0～7 之间")

        if not data and padding != 0:
            raise ValueError("空位流不能包含补齐位")

        # 合法的补齐位必须全部为零，防止接受不规范的数据。
        if padding and data[-1] & ((1 << padding) - 1):
            raise ValueError("补齐位必须全部为 0")

        self._data: bytes = data
        self._position: int = 0
        self._length: int = len(data) * 8 - padding

    def remaining(self) -> int:
        """返回尚未读取的有效二进制位数量。"""
        return self._length - self._position

    def read_bit(self) -> int:
        """读取一个二进制位，位流结束时引发 EOFError。"""
        if self.remaining() == 0:
            raise EOFError("位流已读取完毕")

        byte_index = self._position // 8
        bit_index = 7 - self._position % 8

        # 使用掩码提取目标位，避免将整个字节转换为字符串。
        bit = (self._data[byte_index] >> bit_index) & 1

        self._position += 1
        return bit

    def read_bits(self, n: int) -> int:
        """读取 n 位并返回整数，非法位数或越界时引发异常。"""
        if n < 0:
            raise ValueError("位数不能为负数")

        if n > self.remaining():
            raise EOFError("剩余有效位不足")

        value = 0

        for _ in range(n):
            value = (value << 1) | self.read_bit()

        return value
