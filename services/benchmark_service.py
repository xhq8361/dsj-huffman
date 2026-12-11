
"""公共哈夫曼树构建性能实验服务。"""

import csv
import math
import random

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, fields
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

from huffman import build_tree
from services.file_service import read_text


# ==================== 实验配置 ====================

QUEUE_TYPES = ("heap", "list", "linked")

QUEUE_NAMES = {
    "heap": "二叉最小堆",
    "list": "无序顺序表",
    "linked": "有序单链表",
}

SYMBOL_SIZES = (8, 16, 32, 64, 128, 256)

RANDOM_SEED = 42
TOTAL_FREQUENCY = 32768

ProgressCallback = Callable[[int], None]
MessageCallback = Callable[[str], None]


# ==================== 实验数据结构 ====================


@dataclass(frozen=True)
class BenchmarkResult:
    """保存单种队列在指定规模下的实验结果。"""

    symbol_count: int
    queue_type: str
    repeat: int
    mean_ms: float
    median_ms: float
    min_ms: float
    max_ms: float


CSV_FIELDS = [
    field.name for field in fields(BenchmarkResult)
]


# ==================== 实验数据生成 ====================


def generate_frequencies(
    size: int,
    rng: random.Random,
    total: int = TOTAL_FREQUENCY,
) -> dict[int, int]:
    """生成符号数量可控、总频率固定的频率表。"""

    if not 1 <= size <= 256:
        raise ValueError("符号数量必须在 1～256 之间")

    if total < size:
        raise ValueError("总频率不能小于符号数量")

    counts = [1] * size

    for _ in range(total - size):
        counts[rng.randrange(size)] += 1

    return dict(enumerate(counts))


def generate_datasets(
    sizes: tuple[int, ...] = SYMBOL_SIZES,
    seed: int = RANDOM_SEED,
) -> list[dict[int, int]]:
    """生成多规模控制变量实验数据。"""

    rng = random.Random(seed)

    return [
        generate_frequencies(size, rng)
        for size in sizes
    ]


# ==================== 核心性能实验 ====================


def run_benchmark(
    datasets: list[dict[int, int]],
    repeat: int = 100,
    progress: ProgressCallback | None = None,
    message: MessageCallback | None = None,
) -> list[BenchmarkResult]:
    """比较三种优先队列的哈夫曼树构建性能。"""

    if repeat <= 0:
        raise ValueError("实验重复次数必须为正整数")

    if not datasets:
        raise ValueError("没有可用的实验数据")

    results: list[BenchmarkResult] = []

    total_tasks = len(datasets) * len(QUEUE_TYPES) * repeat

    completed = 0
    last_progress = -1

    for freqs in datasets:

        size = len(freqs)

        if message is not None:
            message(f"正在测试 {size} 种符号……")

        reference = build_tree(freqs, "heap")

        # 预热并验证三种队列实现的一致性。
        for name in QUEUE_TYPES:

            root = build_tree(freqs, name)

            if root != reference:
                raise RuntimeError(
                    f"{name} 构建的哈夫曼树不一致"
                )

        samples: dict[str, list[float]] = {
            name: [] for name in QUEUE_TYPES
        }

        # 正式计时实验。
        for index in range(repeat):

            offset = index % len(QUEUE_TYPES)

            order = (
                QUEUE_TYPES[offset:]
                + QUEUE_TYPES[:offset]
            )

            for name in order:

                start = perf_counter_ns()

                root = build_tree(freqs, name)

                elapsed = perf_counter_ns() - start

                samples[name].append(
                    elapsed / 1_000_000
                )

                completed += 1

            percent = completed * 100 // total_tasks

            if percent != last_progress:

                if progress is not None:
                    progress(percent)

                last_progress = percent

        for name in QUEUE_TYPES:

            times = samples[name]

            results.append(
                BenchmarkResult(
                    symbol_count=size,
                    queue_type=name,
                    repeat=repeat,
                    mean_ms=mean(times),
                    median_ms=median(times),
                    min_ms=min(times),
                    max_ms=max(times),
                )
            )

    return results


def benchmark_file(
    source: Path,
    repeat: int = 100,
    progress: ProgressCallback | None = None,
    message: MessageCallback | None = None,
    *,
    allow_empty: bool = False,
) -> list[BenchmarkResult]:
    """使用指定 TXT 文件执行性能实验。"""

    if repeat <= 0:
        raise ValueError("实验重复次数必须为正整数")

    data = read_text(Path(source))

    if not data and not allow_empty:
        raise ValueError(
            "空文件没有实际建树过程，"
            "请选择非空文本文件"
        )

    freqs = dict(Counter(data))

    return run_benchmark(
        datasets=[freqs],
        repeat=repeat,
        progress=progress,
        message=message,
    )


