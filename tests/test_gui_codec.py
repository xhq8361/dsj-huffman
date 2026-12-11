
"""文件压缩、解压及文件安全 GUI 自动化测试。"""

from pathlib import Path

import pytest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from services.codec_service import compress_file
from ui import codec_page


QUEUE_TYPES = ("heap", "list", "linked")

TEST_DATA = (
    "Huffman Studio 哈夫曼编码测试\n" * 100
).encode("utf-8")


# ==================== 公共测试工具 ====================


@pytest.fixture
def messages(monkeypatch):
    """拦截消息弹窗，避免自动化测试被阻塞。"""

    records = []

    def make_handler(level):

        def handler(parent, title, message, *args, **kwargs):

            records.append(
                (level, str(title), str(message))
            )

            return QMessageBox.StandardButton.Ok

        return handler

    for level in (
        "information",
        "warning",
        "critical",
    ):

        monkeypatch.setattr(
            QMessageBox,
            level,
            make_handler(level),
        )

    return records


def select_page(main_window, index):
    """切换至指定编解码页面。"""

    main_window.navigation.setCurrentRow(index)

    return main_window.pages.widget(index)


def configure_page(page, source, target):
    """填写输入文件和输出文件路径。"""

    page.input_edit.setText(str(source))
    page.output_edit.setText(str(target))


def click_run(page):
    """模拟用户点击运行按钮。"""

    assert page.run_button.isEnabled()

    QTest.mouseClick(
        page.run_button,
        Qt.MouseButton.LeftButton,
    )


def wait_finished(page, wait_until):
    """等待后台任务完成。"""

    wait_until(
        lambda: not page.is_busy(),
        timeout_ms=15000,
    )


def create_cod(tmp_path):
    """生成测试使用的合法 COD 文件。"""

    source = tmp_path / "source.txt"
    target = tmp_path / "source.cod"

    source.write_bytes(TEST_DATA)

    compress_file(source, target)

    return target


def choose_conflict(monkeypatch, choice):
    """模拟用户选择文件冲突处理按钮。"""

    def fake_exec(dialog):

        buttons = dialog.buttons()

        if choice == "overwrite":
            expected = "覆盖"

        elif choice == "rename":
            expected = "重命名"

        else:
            expected = "取消"

        for button in buttons:

            if expected in button.text():

                button.click()

                return dialog.result()

        pytest.fail(
            f"未找到文件冲突按钮：{expected}"
        )

    monkeypatch.setattr(
        QMessageBox,
        "exec",
        fake_exec,
    )


# ==================== 初始界面状态 ====================


@pytest.mark.parametrize("index", [0, 1])
def test_codec_initial_state(
    main_window,
    index,
):
    """验证未选择文件时禁止执行任务。"""

    page = select_page(main_window, index)

    assert not page.is_busy()
    assert not page.input_edit.text()
    assert not page.output_edit.text()
    assert not page.run_button.isEnabled()


@pytest.mark.parametrize("index", [0, 1])
def test_codec_ready_state(
    main_window,
    tmp_path,
    index,
):
    """验证填写文件路径后能够执行任务。"""

    page = select_page(main_window, index)

    if index == 0:

        source = tmp_path / "source.txt"
        target = tmp_path / "source.cod"

        source.write_bytes(TEST_DATA)

    else:

        source = create_cod(tmp_path)
        target = tmp_path / "restored.txt"

    configure_page(page, source, target)

    assert page.run_button.isEnabled()


# ==================== 真实编解码往返 ====================


@pytest.mark.parametrize(
    "queue_type",
    QUEUE_TYPES,
)
def test_gui_codec_roundtrip(
    main_window,
    tmp_path,
    wait_until,
    messages,
    queue_type,
):
    """验证三种队列的完整 GUI 编解码流程。"""

    source = tmp_path / "source.txt"
    compressed = tmp_path / "source.cod"
    restored = tmp_path / "restored.txt"

    source.write_bytes(TEST_DATA)

    # 压缩页面。
    encode_page = select_page(main_window, 0)

    configure_page(
        encode_page,
        source,
        compressed,
    )

    index = encode_page.queue_combo.findData(
        queue_type
    )

    assert index >= 0

    encode_page.queue_combo.setCurrentIndex(index)

    click_run(encode_page)

    wait_finished(
        encode_page,
        wait_until,
    )

    assert compressed.is_file()

    assert encode_page.progress_bar.value() == 100

    assert main_window.navigation.isEnabled()

    # 解压页面。
    decode_page = select_page(main_window, 1)

    configure_page(
        decode_page,
        compressed,
        restored,
    )

    click_run(decode_page)

    wait_finished(
        decode_page,
        wait_until,
    )

    assert restored.is_file()

    assert restored.read_bytes() == TEST_DATA

    assert decode_page.progress_bar.value() == 100

    assert not any(
        level == "critical"
        for level, _, _ in messages
    )


# ==================== 文件覆盖操作 ====================


def test_gui_overwrite_file(
    main_window,
    tmp_path,
    wait_until,
    messages,
    monkeypatch,
):
    """验证用户确认后可以覆盖已有文件。"""

    source = tmp_path / "source.txt"
    target = tmp_path / "source.cod"

    source.write_bytes(TEST_DATA)

    original = b"OLD FILE CONTENT"

    target.write_bytes(original)

    choose_conflict(
        monkeypatch,
        "overwrite",
    )

    page = select_page(main_window, 0)

    configure_page(page, source, target)

    click_run(page)

    wait_finished(page, wait_until)

    assert target.is_file()

    assert target.read_bytes() != original

    assert target.read_bytes().startswith(b"HUF1")


