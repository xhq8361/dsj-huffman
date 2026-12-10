
"""不同符号规模下的哈夫曼树构建性能实验。"""

import csv
import random
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

from huffman import build_tree


def run_benchmark() -> None:
    """执行控制变量实验并将实际结果保存为 CSV。"""

    sizes = (8, 16, 32, 64, 128, 256)
    queue_types = ("heap", "list", "linked")
    repeat = 1000

    rng = random.Random(42)
    rows: list[list[int | str | float]] = []

    print(
        f"{'Symbols':<10}"
        f"{'Queue':<12}"
        f"{'Mean(ms)':>14}"
        f"{'Median(ms)':>14}"
    )

    print("-" * 50)

    for size in sizes:
        # 固定总频率，避免原始数据规模影响实验结果。
        counts = [1] * size

        for _ in range(32768 - size):
            counts[rng.randrange(size)] += 1

        freqs = dict(enumerate(counts))

        reference = build_tree(freqs, "heap")

        results: dict[str, list[float]] = {
            name: [] for name in queue_types
        }

        # 验证所有数据结构的建树结果一致，并完成预热。
        for name in queue_types:
            assert build_tree(freqs, name) == reference

        for i in range(repeat):
            offset = i % len(queue_types)
            order = (
                queue_types[offset:]
                + queue_types[:offset]
            )

            for name in order:
                start = perf_counter_ns()

                root = build_tree(freqs, name)

                elapsed = perf_counter_ns() - start

                results[name].append(
                    elapsed / 1_000_000
                )

        for name in queue_types:
            times = results[name]

            rows.append([
                size,
                name,
                repeat,
                mean(times),
                median(times),
                min(times),
                max(times),
            ])

            print(
                f"{size:<10}"
                f"{name:<12}"
                f"{mean(times):>14.6f}"
                f"{median(times):>14.6f}"
            )

        print("-" * 50)

    output = Path(__file__).with_name(
        "benchmark_results.csv"
    )

    with output.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "symbol_count",
            "queue_type",
            "repeat",
            "mean_ms",
            "median_ms",
            "min_ms",
            "max_ms",
        ])

        writer.writerows(rows)

    print(f"\n实验结果已保存：{output}")


if __name__ == "__main__":
    run_benchmark()
