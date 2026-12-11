
"""哈夫曼文件压缩与解压缩系统的命令行入口。"""

import argparse

from pathlib import Path

# 保留原有导入接口，兼容已有测试。
from services.file_service import (
    read_text,
    check_output,
)

from services.codec_service import (
    compress_file as compress_service,
    decompress_file as decompress_service,
)

from services.benchmark_service import (
    QUEUE_TYPES,
    benchmark_file,
)


# ==================== 文件压缩 ====================


def compress_file(
    source: Path,
    target: Path,
    queue_type: str = "heap",
) -> None:
    """调用公共压缩服务并显示统计结果。"""

    result = compress_service(
        source,
        target,
        queue_type,
    )

    original_size = result["original_size"]

    compressed_size = result["compressed_size"]

    print("\n========== 压缩完成 ==========")

    print(f"输入文件：{source}")

    print(f"输出文件：{target}")

    print(
        f"读取 {original_size} 字节，"
        f"统计 {result['symbol_count']} 种符号"
    )

    print(
        f"建树耗时 {result['tree_ms']:.3f} ms"
        f"（{queue_type}）"
    )

    if original_size > 0:

        print(
            f"输出 {compressed_size} 字节，"
            f"压缩率 {result['ratio']:.2f}%，"
            f"平均码长 "
            f"{result['average_length']:.2f} bit/符号"
        )

        print(
            f"空间节省率：{result['saving']:.2f}%"
        )

        if compressed_size >= original_size:

            print(
                "提示：文件头开销或数据分布"
                "导致压缩后未缩小"
            )

    else:

        print(f"输出 {compressed_size} 字节")

        print(
            "压缩率：不适用（原始文件为空）"
        )

    print(
        f"元数据大小："
        f"{result['metadata_size']} 字节"
    )

    print(
        f"编码数据大小："
        f"{result['payload_size']} 字节"
    )

    print(
        f"有效编码位数：{result['valid_bits']}"
    )

    print(
        f"补齐位数：{result['padding']}"
    )

    print(
        f"CRC32：{result['crc']}"
    )

    print(
        f"总耗时：{result['elapsed_ms']:.3f} ms"
    )

    print("==============================")


# ==================== 文件解压 ====================


def decompress_file(
    source: Path,
    target: Path,
) -> None:
    """调用公共解压服务并显示统计结果。"""

    result = decompress_service(
        source,
        target,
    )

    print("\n========== 解压完成 ==========")

    print(f"输入文件：{source}")

    print(f"输出文件：{target}")

    print(
        f"压缩文件大小："
        f"{result['compressed_size']} 字节"
    )

    print(
        f"还原文件大小："
        f"{result['restored_size']} 字节"
    )

    print(
        f"CRC32：{result['crc']}"
    )

    print(
        f"完整性校验：{result['integrity']}"
    )

    print(
        f"总耗时：{result['elapsed_ms']:.3f} ms"
    )

    print("==============================")


# ==================== 性能实验 ====================


def benchmark(
    source: Path,
    repeat: int = 100,
) -> None:
    """调用公共实验服务并打印统计结果。"""

    results = benchmark_file(
        source,
        repeat,
        allow_empty=True,
    )

    names = {
        "heap": "MinHeapQueue",
        "list": "UnsortedListQueue",
        "linked": "SortedLinkedQueue",
    }

    print(
        "\n========== 优先队列性能实验 =========="
    )

    print(f"测试文件：{source}")

    print(
        f"原始数据：{source.stat().st_size} 字节"
    )

    print(
        f"不同符号数量：{results[0].symbol_count}"
    )

    print(
        f"每种实现重复次数：{repeat}"
    )

    print("计时范围：仅哈夫曼树构建")

    print("建树结果一致性：通过")

    print()

    print(
        f"{'Queue':<22}"
        f"{'Mean(ms)':>12}"
        f"{'Median(ms)':>14}"
        f"{'Min(ms)':>12}"
        f"{'Max(ms)':>12}"
    )

    print("-" * 72)

    for result in results:

        print(
            f"{names[result.queue_type]:<22}"
            f"{result.mean_ms:>12.6f}"
            f"{result.median_ms:>14.6f}"
            f"{result.min_ms:>12.6f}"
            f"{result.max_ms:>12.6f}"
        )

    print("-" * 72)

    fastest = min(
        results,
        key=lambda result: result.mean_ms,
    )

    print(
        "本次实验平均耗时最短："
        f"{names[fastest.queue_type]}"
    )

    print(
        "======================================"
    )


# ==================== CLI 参数解析 ====================


def create_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器。"""

    parser = argparse.ArgumentParser(
        description="哈夫曼编码与译码器（HUF1）",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    # 压缩命令。
    encode_parser = subparsers.add_parser(
        "encode",
        help="压缩 TXT 文本文件",
    )

    encode_parser.add_argument(
        "input",
        type=Path,
        help="输入 TXT 文件",
    )

    encode_parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="输出 COD 文件路径",
    )

    encode_parser.add_argument(
        "--queue",
        choices=QUEUE_TYPES,
        default="heap",
        help="优先队列类型，默认 heap",
    )

    # 解压命令。
    decode_parser = subparsers.add_parser(
        "decode",
        help="解压 COD 文件",
    )

    decode_parser.add_argument(
        "input",
        type=Path,
        help="输入 COD 文件",
    )

    decode_parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="输出 TXT 文件路径",
    )

    # 性能实验命令。
    bench_parser = subparsers.add_parser(
        "bench",
        help="对比三种优先队列建树性能",
    )

    bench_parser.add_argument(
        "input",
        type=Path,
        help="实验使用的 TXT 文件",
    )

    bench_parser.add_argument(
        "--repeat",
        type=int,
        default=100,
        help="重复实验次数，默认 100",
    )

    return parser


# ==================== 命令行入口 ====================


def main(
    argv: list[str] | None = None,
) -> int:
    """成功返回 0，处理失败返回 2。"""

    parser = create_parser()

    args = parser.parse_args(argv)

    try:

        if args.command == "encode":

            target = (
                args.output
                or args.input.with_suffix(".cod")
            )

            compress_file(
                args.input,
                target,
                args.queue,
            )

        elif args.command == "decode":

            target = (
                args.output
                or args.input.with_suffix(".txt")
            )

            decompress_file(
                args.input,
                target,
            )

        elif args.command == "bench":

            benchmark(
                args.input,
                args.repeat,
            )

    except (
        OSError,
        ValueError,
        RuntimeError,
    ) as error:

        parser.exit(
            2,
            f"错误：{error}\n",
        )

    return 0


if __name__ == "__main__":

    raise SystemExit(main())
