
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

from services.tree_service import (
    QUEUE_TYPES as ALL_QUEUE_TYPES, TREE_TYPES, build_selected_tree, selected_codes,
)
from services.file_service import read_text


# ==================== 实验配置 ====================

QUEUE_TYPES = ("heap", "list", "linked")

QUEUE_NAMES = {
    "heap": "二叉最小堆",
    "list": "无序顺序表",
    "linked": "有序单链表",
}

ALL_QUEUE_NAMES = {
    **QUEUE_NAMES,
    "circular": "有序循环单链表",
    "doubly": "有序双向链表",
    "circular_doubly": "有序循环双链表",
    "static": "有序静态链表",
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
    tree_type: str = "pointer"


CSV_FIELDS = [
    field.name for field in fields(BenchmarkResult) if field.name != "tree_type"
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
    *,
    queue_types: tuple[str, ...] = QUEUE_TYPES,
    tree_type: str = "pointer",
) -> list[BenchmarkResult]:
    """比较指定优先队列的哈夫曼树构建性能。"""

    if repeat <= 0:
        raise ValueError("实验重复次数必须为正整数")

    if not datasets:
        raise ValueError("没有可用的实验数据")

    if tree_type not in TREE_TYPES:
        raise ValueError("未知的哈夫曼树存储类型")
    queue_types = tuple(queue_types)
    if len(set(queue_types)) != len(queue_types) or set(queue_types) not in (set(QUEUE_TYPES), set(ALL_QUEUE_TYPES), {"heap"}):
        raise ValueError("非法的优先队列实验组合")

    results: list[BenchmarkResult] = []

    total_tasks = len(datasets) * len(queue_types) * repeat

    completed = 0
    last_progress = -1

    for freqs in datasets:

        size = len(freqs)

        if message is not None:
            message(f"正在测试 {size} 种符号……")

        reference = build_selected_tree(freqs, "heap", tree_type)
        expected_codes = selected_codes(build_selected_tree(freqs, "heap", "pointer"))

        # 预热并验证所选队列实现的一致性。
        for name in queue_types:

            root = build_selected_tree(freqs, name, tree_type)

            if root != reference or selected_codes(root) != expected_codes:
                raise RuntimeError(
                    f"{name} 构建的哈夫曼树不一致"
                )

        samples: dict[str, list[float]] = {
            name: [] for name in queue_types
        }

        # 正式计时实验。
        for index in range(repeat):

            offset = index % len(queue_types)

            order = (
                queue_types[offset:]
                + queue_types[:offset]
            )

            for name in order:

                start = perf_counter_ns()

                root = build_selected_tree(freqs, name, tree_type)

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

        for name in queue_types:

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
                    tree_type=tree_type,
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
    queue_types: tuple[str, ...] = QUEUE_TYPES,
    tree_type: str = "pointer",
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
        queue_types=queue_types,
        tree_type=tree_type,
    )


def benchmark_multi(
    repeat: int = 100,
    progress: ProgressCallback | None = None,
    message: MessageCallback | None = None,
    *,
    queue_types: tuple[str, ...] = QUEUE_TYPES,
    tree_type: str = "pointer",
) -> list[BenchmarkResult]:
    """执行六种符号规模的控制变量实验。"""

    if repeat <= 0:
        raise ValueError("实验重复次数必须为正整数")

    return run_benchmark(
        datasets=generate_datasets(),
        repeat=repeat,
        progress=progress,
        message=message,
        queue_types=queue_types,
        tree_type=tree_type,
    )


def benchmark_tree_comparison(
    repeat: int = 100,
    progress: ProgressCallback | None = None,
    message: MessageCallback | None = None,
    *,
    source: Path | None = None,
) -> list[BenchmarkResult]:
    """固定最小堆，使用相同频率表交替计时两种树存储方式。"""
    if repeat <= 0:
        raise ValueError("实验重复次数必须为正整数")
    if source is None:
        datasets = generate_datasets()
    else:
        data = read_text(Path(source))
        if not data:
            raise ValueError("空文件没有实际建树过程，请选择非空文本文件")
        datasets = [dict(Counter(data))]

    results = []
    total = len(datasets) * len(TREE_TYPES) * repeat
    completed = 0
    last_progress = -1
    for freqs in datasets:
        if message is not None:
            message(f"正在比较 {len(freqs)} 种符号的树存储方式……")
        reference = selected_codes(build_selected_tree(freqs, "heap", "pointer"))
        for tree_type in TREE_TYPES:
            if selected_codes(build_selected_tree(freqs, "heap", tree_type)) != reference:
                raise RuntimeError(f"{tree_type} 哈夫曼编码不一致")
        samples = {tree_type: [] for tree_type in TREE_TYPES}
        for index in range(repeat):
            offset = index % len(TREE_TYPES)
            for tree_type in TREE_TYPES[offset:] + TREE_TYPES[:offset]:
                start = perf_counter_ns()
                root = build_selected_tree(freqs, "heap", tree_type)
                elapsed = perf_counter_ns() - start
                samples[tree_type].append(elapsed / 1_000_000)
                # 将树的释放移出计时区间。
                del root
                completed += 1
            percent = completed * 100 // total
            if progress is not None and percent != last_progress:
                progress(percent)
            last_progress = percent
        for tree_type in TREE_TYPES:
            times = samples[tree_type]
            results.append(BenchmarkResult(
                len(freqs), "heap", repeat, mean(times), median(times),
                min(times), max(times), tree_type,
            ))
    return results


