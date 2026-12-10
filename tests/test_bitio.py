
"""二进制位流模块的单元测试。"""

import pytest

from bitio import BitWriter, BitReader


def test_single_byte() -> None:
    """验证完整字节的写入。"""
    writer = BitWriter()
    writer.write_bits(0b10110010, 8)

    assert writer.finish() == b"\xb2"
    assert writer.padding == 0


def test_padding() -> None:
    """验证不足一个字节时的补零规则。"""
    writer = BitWriter()
    writer.write_bits(0b101, 3)

    assert writer.finish() == b"\xa0"
    assert writer.padding == 5


def test_cross_byte() -> None:
    """验证跨字节边界的写入。"""
    writer = BitWriter()
    writer.write_bits(0b10110010101, 11)

    assert writer.finish() == b"\xb2\xa0"
    assert writer.padding == 5


def test_read_single_bit() -> None:
    """验证单个位的读取顺序。"""
    reader = BitReader(b"\xa0", padding=5)

    assert reader.read_bit() == 1
    assert reader.read_bit() == 0
    assert reader.read_bit() == 1
    assert reader.remaining() == 0


def test_read_multiple_bits() -> None:
    """验证跨字节读取多个二进制位。"""
    reader = BitReader(b"\xb2\xa0", padding=5)

    assert reader.read_bits(11) == 0b10110010101
    assert reader.remaining() == 0


@pytest.mark.parametrize(
    "bits",
    [
        "",
        "0",
        "1",
        "101",
        "10110010",
        "10110010101",
        "1111111111111111",
        "00000000000000000",
    ],
)
def test_roundtrip(bits: str) -> None:
    """验证不同长度的位序列写入后能够完整还原。"""
    writer = BitWriter()

    for bit in bits:
        writer.write_bit(int(bit))

    reader = BitReader(writer.finish(), writer.padding)

    result = "".join(
        str(reader.read_bit())
        for _ in range(reader.remaining())
    )

    assert result == bits


def test_empty_stream() -> None:
    """验证空位流的处理。"""
    writer = BitWriter()

    assert writer.finish() == b""
    assert writer.padding == 0

    reader = BitReader(b"")

    assert reader.remaining() == 0


def test_invalid_bit() -> None:
    """验证非法二进制位的异常处理。"""
    writer = BitWriter()

    with pytest.raises(ValueError):
        writer.write_bit(2)


def test_invalid_value() -> None:
    """验证超出指定位宽的数值。"""
    writer = BitWriter()

    with pytest.raises(ValueError):
        writer.write_bits(8, 3)

    with pytest.raises(ValueError):
        writer.write_bits(-1, 3)

    with pytest.raises(ValueError):
        writer.write_bits(1, -1)


def test_invalid_padding() -> None:
    """验证非法补齐位的异常处理。"""
    with pytest.raises(ValueError):
        BitReader(b"\x00", padding=8)

    with pytest.raises(ValueError):
        BitReader(b"", padding=1)

    with pytest.raises(ValueError):
        BitReader(b"\x01", padding=1)


def test_read_overflow() -> None:
    """验证越界读取不会消耗有效位。"""
    reader = BitReader(b"\xa0", padding=5)

    with pytest.raises(EOFError):
        reader.read_bits(4)

    assert reader.remaining() == 3
    assert reader.read_bits(3) == 0b101

    with pytest.raises(EOFError):
        reader.read_bit()


def test_finish_repeatable() -> None:
    """验证重复完成操作不会破坏内部状态。"""
    writer = BitWriter()
    writer.write_bits(0b101, 3)

    assert writer.finish() == writer.finish()

    writer.write_bits(0b10, 2)

    assert writer.finish() == b"\xb0"
    assert writer.padding == 3
