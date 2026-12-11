
"""文件压缩与解压的后台工作线程。"""

from pathlib import Path

from PySide6.QtCore import QThread, Signal

from services.codec_service import (
    compress_file,
    decompress_file,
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
        tree_type: str = "pointer",
    ) -> None:

        super().__init__()

        self.source = source

        self.target = target

        self.is_encode = is_encode

        self.queue_type = queue_type
        self.tree_type = tree_type

    def run(self) -> None:
        """调用公共业务服务并返回任务结果。"""

        try:

            if self.is_encode:

                result = compress_file(
                    source=self.source,
                    target=self.target,
                    queue_type=self.queue_type,
                    tree_type=self.tree_type,
                    log=self.log.emit,
                )

            else:

                result = decompress_file(
                    source=self.source,
                    target=self.target,
                    queue_type=self.queue_type,
                    tree_type=self.tree_type,
                    log=self.log.emit,
                )

            self.succeeded.emit(result)

        except Exception as error:

            self.failed.emit(str(error))