# ==================== 数据合法性检查 ====================


def validate_result(
    result: BenchmarkResult,
) -> None:
    """检查单条实验记录是否合法。"""

    if not 1 <= result.symbol_count <= 256:
        raise ValueError("符号数量非法")

    if result.tree_type not in TREE_TYPES:
        raise ValueError("未知的哈夫曼树存储类型")

    if result.queue_type not in ALL_QUEUE_TYPES:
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

    seen: set[tuple[int, str, str]] = set()

    groups: dict[tuple[int, str], list[BenchmarkResult]] = {}

    for result in results:

        validate_result(result)

        key = (
            result.symbol_count,
            result.queue_type,
            result.tree_type,
        )

        if key in seen:
            raise ValueError(
                f"包含重复实验记录：{key}"
            )

        seen.add(key)

        groups.setdefault(
            (result.symbol_count, result.tree_type), []
        ).append(result)

    # 同一文件应描述同一实验方案，避免曲线跨缺失规模连线。
    by_size: dict[int, list[BenchmarkResult]] = {}
    for result in results:
        by_size.setdefault(result.symbol_count, []).append(result)

    expected = None
    for size, rows in by_size.items():
        keys = {(row.queue_type, row.tree_type) for row in rows}
        if expected is None:
            expected = keys
        elif keys != expected:
            raise ValueError("不同符号规模的实验组合不一致")
        if len({row.tree_type for row in rows}) > 1:
            if keys != {("heap", "pointer"), ("heap", "array")}:
                raise ValueError("两种树存储对比必须固定使用最小堆")
            if len({row.repeat for row in rows}) != 1:
                raise ValueError(f"{size} 种符号的树存储实验重复次数不一致")

    for (size, tree_type), group in groups.items():

        if {
            row.queue_type for row in group
        } not in (set(QUEUE_TYPES), set(ALL_QUEUE_TYPES), {"heap"}):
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
    *,
    allow_extended: bool = False,
) -> list[BenchmarkResult]:
    """读取并验证历史实验数据；新版格式需调用方明确启用。"""

    source = Path(source)

    results: list[BenchmarkResult] = []

    with source.open(
        "r",
        newline="",
        encoding="utf-8-sig",
    ) as file:

        reader = csv.DictReader(file, strict=True)

        headers = reader.fieldnames or []
        if (len(headers) != len(set(headers))
            or set(headers) not in (set(CSV_FIELDS), set(CSV_FIELDS) | {"tree_type"})):
            raise ValueError(
                "CSV 文件字段不符合实验格式"
            )

        extended = "tree_type" in (reader.fieldnames or [])
        if extended and not allow_extended:
            raise ValueError("新版实验 CSV 需要支持树存储类型的界面，请使用新版导入接口")

        for line_number, row in enumerate(
            reader, start=2
        ):

            try:

                if None in row or any(value is None for value in row.values()):
                    raise ValueError("字段数量与表头不一致")

                result = BenchmarkResult(
                    symbol_count=int(row["symbol_count"]),
                    queue_type=row["queue_type"].strip(),
                    repeat=int(row["repeat"]),
                    mean_ms=float(row["mean_ms"]),
                    median_ms=float(row["median_ms"]),
                    min_ms=float(row["min_ms"]),
                    max_ms=float(row["max_ms"]),
                    tree_type=row["tree_type"].strip() if "tree_type" in row else "pointer",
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
    if not extended:
        for size in {r.symbol_count for r in results}:
            if {r.queue_type for r in results if r.symbol_count == size} != set(QUEUE_TYPES):
                raise ValueError("旧版 CSV 缺少完整的三队列数据")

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

        extended = any(r.tree_type != "pointer" or r.queue_type not in QUEUE_TYPES for r in results) or any(
            {r.queue_type for r in results if r.symbol_count == size} != set(QUEUE_TYPES)
            for size in {r.symbol_count for r in results}
        )
        writer.writerow(CSV_FIELDS + (["tree_type"] if extended else []))

        for result in results:

            writer.writerow([
                result.symbol_count,
                result.queue_type,
                result.repeat,
                result.mean_ms,
                result.median_ms,
                result.min_ms,
                result.max_ms,
            ] + ([result.tree_type] if extended else []))
