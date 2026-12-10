
"""哈夫曼压缩系统的端到端测试。"""

from pathlib import Path
import struct
import subprocess
import sys

import pytest


PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAIN_FILE = PROJECT_ROOT / "main.py"


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    """启动独立进程执行命令，返回程序运行结果。"""
    return subprocess.run(
        [sys.executable, str(MAIN_FILE), *args],
        capture_output=True,
        text=True,
        errors="replace",
        cwd=PROJECT_ROOT,
    )


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"A",
        b"A" * 1000,
        b"AB" * 1000,
        b"Hello, World!",
        b"Huffman coding is a lossless algorithm. " * 500,
        "你好，哈夫曼编码与译码器！".encode("utf-8"),
        "English 中文 12345".encode("utf-8"),
        b"First line\r\nSecond line\r\n",
        b"\xef\xbb\xbfHello",
    ],
)
@pytest.mark.parametrize(
    "queue_type",
    ["heap", "list", "linked"],
)
def test_roundtrip(
    tmp_path: Path,
    data: bytes,
    queue_type: str,
) -> None:
    """验证三种队列均能完成无损压缩与独立解压。"""
    source = tmp_path / "source.txt"
    compressed = tmp_path / "source.cod"
    restored = tmp_path / "restored.txt"

    source.write_bytes(data)

    result = run_cli(
        "encode",
        str(source),
        "--queue",
        queue_type,
    )

    assert result.returncode == 0, result.stderr
    assert compressed.exists()

    # 使用独立进程解压，验证程序不依赖压缩时的内存状态。
    result = run_cli(
        "decode",
        str(compressed),
        "-o",
        str(restored),
    )

    assert result.returncode == 0, result.stderr
    assert restored.read_bytes() == data


def test_compression_effect(tmp_path: Path) -> None:
    """验证具有大量重复符号的文件能够实际缩小。"""
    source = tmp_path / "repeat.txt"
    compressed = tmp_path / "repeat.cod"

    source.write_bytes(b"A" * 10000)

    result = run_cli("encode", str(source))

    assert result.returncode == 0, result.stderr
    assert compressed.stat().st_size < source.stat().st_size


def test_custom_output(tmp_path: Path) -> None:
    """验证用户可以指定压缩文件输出路径。"""
    source = tmp_path / "source.txt"
    compressed = tmp_path / "custom.cod"

    source.write_bytes(b"Hello, Huffman!")

    result = run_cli(
        "encode",
        str(source),
        "-o",
        str(compressed),
    )

    assert result.returncode == 0, result.stderr
    assert compressed.exists()


def test_missing_input(tmp_path: Path) -> None:
    """验证不存在的输入文件会被拒绝。"""
    source = tmp_path / "missing.txt"

    result = run_cli("encode", str(source))

    assert result.returncode == 2
    assert not source.with_suffix(".cod").exists()


def test_invalid_utf8(tmp_path: Path) -> None:
    """验证非法 UTF-8 数据不能生成压缩文件。"""
    source = tmp_path / "invalid.txt"
    source.write_bytes(b"\xff\xfe\x80")

    result = run_cli("encode", str(source))

    assert result.returncode == 2
    assert not source.with_suffix(".cod").exists()


def test_invalid_input_suffix(tmp_path: Path) -> None:
    """验证非 TXT 输入文件会被拒绝。"""
    source = tmp_path / "source.bin"
    source.write_bytes(b"Hello")

    result = run_cli("encode", str(source))

    assert result.returncode == 2


def test_invalid_output_suffix(tmp_path: Path) -> None:
    """验证压缩文件必须使用 COD 后缀。"""
    source = tmp_path / "source.txt"
    target = tmp_path / "source.zip"

    source.write_bytes(b"Hello")

    result = run_cli(
        "encode",
        str(source),
        "-o",
        str(target),
    )

    assert result.returncode == 2
    assert not target.exists()


def test_invalid_magic(tmp_path: Path) -> None:
    """验证伪造的 COD 文件不能被解压。"""
    source = tmp_path / "invalid.cod"
    target = tmp_path / "restored.txt"

    source.write_bytes(b"INVALID FILE")

    result = run_cli(
        "decode",
        str(source),
        "-o",
        str(target),
    )

    assert result.returncode == 2
    assert not target.exists()


