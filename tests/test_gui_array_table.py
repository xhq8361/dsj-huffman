"""静态数组节点表及页面生命周期测试。"""
from collections import Counter

import pytest
from PySide6.QtWidgets import QAbstractItemView

from array_tree import build_array_tree
from services.tree_service import QUEUE_TYPES
from services.analysis_service import display_symbol
from services.codec_service import compress_file
from ui.array_table import ArrayTableDialog


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
@pytest.mark.parametrize('data', [b'', b'A'*9, b'AAAAABBCD', bytes(range(256))],
                         ids=['empty', 'single', 'demo', 'all_bytes'])
def test_table_matches_actual_array(main_window, queue_type, data):
    tree = build_array_tree(Counter(data), queue_type)
    dialog = ArrayTableDialog(tree, main_window)
    try:
        table = dialog.table
        assert table.rowCount() == len(tree.nodes)
        assert table.columnCount() == 6
        assert f'根节点下标：{tree.root}' in dialog.summary_label.text()
        assert table.editTriggers() == QAbstractItemView.EditTrigger.NoEditTriggers
        assert not table.isSortingEnabled()
        for i, node in enumerate(tree.nodes):
            expected = (str(i), display_symbol(node.symbol) if node.symbol is not None else '—',
                        str(node.freq), str(node.parent), str(node.left), str(node.right))
            assert tuple(table.item(i, c).text() for c in range(6)) == expected
            assert table.item(i, 0).toolTip() == ("根节点" if i == tree.root else "")
    finally:
        dialog.close()
        dialog.deleteLater()


@pytest.mark.parametrize('suffix', ['.txt', '.cod'])
def test_table_button_uses_current_result(main_window, tmp_path, wait_until, monkeypatch, suffix):
    source = tmp_path / 'demo.txt'
    source.write_bytes(b'AAAAABBCD')
    if suffix == '.cod':
        cod = source.with_suffix('.cod')
        compress_file(source, cod)
        source = cod
    page = main_window.page_routes['tree']
    main_window._navigate_with_file('tree', str(source), 'static', 'array')
    assert not page.array_table_button.isEnabled()
    page.run_button.click()
    assert not page.array_table_button.isEnabled()
    wait_until(lambda: not page.is_busy(), timeout_ms=15000)
    assert page.array_table_button.isEnabled()
    seen = []
    def inspect_dialog(dialog):
        seen.append(tuple(dialog.table.item(6, c).text() for c in range(6)))
        return 0
    monkeypatch.setattr(ArrayTableDialog, 'exec', inspect_dialog)
    page.array_table_button.click()
    assert seen == [('6', '—', '9', '-1', '5', '0')]
    page.tree_combo.setCurrentIndex(page.tree_combo.findData('pointer'))
    assert not page.array_table_button.isEnabled()
    page.run_button.click()
    wait_until(lambda: not page.is_busy(), timeout_ms=15000)
    assert not page.array_table_button.isEnabled()


@pytest.mark.parametrize('change', ['queue', 'file'])
def test_table_invalidated_on_input_change(main_window, tmp_path, wait_until, change):
    source = tmp_path / 'demo.txt'
    source.write_bytes(b'AAAAABBCD')
    page = main_window.page_routes['tree']
    main_window._navigate_with_file('tree', str(source), 'static', 'array')
    page.run_button.click()
    wait_until(lambda: not page.is_busy(), timeout_ms=15000)
    assert page.array_table_button.isEnabled()
    if change == 'queue':
        page.queue_combo.setCurrentIndex(page.queue_combo.findData('heap'))
    else:
        page.input_edit.setText(str(tmp_path / 'other.txt'))
    assert page.array_tree is None
    assert not page.array_table_button.isEnabled()


def test_empty_array_can_open_table(main_window, tmp_path, wait_until, monkeypatch):
    source = tmp_path / 'empty.txt'
    source.write_bytes(b'')
    page = main_window.page_routes['tree']
    main_window._navigate_with_file('tree', str(source), 'heap', 'array')
    page.run_button.click()
    wait_until(lambda: not page.is_busy(), timeout_ms=15000)
    assert page.root is None
    assert page.array_table_button.isEnabled()
    seen = []
    def inspect_dialog(dialog):
        seen.append(dialog.table.rowCount())
        return 0
    monkeypatch.setattr(ArrayTableDialog, 'exec', inspect_dialog)
    page.array_table_button.click()
    assert seen == [0]
