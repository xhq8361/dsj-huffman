
"""哈夫曼文件压缩与解压缩系统的命令行入口。"""

import argparse
from collections import Counter
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

from codfile import (
    MAX_UINT32,
    CodFormatError,
    calculate_crc32,
    verify_crc32,
    write_cod,
    read_cod,
)

from huffman import (
    build_tree,
    build_codes,
    encode,
    decode,
)


QUEUE_TYPES = ("heap", "list", "linked")


def read_text(path: Path) -> bytes:
    """读取 UTF-8 文本的原始字节，非法文本引发 ValueError。"""

    if path.suffix.lower() != ".txt":
        raise ValueError("输入文件必须为 .txt 文本文件")

    if path.stat().st_size > MAX_UINT32:
        raise ValueError("原始文件大小超出 HUF1 格式限制")

    data = path.read_bytes()

    # 只验证文本编码，不重新编码，以保留原始换行符和字节内容。
    data.decode("utf-8")

    return data


def check_output(
    source: Path,
    target: Path,
    suffix: str,
) -> None:
    """检查输出路径，防止覆盖输入文件或已有文件。"""

    if target.suffix.lower() != suffix:
        raise ValueError(f"输出文件后缀必须为 {suffix}")

    if source.resolve() == target.resolve():
        raise ValueError("输入文件和输出文件不能相同")

    if target.exists():
        raise FileExistsError(f"输出文件已存在：{target}")

    if not target.parent.is_dir():
        raise ValueError("输出文件所在目录不存在")


def compress_file(
    source: Path,
    target: Path,
    queue_type: str = "heap",
) -> None:
    """压缩 UTF-8 文本并输出统计信息，失败时引发异常。"""

    start = perf_counter_ns()

    check_output(source, target, ".cod")

    data = read_text(source)
    freqs = Counter(data)

    tree_start = perf_counter_ns()

    root = build_tree(freqs, queue_type)

    tree_ms = (perf_counter_ns() - tree_start) / 1_000_000

    codes = build_codes(root)
    payload, padding = encode(data, codes)

    crc = calculate_crc32(data)

    write_cod(
        target,
        freqs,
        crc,
        payload,
        padding,
    )

    elapsed_ms = (perf_counter_ns() - start) / 1_000_000

    original_size = len(data)
    compressed_size = target.stat().st_size
    valid_bits = len(payload) * 8 - padding

    print("\n========== 压缩完成 ==========")
    print(f"输入文件：{source}")
    print(f"输出文件：{target}")
    print(f"读取 {original_size} 字节，统计 {len(freqs)} 种符号")
    print(f"建树耗时 {tree_ms:.3f} ms（{queue_type}）")

    if original_size > 0:
        ratio = compressed_size / original_size * 100
        saving = 100 - ratio
        average_length = valid_bits / original_size

        print(
            f"输出 {compressed_size} 字节，"
            f"压缩率 {ratio:.2f}%，"
            f"平均码长 {average_length:.2f} bit/符号"
        )

        print(f"空间节省率：{saving:.2f}%")

        if compressed_size >= original_size:
            print("提示：文件头开销或数据分布导致压缩后未缩小")
    else:
        print(f"输出 {compressed_size} 字节")
        print("压缩率：不适用（原始文件为空）")

    print(f"元数据大小：{17 + 5 * len(freqs)} 字节")
    print(f"编码数据大小：{len(payload)} 字节")
    print(f"有效编码位数：{valid_bits}")
    print(f"补齐位数：{padding}")
    print(f"CRC32：{crc:08X}")
    print(f"总耗时：{elapsed_ms:.3f} ms")
    print("==============================")


def decompress_file(
    source: Path,
    target: Path,
) -> None:
    """解压 COD 文件，完成全部校验后才写入原始数据。"""

    start = perf_counter_ns()

    if source.suffix.lower() != ".cod":
        raise CodFormatError("不是本程序的压缩文件")

    check_output(source, target, ".txt")

    cod = read_cod(source)

    root = build_tree(cod.freqs)

    data = decode(
        cod.payload,
        root,
        cod.original_length,
        cod.padding,
    )

    # 在写入文件之前完成校验，防止输出损坏的数据。
    verify_crc32(data, cod.crc)

    if Counter(data) != cod.freqs:
        raise CodFormatError("译码结果与频率表不一致")

    data.decode("utf-8")

    # 独占创建模式可以进一步防止意外覆盖已有文件。
    with target.open("xb") as file:
        file.write(data)

    elapsed_ms = (perf_counter_ns() - start) / 1_000_000

    print("\n========== 解压完成 ==========")
    print(f"输入文件：{source}")
    print(f"输出文件：{target}")
    print(f"压缩文件大小：{source.stat().st_size} 字节")
    print(f"还原文件大小：{len(data)} 字节")
    print(f"CRC32：{cod.crc:08X}")
    print("完整性校验：通过")
    print(f"总耗时：{elapsed_ms:.3f} ms")
    print("==============================")


def benchmark(
    source: Path,
    repeat: int = 100,
) -> None:
    """比较三种优先队列的建树耗时，非法次数引发 ValueError。"""

    if repeat <= 0:
        raise ValueError("实验重复次数必须为正整数")

    data = read_text(source)
    freqs = Counter(data)

    results: dict[str, list[float]] = {
        name: [] for name in QUEUE_TYPES
    }

    reference = build_tree(freqs, "heap")

    # 预热并验证三种实现具有相同的建树结果。
    for name in QUEUE_TYPES:
        root = build_tree(freqs, name)

        if root != reference:
            raise RuntimeError("不同优先队列构建的树不一致")

    for i in range(repeat):
        # 轮换测试顺序，减小固定执行顺序对实验的影响。
        offset = i % len(QUEUE_TYPES)
        order = QUEUE_TYPES[offset:] + QUEUE_TYPES[:offset]

        for name in order:
            start = perf_counter_ns()
            root = build_tree(freqs, name)
            elapsed = perf_counter_ns() - start

            results[name].append(elapsed / 1_000_000)

    names = {
        "heap": "MinHeapQueue",
        "list": "UnsortedListQueue",
        "linked": "SortedLinkedQueue",
    }

    print("\n========== 优先队列性能实验 ==========")
    print(f"测试文件：{source}")
    print(f"原始数据：{len(data)} 字节")
    print(f"不同符号数量：{len(freqs)}")
    print(f"每种实现重复次数：{repeat}")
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

    for name in QUEUE_TYPES:
        times = results[name]

        print(
            f"{names[name]:<22}"
            f"{mean(times):>12.6f}"
            f"{median(times):>14.6f}"
            f"{min(times):>12.6f}"
            f"{max(times):>12.6f}"
        )

    print("-" * 72)

    fastest = min(
        QUEUE_TYPES,
        key=lambda name: mean(results[name]),
    )

    print(f"本次实验平均耗时最短：{names[fastest]}")
    print("======================================")


def create_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器并返回。"""

    parser = argparse.ArgumentParser(
        description="哈夫曼编码与译码器（HUF1）",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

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


def main(argv: list[str] | None = None) -> int:
    """执行命令行任务，成功返回 0，处理失败返回 2。"""

    parser = create_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "encode":
            target = args.output or args.input.with_suffix(".cod")

            compress_file(
                args.input,
                target,
                args.queue,
            )

        elif args.command == "decode":
            target = args.output or args.input.with_suffix(".txt")

            decompress_file(
                args.input,
                target,
            )

        elif args.command == "bench":
            benchmark(
                args.input,
                args.repeat,
            )

    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(2, f"错误：{error}\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
