
"""HUF1 压缩文件格式的单元测试。"""

from pathlib import Path
from collections import Counter
import struct

import pytest

from codfile import (
    CodFormatError,
    calculate_crc32,
    verify_crc32,
    write_cod,
    read_cod,
)

from huffman import build_tree, build_codes, encode


def create_sample(path: Path) -> bytes:
    """创建合法的测试压缩文件，返回原始数据。"""
    data = b"AAAAABBCD"
    freqs = Counter(data)

    root = build_tree(freqs)
    codes = build_codes(root)
    payload, padding = encode(data, codes)

    write_cod(
        path,
        freqs,
        calculate_crc32(data),
        payload,
        padding,
    )

    return data


def test_roundtrip(tmp_path: Path) -> None:
    """验证 COD 文件写入和读取结果一致。"""
    path = tmp_path / "sample.cod"
    data = create_sample(path)

    result = read_cod(path)

    assert result.freqs == dict(Counter(data))
    assert result.original_length == len(data)
    assert result.crc == calculate_crc32(data)

    root = build_tree(Counter(data))
    expected_payload, expected_padding = encode(
        data,
        build_codes(root),
    )

    assert result.payload == expected_payload
    assert result.padding == expected_padding


def test_binary_format(tmp_path: Path) -> None:
    """验证文件头字段、字节序和频率表顺序。"""
    path = tmp_path / "format.cod"

    write_cod(
        path,
        {66: 2, 65: 2},
        calculate_crc32(b"ABBA"),
        b"\x60",
        4,
    )

    raw = path.read_bytes()

    expected = (
        b"HUF1"
        + b"\x01\x00"
        + b"\x00\x02"
        + b"\x00\x00\x00\x04"
        + b"\x41\x00\x00\x00\x02"
        + b"\x42\x00\x00\x00\x02"
        + struct.pack(">I", calculate_crc32(b"ABBA"))
        + b"\x04\x60"
    )

    assert raw == expected
    assert len(raw) == 28


def test_empty_file(tmp_path: Path) -> None:
    """验证空文件的元数据和文件大小。"""
    path = tmp_path / "empty.cod"

    write_cod(path, {}, 0, b"", 0)

    result = read_cod(path)

    assert result.freqs == {}
    assert result.original_length == 0
    assert result.payload == b""
    assert result.padding == 0
    assert result.crc == 0
    assert path.stat().st_size == 17


def test_single_symbol(tmp_path: Path) -> None:
    """验证单字符压缩文件的存储格式。"""
    path = tmp_path / "single.cod"

    write_cod(
        path,
        {65: 5},
        calculate_crc32(b"AAAAA"),
        b"\x00",
        3,
    )

    result = read_cod(path)

    assert result.freqs == {65: 5}
    assert result.original_length == 5
    assert result.payload == b"\x00"
    assert result.padding == 3


def test_all_symbols(tmp_path: Path) -> None:
    """验证频率表可以容纳全部 256 种字节值。"""
    path = tmp_path / "all.cod"
    data = bytes(range(256))

    freqs = Counter(data)
    root = build_tree(freqs)
    payload, padding = encode(data, build_codes(root))

    write_cod(
        path,
        freqs,
        calculate_crc32(data),
        payload,
        padding,
    )

    result = read_cod(path)

    assert len(result.freqs) == 256
    assert result.original_length == 256


def test_invalid_magic(tmp_path: Path) -> None:
    """验证错误文件标识能够被识别。"""
    path = tmp_path / "invalid.cod"
    path.write_bytes(b"TEST")

    with pytest.raises(
        CodFormatError,
        match="不是本程序的压缩文件",
    ):
        read_cod(path)


def test_invalid_version(tmp_path: Path) -> None:
    """验证未知文件版本不能被读取。"""
    path = tmp_path / "version.cod"
    create_sample(path)

    raw = bytearray(path.read_bytes())
    raw[4] = 99
    path.write_bytes(raw)

    with pytest.raises(CodFormatError, match="版本"):
        read_cod(path)


def test_invalid_reserved(tmp_path: Path) -> None:
    """验证非零保留字段会被拒绝。"""
    path = tmp_path / "reserved.cod"
    create_sample(path)

    raw = bytearray(path.read_bytes())
    raw[5] = 1
    path.write_bytes(raw)

    with pytest.raises(CodFormatError, match="保留"):
        read_cod(path)


def test_invalid_symbol_count(tmp_path: Path) -> None:
    """验证超过 256 的符号数量会被拒绝。"""
    path = tmp_path / "count.cod"
    create_sample(path)

    raw = bytearray(path.read_bytes())
    struct.pack_into(">H", raw, 6, 257)
    path.write_bytes(raw)

    with pytest.raises(CodFormatError):
        read_cod(path)