def test_gui_auto_rename(
    main_window,
    tmp_path,
    wait_until,
    messages,
    monkeypatch,
):
    """验证自动重命名不会破坏已有文件。"""

    source = tmp_path / "source.txt"
    target = tmp_path / "source.cod"

    source.write_bytes(TEST_DATA)

    target.write_bytes(b"PROTECTED FILE")

    choose_conflict(
        monkeypatch,
        "rename",
    )

    page = select_page(main_window, 0)

    configure_page(page, source, target)

    click_run(page)

    wait_finished(page, wait_until)

    assert target.read_bytes() == b"PROTECTED FILE"

    created = [
        path
        for path in tmp_path.glob("*.cod")
        if path != target
    ]

    assert len(created) == 1

    assert created[0].read_bytes().startswith(
        b"HUF1"
    )


def test_gui_cancel_overwrite(
    main_window,
    tmp_path,
    messages,
    monkeypatch,
):
    """验证取消操作不会启动任务或修改文件。"""

    source = tmp_path / "source.txt"
    target = tmp_path / "source.cod"

    source.write_bytes(TEST_DATA)

    target.write_bytes(b"PROTECTED FILE")

    choose_conflict(
        monkeypatch,
        "cancel",
    )

    page = select_page(main_window, 0)

    configure_page(page, source, target)

    click_run(page)

    assert not page.is_busy()

    assert target.read_bytes() == b"PROTECTED FILE"

    assert len(list(tmp_path.glob("*.cod"))) == 1

    assert main_window.navigation.isEnabled()


# ==================== 异常处理 ====================


def test_gui_invalid_cod(
    main_window,
    tmp_path,
    wait_until,
    messages,
):
    """验证损坏的 COD 文件能够被安全拒绝。"""

    source = tmp_path / "broken.cod"
    target = tmp_path / "restored.txt"

    source.write_bytes(b"INVALID COD FILE")

    page = select_page(main_window, 1)

    configure_page(page, source, target)

    click_run(page)

    wait_finished(page, wait_until)

    assert not target.exists()

    assert not page.is_busy()

    assert page.run_button.isEnabled()

    assert main_window.navigation.isEnabled()

    assert any(
        level == "critical"
        for level, _, _ in messages
    )


def test_gui_failed_decode_protects_target(
    main_window,
    tmp_path,
    wait_until,
    messages,
    monkeypatch,
):
    """验证解压失败不会破坏原有目标文件。"""

    source = tmp_path / "broken.cod"
    target = tmp_path / "protected.txt"

    source.write_bytes(b"INVALID COD FILE")

    target.write_bytes(b"IMPORTANT DOCUMENT")

    choose_conflict(
        monkeypatch,
        "overwrite",
    )

    page = select_page(main_window, 1)

    configure_page(page, source, target)

    click_run(page)

    wait_finished(page, wait_until)

    assert (
        target.read_bytes()
        == b"IMPORTANT DOCUMENT"
    )

    assert not page.is_busy()

    assert not list(
        tmp_path.glob(".huffman-*")
    )


def test_gui_failed_encode_protects_target(
    main_window,
    tmp_path,
    wait_until,
    messages,
    monkeypatch,
):
    """验证非法 UTF-8 文件不会破坏已有 COD。"""

    source = tmp_path / "invalid.txt"
    target = tmp_path / "protected.cod"

    # 非法 UTF-8 数据。
    source.write_bytes(b"\xff\xfe\xff")

    target.write_bytes(b"IMPORTANT FILE")

    choose_conflict(
        monkeypatch,
        "overwrite",
    )

    page = select_page(main_window, 0)

    configure_page(page, source, target)

    click_run(page)

    wait_finished(page, wait_until)

    assert (
        target.read_bytes()
        == b"IMPORTANT FILE"
    )

    assert not page.is_busy()

    assert not list(
        tmp_path.glob(".huffman-*")
    )


# ==================== 后台线程状态 ====================


def test_gui_codec_busy_state(
    main_window,
    tmp_path,
    wait_until,
    messages,
):
    """验证真实任务执行期间的控件锁定及恢复。"""

    source = tmp_path / "source.txt"
    target = tmp_path / "source.cod"

    source.write_bytes(TEST_DATA)

    page = select_page(main_window, 0)

    configure_page(page, source, target)

    states = []

    def record_state(busy):

        states.append({
            "busy": busy,
            "navigation_enabled":
                main_window.navigation.isEnabled(),
            "run_enabled":
                page.run_button.isEnabled(),
        })

    page.busy_changed.connect(record_state)

    try:

        click_run(page)

        wait_finished(page, wait_until)

        assert target.is_file()

        assert [
            state["busy"]
            for state in states
        ] == [True, False]

        assert not states[0]["navigation_enabled"]

        assert not states[0]["run_enabled"]

        assert states[-1]["navigation_enabled"]

        assert states[-1]["run_enabled"]

        assert not page.is_busy()

        assert page.progress_bar.value() == 100

    finally:

        page.busy_changed.disconnect(record_state)
