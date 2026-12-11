
"""公共哈夫曼文件压缩与解压业务服务。"""

from collections import Counter
from collections.abc import Callable
from pathlib import Path
from time import perf_counter_ns

from services.file_service import (
    read_text,
    check_output,
)

from huffman import encode
from services.tree_service import build_selected_tree, selected_codes, decode_selected

from codfile import (
    CodFormatError,
    calculate_crc32,
    verify_crc32,
    write_cod,
    read_cod,
)


# ==================== 类型定义 ====================

CodecResult = dict[str, int | float | str]

LogCallback = Callable[[str], None]


def _emit_log(
    callback: LogCallback | None,
    message: str,
) -> None:
    """在存在日志回调时发送消息。"""

    if callback is not None:
        callback(message)


# ==================== 文件压缩 ====================


def compress_file(
    source: Path,
    target: Path,
    queue_type: str = "heap",
    log: LogCallback | None = None,
    *,
    tree_type: str = "pointer",
) -> CodecResult:
    """压缩 UTF-8 文本并返回实际统计结果。"""

    source = Path(source)
    target = Path(target)

    start = perf_counter_ns()

    check_output(
        source,
        target,
        ".cod",
    )

    _emit_log(
        log,
        "[INFO] 正在读取原始文件……",
    )

    data = read_text(source)

    original_size = len(data)

    _emit_log(
        log,
        f"[INFO] 原始文件大小："
        f"{original_size:,} 字节",
    )

    _emit_log(
        log,
        "[INFO] 正在统计符号频率……",
    )

    freqs = Counter(data)

    symbol_count = len(freqs)

    _emit_log(
        log,
        f"[INFO] 不同符号数量：{symbol_count}",
    )

    # 构建哈夫曼树。
    _emit_log(
        log,
        f"[INFO] 正在构建哈夫曼树：{queue_type} / {tree_type}",
    )

    tree_start = perf_counter_ns()

    root = build_selected_tree(freqs, queue_type, tree_type)

    tree_ms = (
        perf_counter_ns() - tree_start
    ) / 1_000_000

    _emit_log(
        log,
        f"[INFO] 建树耗时：{tree_ms:.3f} ms",
    )

    # 生成编码表。
    _emit_log(
        log,
        "[INFO] 正在生成哈夫曼编码表……",
    )

    codes = selected_codes(root)

    # 编码并打包位流。
    _emit_log(
        log,
        "[INFO] 正在编码并打包二进制位流……",
    )

    payload, padding = encode(
        data,
        codes,
    )

    # CRC32 校验值。
    _emit_log(
        log,
        "[INFO] 正在计算 CRC32 校验值……",
    )

    crc = calculate_crc32(data)

    # 写入 HUF1 压缩文件。
    _emit_log(
        log,
        "[INFO] 正在写入 COD 压缩文件……",
    )

    write_cod(
        target,
        freqs,
        crc,
        payload,
        padding,
    )

    compressed_size = target.stat().st_size

    elapsed_ms = (
        perf_counter_ns() - start
    ) / 1_000_000

    payload_size = len(payload)

    valid_bits = payload_size * 8 - padding

    metadata_size = 17 + 5 * symbol_count

    ratio = (
        compressed_size / original_size * 100
        if original_size
        else 0.0
    )

    saving = (
        100 - ratio
        if original_size
        else 0.0
    )

    average_length = (
        valid_bits / original_size
        if original_size
        else 0.0
    )

    crc_text = f"{crc:08X}"

    # 统一输出统计日志。
    _emit_log(
        log,
        f"[INFO] 元数据大小：{metadata_size} 字节",
    )

    _emit_log(
        log,
        f"[INFO] 编码数据大小：{payload_size} 字节",
    )

    _emit_log(
        log,
        f"[INFO] 有效编码位数：{valid_bits}",
    )

    _emit_log(
        log,
        f"[INFO] 平均码长："
        f"{average_length:.3f} bit/符号",
    )

    _emit_log(
        log,
        f"[INFO] 补齐位数：{padding}",
    )

    _emit_log(
        log,
        f"[INFO] CRC32：{crc_text}",
    )

    if original_size and compressed_size >= original_size:

        _emit_log(
            log,
            "[WARN] 文件头开销或数据分布"
            "导致压缩后未缩小",
        )

    # 保留原有 GUI 使用的全部字段，
    # 并补充 CLI 所需要的统计字段。
    return {
        "original_size": original_size,
        "compressed_size": compressed_size,
        "ratio": ratio,
        "saving": saving,
        "elapsed_ms": elapsed_ms,
        "tree_ms": tree_ms,
        "symbol_count": symbol_count,
        "average_length": average_length,
        "metadata_size": metadata_size,
        "payload_size": payload_size,
        "valid_bits": valid_bits,
        "padding": padding,
        "crc": crc_text,
        "queue_type": queue_type,
        "tree_type": tree_type,
        "output": str(target),
    }


# ==================== 文件解压 ====================


def decompress_file(
    source: Path,
    target: Path,
    log: LogCallback | None = None,
    *,
    queue_type: str = "heap",
    tree_type: str = "pointer",
) -> CodecResult:
    """解压 COD 文件并完成全部完整性校验。"""

    source = Path(source)
    target = Path(target)

    start = perf_counter_ns()

    if source.suffix.lower() != ".cod":

        raise CodFormatError(
            "不是本程序的压缩文件"
        )

    check_output(
        source,
        target,
        ".txt",
    )

    # 读取压缩文件。
    _emit_log(
        log,
        "[INFO] 正在解析 COD 文件头……",
    )

    cod = read_cod(source)

    compressed_size = source.stat().st_size

    _emit_log(
        log,
        f"[INFO] 压缩文件大小："
        f"{compressed_size:,} 字节",
    )

    _emit_log(
        log,
        f"[INFO] 不同符号数量："
        f"{len(cod.freqs)}",
    )

    # 根据频率表重建哈夫曼树。
    _emit_log(
        log,
        "[INFO] 正在重建哈夫曼树……",
    )

    root = build_selected_tree(cod.freqs, queue_type, tree_type)

    # 解码二进制位流。
    _emit_log(
        log,
        "[INFO] 正在译码二进制位流……",
    )

    data = decode_selected(
        cod.payload,
        root,
        cod.original_length,
        cod.padding,
    )

    # CRC32 校验。
    _emit_log(
        log,
        "[INFO] 正在验证 CRC32……",
    )

    verify_crc32(
        data,
        cod.crc,
    )

    _emit_log(
        log,
        "[INFO] CRC32 校验通过",
    )

    # 频率表一致性校验。
    if Counter(data) != cod.freqs:

        raise CodFormatError(
            "译码结果与频率表不一致"
        )

    _emit_log(
        log,
        "[INFO] 字符频率表校验通过",
    )

    # 确保还原数据是合法 UTF-8。
    data.decode("utf-8")

    # 只有全部校验成功后才能写入。
    _emit_log(
        log,
        "[INFO] 正在写入还原文件……",
    )

    with target.open("xb") as file:

        file.write(data)

    elapsed_ms = (
        perf_counter_ns() - start
    ) / 1_000_000

    return {
        "compressed_size": compressed_size,
        "restored_size": len(data),
        "elapsed_ms": elapsed_ms,
        "symbol_count": len(cod.freqs),
        "integrity": "通过",
        "queue_type": queue_type,
        "tree_type": tree_type,
        "crc": f"{cod.crc:08X}",
        "output": str(target),
    }