def test_crc_damage(tmp_path: Path) -> None:
    """验证 CRC32 字段损坏时不会产生解压文件。"""
    source = tmp_path / "source.txt"
    compressed = tmp_path / "source.cod"
    target = tmp_path / "restored.txt"

    source.write_bytes(b"Hello, Huffman!")

    result = run_cli("encode", str(source))
    assert result.returncode == 0, result.stderr

    raw = bytearray(compressed.read_bytes())

    symbol_count = struct.unpack_from(">H", raw, 6)[0]
    crc_offset = 12 + symbol_count * 5

    # 只修改校验字段，使文件格式合法但完整性校验失败。
    raw[crc_offset] ^= 0xFF
    compressed.write_bytes(raw)

    result = run_cli(
        "decode",
        str(compressed),
        "-o",
        str(target),
    )

    assert result.returncode == 2
    assert not target.exists()


def test_truncated_file(tmp_path: Path) -> None:
    """验证截断后的压缩文件不能正常解压。"""
    source = tmp_path / "source.txt"
    compressed = tmp_path / "source.cod"
    target = tmp_path / "restored.txt"

    source.write_bytes(b"ABCD" * 100)

    result = run_cli("encode", str(source))
    assert result.returncode == 0, result.stderr

    compressed.write_bytes(compressed.read_bytes()[:-1])

    result = run_cli(
        "decode",
        str(compressed),
        "-o",
        str(target),
    )

    assert result.returncode == 2
    assert not target.exists()


def test_encode_no_overwrite(tmp_path: Path) -> None:
    """验证压缩程序不会覆盖已有文件。"""
    source = tmp_path / "source.txt"
    compressed = tmp_path / "source.cod"

    source.write_bytes(b"Hello")
    compressed.write_bytes(b"Existing file")

    result = run_cli("encode", str(source))

    assert result.returncode == 2
    assert compressed.read_bytes() == b"Existing file"


def test_decode_no_overwrite(tmp_path: Path) -> None:
    """验证解压程序不会覆盖已有文本。"""
    source = tmp_path / "source.txt"
    compressed = tmp_path / "source.cod"

    source.write_bytes(b"Original content")

    result = run_cli("encode", str(source))
    assert result.returncode == 0, result.stderr

    result = run_cli("decode", str(compressed))

    assert result.returncode == 2
    assert source.read_bytes() == b"Original content"


def test_identical_cod_files(tmp_path: Path) -> None:
    """验证三种队列生成完全相同的压缩文件。"""
    source = tmp_path / "source.txt"
    source.write_bytes(b"AAAABBBBCCCCDDDDEEEEFFFF")

    outputs: list[bytes] = []

    for queue_type in ("heap", "list", "linked"):
        target = tmp_path / f"{queue_type}.cod"

        result = run_cli(
            "encode",
            str(source),
            "-o",
            str(target),
            "--queue",
            queue_type,
        )

        assert result.returncode == 0, result.stderr
        outputs.append(target.read_bytes())

    assert outputs[0] == outputs[1] == outputs[2]


def test_benchmark(tmp_path: Path) -> None:
    """验证性能实验能够正常执行并展示三种队列。"""
    source = tmp_path / "source.txt"
    source.write_bytes(b"Huffman coding" * 100)

    result = run_cli(
        "bench",
        str(source),
        "--repeat",
        "10",
    )

    assert result.returncode == 0, result.stderr
    assert "MinHeapQueue" in result.stdout
    assert "UnsortedListQueue" in result.stdout
    assert "SortedLinkedQueue" in result.stdout


def test_invalid_repeat(tmp_path: Path) -> None:
    """验证非法实验次数会被拒绝。"""
    source = tmp_path / "source.txt"
    source.write_bytes(b"Hello")

    result = run_cli(
        "bench",
        str(source),
        "--repeat",
        "0",
    )

    assert result.returncode == 2


def test_help() -> None:
    """验证程序能够正常显示命令行帮助。"""
    result = run_cli("--help")

    assert result.returncode == 0
    assert "encode" in result.stdout
    assert "decode" in result.stdout
    assert "bench" in result.stdout