def benchmark_multi(
    repeat: int = 100,
    progress: ProgressCallback | None = None,
    message: MessageCallback | None = None,
) -> list[BenchmarkResult]:
    """执行六种符号规模的控制变量实验。"""

    if repeat <= 0:
        raise ValueError("实验重复次数必须为正整数")

    return run_benchmark(
        datasets=generate_datasets(),
        repeat=repeat,
        progress=progress,
        message=message,
    )


# ==================== 数据合法性检查 ====================


def validate_result(
    result: BenchmarkResult,
) -> None:
    """检查单条实验记录是否合法。"""

    if not 1 <= result.symbol_count <= 256:
        raise ValueError("符号数量非法")

    if result.queue_type not in QUEUE_TYPES:
        raise ValueError("未知的优先队列类型")

    if result.repeat <= 0:
        raise ValueError("重复次数非法")

    values = (
        result.mean_ms,
        result.median_ms,
        result.min_ms,
        result.max_ms,
    )

    if any(
        not math.isfinite(value) or value < 0
        for value in values
    ):
        raise ValueError(
            "耗时数据必须为有限非负数"
        )

    if not (
        result.min_ms
        <= result.mean_ms
        <= result.max_ms
    ):
        raise ValueError("平均耗时超出合法范围")

    if not (
        result.min_ms
        <= result.median_ms
        <= result.max_ms
    ):
        raise ValueError("中位数耗时超出合法范围")


def validate_results(
    results: list[BenchmarkResult],
) -> None:
    """验证实验记录是否完整且不存在重复。"""

    if not results:
        raise ValueError("没有有效实验数据")

    seen: set[tuple[int, str]] = set()

    groups: dict[int, list[BenchmarkResult]] = {}

    for result in results:

        validate_result(result)

        key = (
            result.symbol_count,
            result.queue_type,
        )

        if key in seen:
            raise ValueError(
                f"包含重复实验记录：{key}"
            )

        seen.add(key)

        groups.setdefault(
            result.symbol_count, []
        ).append(result)

    for size, group in groups.items():

        if {
            row.queue_type for row in group
        } != set(QUEUE_TYPES):
            raise ValueError(
                f"{size} 种符号缺少完整的队列数据"
            )

        if len({
            row.repeat for row in group
        }) != 1:
            raise ValueError(
                f"{size} 种符号的重复次数不一致"
            )


# ==================== CSV 导入 ====================


def load_benchmark_csv(
    source: Path,
) -> list[BenchmarkResult]:
    """读取并验证历史实验数据。"""

    source = Path(source)

    results: list[BenchmarkResult] = []

    with source.open(
        "r",
        newline="",
        encoding="utf-8-sig",
    ) as file:

        reader = csv.DictReader(file)

        if not set(CSV_FIELDS).issubset(
            reader.fieldnames or []
        ):
            raise ValueError(
                "CSV 文件字段不符合实验格式"
            )

        for line_number, row in enumerate(
            reader, start=2
        ):

            try:

                result = BenchmarkResult(
                    symbol_count=int(row["symbol_count"]),
                    queue_type=row["queue_type"].strip(),
                    repeat=int(row["repeat"]),
                    mean_ms=float(row["mean_ms"]),
                    median_ms=float(row["median_ms"]),
                    min_ms=float(row["min_ms"]),
                    max_ms=float(row["max_ms"]),
                )

                validate_result(result)

            except (
                ValueError,
                TypeError,
                AttributeError,
                KeyError,
            ) as error:

                raise ValueError(
                    f"CSV 第 {line_number} 行：{error}"
                ) from error

            results.append(result)

    validate_results(results)

    return results


# ==================== CSV 导出 ====================


def save_benchmark_csv(
    target: Path,
    results: list[BenchmarkResult],
) -> None:
    """保存实验数据，不覆盖已有文件。"""

    target = Path(target)

    validate_results(results)

    with target.open(
        "x",
        newline="",
        encoding="utf-8-sig",
    ) as file:

        writer = csv.writer(file)

        writer.writerow(CSV_FIELDS)

        for result in results:

            writer.writerow([
                result.symbol_count,
                result.queue_type,
                result.repeat,
                result.mean_ms,
                result.median_ms,
                result.min_ms,
                result.max_ms,
            ])
