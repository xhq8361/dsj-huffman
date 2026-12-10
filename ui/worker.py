
"""文件压缩与解压的后台工作线程。"""

from collections import Counter
from pathlib import Path
from time import perf_counter_ns

from PySide6.QtCore import QThread, Signal

from main import read_text, check_output

from huffman import (
    build_tree,
    build_codes,
    encode,
    decode,
)

from codfile import (
    CodFormatError,
    calculate_crc32,
    verify_crc32,
    write_cod,
    read_cod,
)


class CodecWorker(QThread):
    """在后台线程执行文件压缩或解压任务。"""

    log = Signal(str)
    succeeded = Signal(dict)
    failed = Signal(str)

    def __init__(
        self,
        source: Path,
        target: Path,
        is_encode: bool,
        queue_type: str = "heap",
    ) -> None:
        """初始化任务参数。"""
        super().__init__()

        self.source = source
        self.target = target
        self.is_encode = is_encode
        self.queue_type = queue_type

    def run(self) -> None:
        """执行后台任务，通过信号返回结果或异常。"""
        try:
            if self.is_encode:
                result = self._compress()
            else:
                result = self._decompress()

            self.succeeded.emit(result)

        except Exception as error:
            self.failed.emit(str(error))

    def _compress(self) -> dict[str, int | float | str]:
        """执行哈夫曼压缩并返回实际统计结果。"""
        start = perf_counter_ns()

        check_output(
            self.source,
            self.target,
            ".cod",
        )

        self.log.emit("[INFO] 正在读取原始文件……")

        data = read_text(self.source)

        original_size = len(data)

        self.log.emit(
            f"[INFO] 原始文件大小：{original_size:,} 字节"
        )

        self.log.emit("[INFO] 正在统计符号频率……")

        freqs = Counter(data)

        self.log.emit(
            f"[INFO] 不同符号数量：{len(freqs)}"
        )

        self.log.emit(
            f"[INFO] 正在构建哈夫曼树：{self.queue_type}"
        )

        tree_start = perf_counter_ns()

        root = build_tree(
            freqs,
            self.queue_type,
        )

        tree_ms = (
            perf_counter_ns() - tree_start
        ) / 1_000_000

        self.log.emit(
            f"[INFO] 建树耗时：{tree_ms:.3f} ms"
        )

        self.log.emit("[INFO] 正在生成哈夫曼编码表……")

        codes = build_codes(root)

        self.log.emit("[INFO] 正在编码并打包二进制位流……")

        payload, padding = encode(
            data,
            codes,
        )

        self.log.emit("[INFO] 正在计算 CRC32 校验值……")

        crc = calculate_crc32(data)

        self.log.emit("[INFO] 正在写入 COD 压缩文件……")

        write_cod(
            self.target,
            freqs,
            crc,
            payload,
            padding,
        )

        compressed_size = self.target.stat().st_size

        elapsed_ms = (
            perf_counter_ns() - start
        ) / 1_000_000

        valid_bits = len(payload) * 8 - padding

        saving = (
            (1 - compressed_size / original_size) * 100
            if original_size
            else 0.0
        )

        average_length = (
            valid_bits / original_size
            if original_size
            else 0.0
        )

        self.log.emit(
            f"[INFO] 元数据大小：{17 + 5 * len(freqs)} 字节"
        )

        self.log.emit(
            f"[INFO] 编码数据大小：{len(payload)} 字节"
        )

        self.log.emit(
            f"[INFO] 有效编码位数：{valid_bits}"
        )

        self.log.emit(
            f"[INFO] 平均码长：{average_length:.3f} bit/符号"
        )

        self.log.emit(
            f"[INFO] 补齐位数：{padding}"
        )

        self.log.emit(
            f"[INFO] CRC32：{crc:08X}"
        )

        if compressed_size >= original_size:
            self.log.emit(
                "[WARN] 文件头开销或数据分布导致压缩后未缩小"
            )

        return {
            "original_size": original_size,
            "compressed_size": compressed_size,
            "saving": saving,
            "elapsed_ms": elapsed_ms,
            "symbol_count": len(freqs),
            "average_length": average_length,
            "crc": f"{crc:08X}",
            "output": str(self.target),
        }

    def _decompress(self) -> dict[str, int | float | str]:
        """执行哈夫曼解压，校验通过后返回统计结果。"""
        start = perf_counter_ns()

        if self.source.suffix.lower() != ".cod":
            raise CodFormatError(
                "不是本程序的压缩文件"
            )

        check_output(
            self.source,
            self.target,
            ".txt",
        )

        self.log.emit("[INFO] 正在解析 COD 文件头……")

        cod = read_cod(self.source)

        compressed_size = self.source.stat().st_size

        self.log.emit(
            f"[INFO] 压缩文件大小：{compressed_size:,} 字节"
        )

        self.log.emit(
            f"[INFO] 不同符号数量：{len(cod.freqs)}"
        )

        self.log.emit("[INFO] 正在重建哈夫曼树……")

        root = build_tree(cod.freqs)

        self.log.emit("[INFO] 正在译码二进制位流……")

        data = decode(
            cod.payload,
            root,
            cod.original_length,
            cod.padding,
        )

        self.log.emit("[INFO] 正在验证 CRC32……")

        verify_crc32(data, cod.crc)

        self.log.emit("[INFO] CRC32 校验通过")

        if Counter(data) != cod.freqs:
            raise CodFormatError(
                "译码结果与频率表不一致"
            )

        self.log.emit("[INFO] 字符频率表校验通过")

        data.decode("utf-8")

        self.log.emit("[INFO] 正在写入还原文件……")

        # 独占创建模式用于保护已经存在的文件。
        with self.target.open("xb") as file:
            file.write(data)

        elapsed_ms = (
            perf_counter_ns() - start
        ) / 1_000_000

        return {
            "compressed_size": compressed_size,
            "restored_size": len(data),
            "elapsed_ms": elapsed_ms,
            "integrity": "通过",
            "crc": f"{cod.crc:08X}",
            "output": str(self.target),
        }
