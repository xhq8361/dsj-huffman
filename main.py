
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
    ALL_QUEUE_TYPES,
    benchmark_file,
    save_benchmark_csv,
)


from services.tree_service import TREE_TYPES


# ==================== 文件压缩 ====================


def compress_file(
    source: Path,
    target: Path,
    queue_type: str = "heap",
    *,
    tree_type: str = "pointer",
) -> None:
    """调用公共压缩服务并显示统计结果。"""

    result = compress_service(
        source,
        target,
        queue_type,
        tree_type=tree_type,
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

    print(f"树存储方式：{tree_type}")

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
    *,
    queue_type: str = "heap",
    tree_type: str = "pointer",
) -> None:
    """调用公共解压服务并显示统计结果。"""

    result = decompress_service(
        source,
        target,
        queue_type=queue_type,
        tree_type=tree_type,
    )

    print("\n========== 解压完成 ==========")
    print(f"优先队列：{queue_type}")
    print(f"树存储方式：{tree_type}")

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
    *,
    queue_type: str = "legacy",
    tree_type: str = "pointer",
    csv_path: Path | None = None,
) -> None:
    """调用公共实验服务并打印统计结果。"""

    if queue_type == "legacy":
        queues = QUEUE_TYPES
    elif queue_type == "all":
        queues = ALL_QUEUE_TYPES
    elif queue_type == "heap":
        queues = ("heap",)
    else:
        raise ValueError(f"未知的优先队列类型：{queue_type}")

    results = benchmark_file(
        source,
        repeat,
        allow_empty=True,
        queue_types=queues,
        tree_type=tree_type,
    )

    names = {
        "heap": "MinHeapQueue",
        "list": "UnsortedListQueue",
        "linked": "SortedLinkedQueue",
        "circular": "CircularSinglyLinkedQueue",
        "doubly": "DoublyLinkedQueue",
        "circular_doubly": "CircularDoublyLinkedQueue",
        "static": "StaticLinkedQueue",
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

    print(f"树存储方式：{tree_type}")
    print("计时范围：仅哈夫曼树构建")

    print("建树结果一致性：通过")

    print()

    print(
        f"{'Queue':<32}"
        f"{'Mean(ms)':>12}"
        f"{'Median(ms)':>14}"
        f"{'Min(ms)':>12}"
        f"{'Max(ms)':>12}"
    )

    print("-" * 82)

    for result in results:

        print(
            f"{names[result.queue_type]:<32}"
            f"{result.mean_ms:>12.6f}"
            f"{result.median_ms:>14.6f}"
            f"{result.min_ms:>12.6f}"
            f"{result.max_ms:>12.6f}"
        )

    print("-" * 82)

    if csv_path is not None:
        save_benchmark_csv(csv_path, results)
        print(f"CSV 已保存：{csv_path}")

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
        choices=ALL_QUEUE_TYPES,
        default="heap",
        help="优先队列类型，默认 heap",
    )

    encode_parser.add_argument(
        "--tree", choices=TREE_TYPES, default="pointer",
        help="树存储方式，pointer 为链式，array 为静态数组",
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

    decode_parser.add_argument(
        "--queue", choices=ALL_QUEUE_TYPES, default="heap",
        help="优先队列类型，默认 heap",
    )
    decode_parser.add_argument(
        "--tree", choices=TREE_TYPES, default="pointer",
        help="树存储方式，默认 pointer",
    )

    # 性能实验命令。
    bench_parser = subparsers.add_parser(
        "bench",
        help="对比优先队列建树性能",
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

    bench_parser.add_argument(
        "--queue", choices=("legacy", "all", "heap"),
        default="legacy", help="默认 legacy（原三种队列），all 为全部七种，heap 为单独最小堆",
    )
    bench_parser.add_argument(
        "--tree", choices=TREE_TYPES, default="pointer",
        help="树存储方式，默认 pointer",
    )
    bench_parser.add_argument(
        "--csv", type=Path,
        help="导出 CSV（仅 legacy、all、heap；不覆盖已有文件）",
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
                tree_type=args.tree,
            )

        elif args.command == "decode":

            target = (
                args.output
                or args.input.with_suffix(".txt")
            )

            decompress_file(
                args.input,
                target,
                queue_type=args.queue,
                tree_type=args.tree,
            )

        elif args.command == "bench":

            benchmark(
                args.input,
                args.repeat,
                queue_type=args.queue,
                tree_type=args.tree,
                csv_path=args.csv,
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
