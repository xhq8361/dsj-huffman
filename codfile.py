
"""HUF1 压缩文件格式的读写与完整性校验。"""

from dataclasses import dataclass
from collections.abc import Mapping
from pathlib import Path
import struct
import zlib


MAGIC = b"HUF1"
VERSION = 1
MAX_UINT32 = 0xFFFFFFFF

# 使用大端序，保证不同平台读写的文件格式一致。
HEADER_FORMAT = ">4sBBHI"
ENTRY_FORMAT = ">BI"
TRAILER_FORMAT = ">IB"

HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
ENTRY_SIZE = struct.calcsize(ENTRY_FORMAT)
TRAILER_SIZE = struct.calcsize(TRAILER_FORMAT)


class CodFormatError(ValueError):
    """表示 COD 文件格式错误或内容损坏。"""


@dataclass(frozen=True)
class CodFile:
    """保存从 COD 文件解析出的全部数据。"""

    freqs: dict[int, int]
    crc: int
    payload: bytes
    padding: int
    original_length: int


def calculate_crc32(data: bytes) -> int:
    """计算原始字节数据的 CRC32 校验值。"""
    return zlib.crc32(data) & MAX_UINT32


def verify_crc32(data: bytes, expected: int) -> None:
    """验证数据完整性，校验失败引发 CodFormatError。"""
    if calculate_crc32(data) != expected:
        raise CodFormatError("CRC32 校验失败，文件可能已损坏")


def _validate_metadata(
    freqs: Mapping[int, int],
    original_length: int,
    crc: int,
    payload: bytes,
    padding: int,
) -> None:
    """验证文件元数据，非法内容引发 CodFormatError。"""

    if len(freqs) > 256:
        raise CodFormatError("符号数量不能超过 256")

    if not 0 <= original_length <= MAX_UINT32:
        raise CodFormatError("原始文件大小超出格式限制")

    if not 0 <= crc <= MAX_UINT32:
        raise CodFormatError("CRC32 数值非法")

    if not 0 <= padding <= 7:
        raise CodFormatError("padding 必须在 0～7 之间")

    for symbol, freq in freqs.items():
        if not 0 <= symbol <= 255:
            raise CodFormatError("符号值超出字节范围")

        if not 1 <= freq <= MAX_UINT32:
            raise CodFormatError("符号频率非法")

    # 每个原始字节都应当在频率表中恰好统计一次。
    if sum(freqs.values()) != original_length:
        raise CodFormatError("频率总和与原始文件长度不一致")

    if original_length == 0:
        if freqs or payload or padding != 0 or crc != 0:
            raise CodFormatError("空文件的元数据非法")
        return

    if not payload:
        raise CodFormatError("非空文件缺少压缩数据")

    # 补齐位必须为零，否则文件不符合 HUF1 格式约定。
    if padding and payload[-1] & ((1 << padding) - 1):
        raise CodFormatError("补齐位必须全部为 0")

    valid_bits = len(payload) * 8 - padding

    # 每个原始符号至少需要一个有效编码位。
    if valid_bits < original_length:
        raise CodFormatError("有效编码位数量不足")

    # n 个叶节点组成的哈夫曼树，编码最长为 n-1 位。
    max_code_length = max(1, len(freqs) - 1)

    if valid_bits > original_length * max_code_length:
        raise CodFormatError("有效编码位数量超出合法范围")


def write_cod(
    path: str | Path,
    freqs: Mapping[int, int],
    crc: int,
    payload: bytes,
    padding: int,
) -> None:
    """写入 HUF1 压缩文件。

    元数据非法时引发 CodFormatError，
    文件写入失败时引发 OSError。
    """

    original_length = sum(freqs.values())

    _validate_metadata(
        freqs,
        original_length,
        crc,
        payload,
        padding,
    )

    header = struct.pack(
        HEADER_FORMAT,
        MAGIC,
        VERSION,
        0,
        len(freqs),
        original_length,
    )

    table = bytearray()

    # 固定频率表顺序，使相同输入产生一致的文件内容。
    for symbol, freq in sorted(freqs.items()):
        table.extend(
            struct.pack(ENTRY_FORMAT, symbol, freq)
        )

    trailer = struct.pack(
        TRAILER_FORMAT,
        crc,
        padding,
    )

    # 在创建输出文件之前完成元数据验证。
    with Path(path).open("wb") as file:
        file.write(header)
        file.write(table)
        file.write(trailer)
        file.write(payload)


def read_cod(path: str | Path) -> CodFile:
    """解析 HUF1 压缩文件并返回结构化数据。

    格式非法时引发 CodFormatError，
    文件读取失败时引发 OSError。
    """

    data = Path(path).read_bytes()

    if len(data) < 4 or data[:4] != MAGIC:
        raise CodFormatError("不是本程序的压缩文件")

    if len(data) < HEADER_SIZE + TRAILER_SIZE:
        raise CodFormatError("COD 文件头不完整")

    (
        magic,
        version,
        reserved,
        symbol_count,
        original_length,
    ) = struct.unpack_from(HEADER_FORMAT, data)

    if version != VERSION:
        raise CodFormatError(f"不支持的文件版本：{version}")

    if reserved != 0:
        raise CodFormatError("保留字段必须为 0")

    if symbol_count > 256:
        raise CodFormatError("符号数量不能超过 256")

    table_end = HEADER_SIZE + symbol_count * ENTRY_SIZE
    payload_start = table_end + TRAILER_SIZE

    if len(data) < payload_start:
        raise CodFormatError("频率表或校验字段不完整")

    freqs: dict[int, int] = {}

    offset = HEADER_SIZE

    for _ in range(symbol_count):
        symbol, freq = struct.unpack_from(
            ENTRY_FORMAT,
            data,
            offset,
        )

        # 防止重复符号覆盖已有频率，掩盖损坏的文件头。
        if symbol in freqs:
            raise CodFormatError("频率表包含重复符号")

        freqs[symbol] = freq
        offset += ENTRY_SIZE

    crc, padding = struct.unpack_from(
        TRAILER_FORMAT,
        data,
        table_end,
    )

    payload = data[payload_start:]

    _validate_metadata(
        freqs,
        original_length,
        crc,
        payload,
        padding,
    )

    return CodFile(
        freqs=freqs,
        crc=crc,
        payload=payload,
        padding=padding,
        original_length=original_length,
    )
