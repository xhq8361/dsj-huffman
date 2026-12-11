"""根据实验结果 CSV 生成性能图表。

队列实验读取 queue_benchmark.csv，树存储实验读取 tree_benchmark.csv，
分别生成平均耗时曲线、中位数曲线与指定规模的柱状对比图。
所有图都由数据重算，不依赖手工截图，便于实验重跑后复现。
"""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib import font_manager

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "v1.1.0"
FIGURE_DIR = DATA_DIR / "figures"

QUEUE_LABELS = {
    "heap": "二叉最小堆",
    "list": "无序顺序表",
    "linked": "有序单链表",
    "circular": "循环单链表",
    "doubly": "双向链表",
    "circular_doubly": "循环双链表",
    "static": "静态链表",
}

TREE_LABELS = {
    "pointer": "链式存储",
    "array": "静态数组存储",
}

# 中文字体按可用性依次尝试，缺字时回退到系统默认。
for candidate in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC"):
    if any(f.name == candidate for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.sans-serif"] = [candidate]
        break

plt.rcParams["axes.unicode_minus"] = False


def load_rows(path: Path) -> list[dict[str, str]]:
    """读取实验 CSV，兼容带 BOM 的表头。"""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def series(rows, group_key: str, metric: str) -> dict[str, dict[int, float]]:
    """按分组字段整理成 {组名: {符号数: 指标值}}。"""
    result: dict[str, dict[int, float]] = defaultdict(dict)

    for row in rows:
        result[row[group_key]][int(row["symbol_count"])] = float(row[metric])

    return result


def plot_curve(
    data: dict[str, dict[int, float]],
    title: str,
    output: Path,
    labels: dict[str, str],
) -> None:
    """绘制各结构耗时随符号规模变化的折线图。"""
    fig, axes = plt.subplots(figsize=(9, 5.2))

    for name, points in sorted(data.items()):
        sizes = sorted(points)
        values = [points[size] for size in sizes]
        axes.plot(sizes, values, marker="o", linewidth=1.8,
                  label=labels.get(name, name))

    axes.set_xscale("log", base=2)
    axes.set_yscale("log")
    sizes_all = sorted({size for points in data.values() for size in points})
    axes.set_xticks(sizes_all)
    axes.set_xticklabels([str(size) for size in sizes_all])
    axes.minorticks_off()
    axes.set_xlabel("符号数量")
    axes.set_ylabel("平均建树耗时（毫秒）")
    axes.set_title(title)
    axes.grid(True, which="both", linestyle="--", linewidth=0.6, alpha=0.6)
    axes.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(output, dpi=150)
    plt.close(fig)


def plot_bar(
    data: dict[str, dict[int, float]],
    size: int,
    title: str,
    output: Path,
    labels: dict[str, str],
) -> None:
    """绘制指定符号规模下各结构的耗时柱状对比图。"""
    names = [name for name in sorted(data) if size in data[name]]
    values = [data[name][size] for name in names]
    texts = [labels.get(name, name) for name in names]
    order = sorted(range(len(values)), key=lambda i: values[i])
    names = [names[i] for i in order]
    values = [values[i] for i in order]
    texts = [texts[i] for i in order]

    fig, axes = plt.subplots(figsize=(8.6, 5))
    bars = axes.bar(texts, values, color="#4c78a8")
    axes.set_ylabel("平均建树耗时（毫秒）")
    axes.set_title(title)
    axes.grid(True, axis="y", linestyle="--", linewidth=0.6, alpha=0.6)

    for bar, value in zip(bars, values):
        axes.text(bar.get_x() + bar.get_width() / 2, value,
                  f"{value:.4f}", ha="center", va="bottom", fontsize=8)

    axes.tick_params(axis="x", labelrotation=15)
    fig.tight_layout()
    fig.savefig(output, dpi=150)
    plt.close(fig)


def main() -> None:
    """生成队列与树存储两类实验的全部图表。"""
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)

    queue_rows = load_rows(DATA_DIR / "queue_benchmark.csv")
    tree_rows = load_rows(DATA_DIR / "tree_benchmark.csv")

    queue_mean = series(queue_rows, "queue_type", "mean_ms")
    queue_median = series(queue_rows, "queue_type", "median_ms")
    tree_mean = series(tree_rows, "tree_type", "mean_ms")
    tree_median = series(tree_rows, "tree_type", "median_ms")

    plot_curve(queue_mean, "七种优先队列平均建树耗时", FIGURE_DIR / "queue_mean.png", QUEUE_LABELS)
    plot_curve(queue_median, "七种优先队列中位数建树耗时", FIGURE_DIR / "queue_median.png", QUEUE_LABELS)
    plot_bar(queue_mean, 128, "128 个符号时七种队列耗时对比", FIGURE_DIR / "queue_128.png", QUEUE_LABELS)
    plot_bar(queue_mean, 256, "256 个符号时七种队列耗时对比", FIGURE_DIR / "queue_256.png", QUEUE_LABELS)

    plot_curve(tree_mean, "两种树存储方式平均建树耗时", FIGURE_DIR / "tree_mean.png", TREE_LABELS)
    plot_curve(tree_median, "两种树存储方式中位数建树耗时", FIGURE_DIR / "tree_median.png", TREE_LABELS)
    plot_bar(tree_mean, 128, "128 个符号时两种树存储耗时对比", FIGURE_DIR / "tree_128.png", TREE_LABELS)
    plot_bar(tree_mean, 256, "256 个符号时两种树存储耗时对比", FIGURE_DIR / "tree_256.png", TREE_LABELS)

    for path in sorted(FIGURE_DIR.glob("*.png")):
        print(f"已生成 {path.name}")


if __name__ == "__main__":
    main()
