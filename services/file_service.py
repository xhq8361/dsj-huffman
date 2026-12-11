
"""公共文件操作与频率统计服务。"""

import os

from collections import Counter
from pathlib import Path

from codfile import MAX_UINT32, read_cod


def read_frequencies(
    source: Path,
) -> dict[int, int]:
    """读取 TXT 或 COD 文件的字节频率表。"""

    source = Path(source)

    if not source.is_file():
        raise FileNotFoundError(
            f"文件不存在：{source}"
        )

    suffix = source.suffix.lower()

    if suffix == ".txt":
        return dict(
            Counter(read_text(source))
        )

    if suffix == ".cod":
        return dict(
            read_cod(source).freqs
        )

    raise ValueError(
        "仅支持 TXT 和 COD 文件"
    )


def path_exists(path: Path) -> bool:
    """检查路径是否存在，包括失效的符号链接。"""

    return os.path.lexists(path)


def unique_path(path: Path) -> Path:
    """生成不与已有文件冲突的新路径。"""

    if not path_exists(path):
        return path

    index = 1

    while True:

        candidate = path.with_name(
            f"{path.stem} ({index}){path.suffix}"
        )

        if not path_exists(candidate):
            return candidate

        index += 1


def same_file(
    source: Path,
    target: Path,
) -> bool:
    """判断两个路径是否指向同一个文件。"""

    if source.resolve() == target.resolve():
        return True

    if target.exists():
        return source.samefile(target)

    return False


def publish_file(
    temporary: Path,
    target: Path,
    overwrite: bool = False,
) -> None:
    """安全发布已经生成的临时文件。"""

    if not temporary.is_file():

        raise FileNotFoundError(
            "后台任务未生成有效的输出文件"
        )

    if overwrite:

        os.replace(temporary, target)

    elif os.name == "nt":

        os.rename(temporary, target)

    else:

        os.link(temporary, target)

        temporary.unlink()


def format_size(size: int) -> str:
    """将字节数转换为易于阅读的文件大小。"""

    if size >= 1024 ** 3:
        return f"{size / 1024 ** 3:.2f} GiB"

    if size >= 1024 ** 2:
        return f"{size / 1024 ** 2:.2f} MiB"

    if size >= 1024:
        return f"{size / 1024:.2f} KiB"

    return f"{size} B"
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
    """检查输出路径，禁止覆盖输入文件或已有文件。"""

    if target.suffix.lower() != suffix:
        raise ValueError(
            f"输出文件后缀必须为 {suffix}"
        )

    if same_file(source, target):
        raise ValueError(
            "输入文件和输出文件不能相同"
        )

    if path_exists(target):
        raise FileExistsError(
            f"输出文件已存在：{target}"
        )

    if not target.parent.is_dir():
        raise ValueError(
            "输出文件所在目录不存在"
        )
