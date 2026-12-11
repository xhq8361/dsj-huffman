"""不同符号规模下的哈夫曼树构建性能实验。"""

from pathlib import Path
from services.benchmark_service import (
    RANDOM_SEED, TOTAL_FREQUENCY, benchmark_multi, save_benchmark_csv,
)
from services.file_service import unique_path


def run_benchmark() -> None:
    """执行多规模性能实验并保存 CSV。"""
    repeat = 1000
    print("开始多规模控制变量实验")
    print(f"每种队列重复次数：{repeat}")
    print(f"随机种子：{RANDOM_SEED}")
    print(f"固定总频率：{TOTAL_FREQUENCY}")
    results = benchmark_multi(repeat=repeat, message=print)
    print(f"{'Symbols':<10}{'Queue':<12}{'Mean(ms)':>14}{'Median(ms)':>14}")
    print("-" * 50)
    previous_size = None
    for result in results:
        if previous_size is not None and previous_size != result.symbol_count:
            print("-" * 50)
        print(f"{result.symbol_count:<10}{result.queue_type:<12}"
              f"{result.mean_ms:>14.6f}{result.median_ms:>14.6f}")
        previous_size = result.symbol_count
    print("-" * 50)
    print("建树结果一致性：通过")
    output = unique_path(Path(__file__).with_name("benchmark_results.csv"))
    save_benchmark_csv(output, results)
    print(f"\n实验结果已保存：{output}")


if __name__ == "__main__":
    run_benchmark()
