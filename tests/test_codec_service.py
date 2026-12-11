
"""编解码业务服务自动化测试。"""

import pytest

from services.codec_service import (
    compress_file,
    decompress_file,
)


QUEUE_TYPES = ("heap", "list", "linked")


# ==================== 编解码往返测试 ====================


@pytest.mark.parametrize("queue_type", QUEUE_TYPES)
@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"A" * 100,
        b"AAAAABBCD",
        "哈夫曼编码与数据结构测试".encode("utf-8"),
    ],
    ids=[
        "empty",
        "single_symbol",
        "ascii",
        "chinese",
    ],
)
def test_codec_roundtrip(
    tmp_path,
    queue_type,
    data,
):
    """验证三种队列对不同文本的无损压缩与解压。"""

    source = tmp_path / "source.txt"
    compressed = tmp_path / "source.cod"
    restored = tmp_path / "restored.txt"

    source.write_bytes(data)

    encode_result = compress_file(
        source,
        compressed,
        queue_type=queue_type,
    )

    assert compressed.is_file()
    assert encode_result["original_size"] == len(data)

    assert (
        encode_result["compressed_size"]
        == compressed.stat().st_size
    )

    decode_result = decompress_file(
        compressed,
        restored,
    )

    assert restored.is_file()
    assert restored.read_bytes() == data

    assert decode_result["restored_size"] == len(data)
    assert decode_result["integrity"] == "通过"

    assert (
        encode_result["crc"]
        == decode_result["crc"]
    )


# ==================== 日志回调测试 ====================


def test_codec_log_callback(tmp_path):
    """验证业务服务能够向外部发送运行日志。"""

    source = tmp_path / "source.txt"
    compressed = tmp_path / "source.cod"
    restored = tmp_path / "restored.txt"

    source.write_bytes(b"AAAAABBCD")

    encode_logs = []
    decode_logs = []

    compress_file(
        source,
        compressed,
        log=encode_logs.append,
    )

    decompress_file(
        compressed,
        restored,
        log=decode_logs.append,
    )

    assert encode_logs
    assert decode_logs

    assert all(
        isinstance(item, str)
        for item in encode_logs
    )

    assert all(
        isinstance(item, str)
        for item in decode_logs
    )


# ==================== 文件安全测试 ====================


def test_compress_does_not_overwrite(tmp_path):
    """验证压缩服务不会覆盖已有目标文件。"""

    source = tmp_path / "source.txt"
    target = tmp_path / "source.cod"

    source.write_bytes(b"AAAAABBCD")
    target.write_bytes(b"protected content")

    with pytest.raises((OSError, ValueError)):
        compress_file(source, target)

    assert target.read_bytes() == b"protected content"


def test_decompress_invalid_cod(tmp_path):
    """验证非法压缩文件能够被拒绝。"""

    source = tmp_path / "broken.cod"
    target = tmp_path / "restored.txt"

    source.write_bytes(b"INVALID COD FILE")

    with pytest.raises(
        (OSError, ValueError, RuntimeError)
    ):
        decompress_file(source, target)

    assert not target.exists()


def test_decompress_does_not_overwrite(tmp_path):
    """验证解压服务不会覆盖已有文本。"""

    source = tmp_path / "source.txt"
    compressed = tmp_path / "source.cod"
    restored = tmp_path / "restored.txt"

    source.write_bytes(b"AAAAABBCD")

    compress_file(source, compressed)

    restored.write_bytes(b"protected content")

    with pytest.raises((OSError, ValueError)):
        decompress_file(
            compressed,
            restored,
        )

    assert (
        restored.read_bytes()
        == b"protected content"
    )


# ==================== 压缩统计测试 ====================


def test_compression_statistics(tmp_path):
    """验证经典示例的压缩文件统计数据。"""

    source = tmp_path / "demo.txt"
    target = tmp_path / "demo.cod"

    source.write_bytes(b"AAAAABBCD")

    result = compress_file(
        source,
        target,
        queue_type="heap",
    )

    assert result["original_size"] == 9
    assert result["symbol_count"] == 4

    # HUF1 固定头部 17 字节，
    # 每个符号频率记录占 5 字节。
    assert result["metadata_size"] == 37

    # 有效编码为 15 位，占用 2 字节。
    assert result["valid_bits"] == 15
    assert result["payload_size"] == 2
    assert result["padding"] == 1

    assert result["compressed_size"] == 39
    assert target.stat().st_size == 39

    assert result["average_length"] == pytest.approx(
        15 / 9
    )

    assert result["elapsed_ms"] >= 0
