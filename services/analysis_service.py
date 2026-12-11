
"""哈夫曼编码分析业务服务。"""

from dataclasses import dataclass
from math import log2
from pathlib import Path
from time import perf_counter_ns

from services.tree_service import build_selected_tree, selected_codes
from services.file_service import read_frequencies


@dataclass(frozen=True)
class SymbolInfo:
    """单个字节符号的编码分析结果。"""

    symbol: int
    frequency: int
    probability: float
    code: str
    length: int


@dataclass(frozen=True)
class AnalysisResult:
    """一次完整的哈夫曼编码分析结果。"""

    source: str
    total: int
    symbol_count: int
    entropy: float
    average_length: float
    efficiency: float
    weighted_path_length: int
    encoded_bits: int
    tree_ms: float
    rows: tuple[SymbolInfo, ...]
    queue_type: str = "heap"
    tree_type: str = "pointer"


def display_symbol(symbol: int) -> str:
    """将字节符号转换为可读形式。"""

    special = {
        0: "NUL",
        9: "TAB",
        10: "LF（换行）",
        13: "CR（回车）",
        32: "SPACE（空格）",
    }

    if symbol in special:
        return special[symbol]

    if 33 <= symbol <= 126:
        return chr(symbol)

    return f"0x{symbol:02X}"


def analyze_file(
    source: Path,
    queue_type: str = "heap",
    *,
    tree_type: str = "pointer",
) -> AnalysisResult:
    """读取频率表并计算哈夫曼编码统计指标。"""

    source = Path(source)

    freqs = read_frequencies(source)

    total = sum(freqs.values())

    start = perf_counter_ns()

    root = build_selected_tree(freqs, queue_type, tree_type)

    tree_ms = (
        perf_counter_ns() - start
    ) / 1_000_000

    codes = selected_codes(root)

    rows: list[SymbolInfo] = []

    entropy = 0.0
    encoded_bits = 0

    for symbol, frequency in freqs.items():

        probability = frequency / total

        code = codes[symbol]

        length = len(code)

        entropy -= probability * log2(
            probability
        )

        encoded_bits += frequency * length

        rows.append(
            SymbolInfo(
                symbol=symbol,
                frequency=frequency,
                probability=probability,
                code=code,
                length=length,
            )
        )

    average_length = (
        encoded_bits / total
        if total
        else 0.0
    )

    efficiency = (
        entropy / average_length * 100
        if average_length
        else 0.0
    )

    # 单符号树的 WPL 为 0，
    # 但实际编码使用一位 0。
    weighted_path_length = (
        encoded_bits
        if len(freqs) > 1
        else 0
    )

    rows.sort(
        key=lambda row: (
            -row.frequency,
            row.symbol,
        )
    )

    return AnalysisResult(
        source=str(source),
        total=total,
        symbol_count=len(freqs),
        entropy=entropy,
        average_length=average_length,
        efficiency=efficiency,
        weighted_path_length=weighted_path_length,
        encoded_bits=encoded_bits,
        tree_ms=tree_ms,
        rows=tuple(rows),
        queue_type=queue_type,
        tree_type=tree_type,
    )