def test_truncated_header(tmp_path: Path) -> None:
    """验证不完整的文件头会被拒绝。"""
    path = tmp_path / "header.cod"
    path.write_bytes(b"HUF1\x01")

    with pytest.raises(CodFormatError):
        read_cod(path)


def test_truncated_table(tmp_path: Path) -> None:
    """验证不完整的频率表会被拒绝。"""
    path = tmp_path / "table.cod"
    create_sample(path)

    path.write_bytes(path.read_bytes()[:20])

    with pytest.raises(CodFormatError):
        read_cod(path)


def test_duplicate_symbol(tmp_path: Path) -> None:
    """验证频率表中不允许出现重复符号。"""
    path = tmp_path / "duplicate.cod"
    create_sample(path)

    raw = bytearray(path.read_bytes())

    # 第二条频率记录的符号改成第一条记录的符号。
    raw[17] = raw[12]
    path.write_bytes(raw)

    with pytest.raises(CodFormatError, match="重复"):
        read_cod(path)


def test_frequency_mismatch(tmp_path: Path) -> None:
    """验证频率总和必须等于原始长度。"""
    path = tmp_path / "length.cod"
    create_sample(path)

    raw = bytearray(path.read_bytes())
    struct.pack_into(">I", raw, 8, 999)
    path.write_bytes(raw)

    with pytest.raises(CodFormatError, match="频率总和"):
        read_cod(path)


def test_invalid_padding(tmp_path: Path) -> None:
    """验证超出合法范围的 padding 会被拒绝。"""
    path = tmp_path / "padding.cod"
    create_sample(path)

    raw = bytearray(path.read_bytes())

    symbol_count = struct.unpack_from(">H", raw, 6)[0]
    padding_offset = 12 + 5 * symbol_count + 4

    raw[padding_offset] = 8
    path.write_bytes(raw)

    with pytest.raises(CodFormatError, match="padding"):
        read_cod(path)


def test_nonzero_padding(tmp_path: Path) -> None:
    """验证补齐位必须全部为零。"""
    path = tmp_path / "padding_bits.cod"

    with pytest.raises(CodFormatError, match="补齐位"):
        write_cod(
            path,
            {65: 3},
            calculate_crc32(b"AAA"),
            b"\x01",
            5,
        )

    assert not path.exists()


def test_missing_payload(tmp_path: Path) -> None:
    """验证非空文件必须包含压缩数据。"""
    path = tmp_path / "payload.cod"

    with pytest.raises(CodFormatError):
        write_cod(path, {65: 1}, 0, b"", 0)

    assert not path.exists()


def test_crc32_known_value() -> None:
    """使用标准测试向量验证 CRC32 数值。"""
    assert calculate_crc32(b"123456789") == 0xCBF43926
    assert calculate_crc32(b"") == 0


def test_crc32_correct() -> None:
    """验证正确的 CRC32 不会引发异常。"""
    data = b"Hello, Huffman!"
    verify_crc32(data, calculate_crc32(data))


def test_crc32_mismatch() -> None:
    """验证修改后的原始数据无法通过 CRC32 校验。"""
    original = b"Hello"
    damaged = b"Hallo"

    with pytest.raises(CodFormatError, match="CRC32"):
        verify_crc32(damaged, calculate_crc32(original))


def test_damaged_crc_field(tmp_path: Path) -> None:
    """验证损坏的 CRC32 字段能在完整性检查时发现。"""
    path = tmp_path / "crc.cod"
    original = create_sample(path)

    raw = bytearray(path.read_bytes())

    symbol_count = struct.unpack_from(">H", raw, 6)[0]
    crc_offset = 12 + 5 * symbol_count

    raw[crc_offset] ^= 0xFF
    path.write_bytes(raw)

    result = read_cod(path)

    with pytest.raises(CodFormatError, match="CRC32"):
        verify_crc32(original, result.crc)


def test_invalid_frequency(tmp_path: Path) -> None:
    """验证频率为零的符号不能写入文件。"""
    path = tmp_path / "frequency.cod"

    with pytest.raises(CodFormatError):
        write_cod(path, {65: 0}, 0, b"", 0)

    assert not path.exists()


def test_file_not_found(tmp_path: Path) -> None:
    """验证不存在的文件会引发 FileNotFoundError。"""
    with pytest.raises(FileNotFoundError):
        read_cod(tmp_path / "missing.cod")
