
"""生成 Huffman Studio 多尺寸 Windows ICO 图标。"""

import struct
from pathlib import Path

from PySide6.QtCore import (
    QByteArray, QBuffer, QIODevice,
    Qt, QRectF, QPointF,
)
from PySide6.QtGui import (
    QImage, QPainter, QColor, QPen,
)


ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

SIZES = (16, 24, 32, 48, 64, 128, 256)


def draw_icon(size):
    image = QImage(
        size,
        size,
        QImage.Format.Format_ARGB32,
    )

    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(
        QPainter.RenderHint.Antialiasing
    )

    painter.scale(size / 128, size / 128)

    # 深色圆角背景
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#111827"))
    painter.drawRoundedRect(
        QRectF(2, 2, 124, 124),
        25,
        25,
    )

    # 哈夫曼树分支
    edges = [
        (64, 30, 34, 65),
        (64, 30, 94, 65),
        (34, 65, 18, 98),
        (34, 65, 50, 98),
        (94, 65, 78, 98),
        (94, 65, 110, 98),
    ]

    pen = QPen(QColor("#60A5FA"))
    pen.setWidthF(5)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)

    painter.setPen(pen)

    for x1, y1, x2, y2 in edges:
        painter.drawLine(
            QPointF(x1, y1),
            QPointF(x2, y2),
        )

    # 内部节点与叶子节点
    nodes = [
        (64, 30, 11, "#60A5FA"),
        (34, 65, 9, "#60A5FA"),
        (94, 65, 9, "#60A5FA"),
        (18, 98, 7, "#2DD4BF"),
        (50, 98, 7, "#2DD4BF"),
        (78, 98, 7, "#2DD4BF"),
        (110, 98, 7, "#2DD4BF"),
    ]

    painter.setPen(Qt.PenStyle.NoPen)

    for x, y, radius, color in nodes:
        painter.setBrush(QColor(color))
        painter.drawEllipse(
            QPointF(x, y),
            radius,
            radius,
        )

    painter.end()

    return image


def image_to_png(image):
    data = QByteArray()
    buffer = QBuffer(data)

    buffer.open(
        QIODevice.OpenModeFlag.WriteOnly
    )

    success = image.save(buffer, "PNG")
    buffer.close()

    if not success:
        raise RuntimeError("PNG 编码失败")

    return bytes(data)


def generate_ico():
    ASSETS.mkdir(
        parents=True,
        exist_ok=True,
    )

    images = [
        (size, image_to_png(draw_icon(size)))
        for size in SIZES
    ]

    # ICO 文件头
    header = struct.pack(
        "<HHH",
        0,
        1,
        len(images),
    )

    offset = 6 + 16 * len(images)

    entries = []
    payloads = []

    for size, data in images:
        dimension = 0 if size == 256 else size

        entry = struct.pack(
            "<BBBBHHII",
            dimension,
            dimension,
            0,
            0,
            1,
            32,
            len(data),
            offset,
        )

        entries.append(entry)
        payloads.append(data)

        offset += len(data)

    output = ASSETS / "huffman.ico"

    output.write_bytes(
        header
        + b"".join(entries)
        + b"".join(payloads)
    )

    # 保存高清预览图
    preview = ASSETS / "huffman.png"

    if not draw_icon(256).save(str(preview)):
        raise RuntimeError("预览图保存失败")

    print(f"ICO: {output}")
    print(f"PNG: {preview}")
    print(f"图标尺寸: {SIZES}")
    print("图标生成完成")


if __name__ == "__main__":
    generate_ico()
