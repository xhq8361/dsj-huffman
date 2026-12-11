"""树存储选择、真实后台调用、绘图游标和页面联动测试。"""
from pathlib import Path
from collections import Counter

import pytest
from PySide6.QtWidgets import QMessageBox

from array_tree import build_array_tree
from services.tree_service import QUEUE_TYPES, TREE_TYPES
from services.codec_service import compress_file
from ui import worker, analysis_page, tree_page
from ui.tree_options import ArrayNodeView

ROUTES = ('encode', 'decode', 'analysis', 'tree')


@pytest.fixture
def no_dialogs(monkeypatch):
    errors = []
    def error(parent, title, message, *args, **kwargs):
        errors.append(str(message))
        return QMessageBox.StandardButton.Ok
    monkeypatch.setattr(QMessageBox, 'warning', error)
    monkeypatch.setattr(QMessageBox, 'critical', error)
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **kw: QMessageBox.StandardButton.Ok)
    yield
    assert not errors, errors


@pytest.mark.parametrize('route', ROUTES)
def test_tree_options(main_window, route):
    combo = main_window.page_routes[route].tree_combo
    assert tuple(combo.itemData(i) for i in range(combo.count())) == TREE_TYPES
    assert combo.currentData() == 'pointer'


@pytest.mark.parametrize('route', ROUTES)
@pytest.mark.parametrize('tree_type', TREE_TYPES)
def test_tree_navigation(main_window, tmp_path, no_dialogs, route, tree_type):
    source = tmp_path / 'demo.txt'
    source.write_bytes(b'AAAAABBCD')
    cod = tmp_path / 'demo.cod'
    compress_file(source, cod)
    sender = main_window.page_routes['analysis']
    sender.navigate_with_tree_requested.emit(route, str(cod if route == 'decode' else source), 'static', tree_type)
    page = main_window.page_routes[route]
    assert main_window.pages.currentWidget() is page
    assert page.tree_combo.currentData() == tree_type
    assert page.queue_combo.currentData() == 'static'
    # 旧的三参数接口仍然默认链式树。
    sender.navigate_requested.emit(route, str(cod if route == 'decode' else source), 'heap')
    assert page.tree_combo.currentData() == 'pointer'


@pytest.mark.parametrize('route', ROUTES)
@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
def test_array_selection_reaches_algorithm(main_window, tmp_path, wait_until, monkeypatch, no_dialogs, route, queue_type):
    data = b'AAAAABBCD'
    source = tmp_path / 'demo.txt'
    source.write_bytes(data)
    reference = tmp_path / 'reference.cod'
    compress_file(source, reference)
    target = tmp_path / ('new.cod' if route == 'encode' else 'restored.txt')
    main_window._navigate_with_file(route, str(reference if route == 'decode' else source), queue_type, 'array')
    page = main_window.page_routes[route]
    calls = []
    if route in ('encode', 'decode'):
        name = 'compress_file' if route == 'encode' else 'decompress_file'
        original = getattr(worker, name)
        def spy(*args, **kwargs):
            calls.append((kwargs['queue_type'], kwargs['tree_type']))
            return original(*args, **kwargs)
        monkeypatch.setattr(worker, name, spy)
        page.output_edit.setText(str(target))
    elif route == 'analysis':
        original = analysis_page.analyze_file
        def spy(*args, **kwargs):
            calls.append((args[1], kwargs['tree_type']))
            return original(*args, **kwargs)
        monkeypatch.setattr(analysis_page, 'analyze_file', spy)
    else:
        original = tree_page.build_array_tree
        def spy(*args, **kwargs):
            calls.append((args[1], 'array'))
            return original(*args, **kwargs)
        monkeypatch.setattr(tree_page, 'build_array_tree', spy)
    assert page.run_button.isEnabled()
    page.run_button.click()
    assert not page.tree_combo.isEnabled()
    wait_until(lambda: not page.is_busy(), timeout_ms=15000)
    assert calls == [(queue_type, 'array')]
    assert page.tree_combo.isEnabled()
    if route == 'encode':
        assert target.read_bytes() == reference.read_bytes()
        page.quick_codec_button.click()
        destination = 'decode'
    elif route == 'decode':
        assert target.read_bytes() == data
        page.quick_codec_button.click()
        destination = 'encode'
    elif route == 'analysis':
        assert page.result.tree_type == 'array'
        assert page.result.encoded_bits == 15
        page.open_tree_button.click()
        destination = 'tree'
    else:
        assert page.array_tree == build_array_tree(Counter(data), queue_type)
        assert isinstance(page.root, ArrayNodeView)
        assert page.root.tree is page.array_tree
        assert len(page.node_items) == 7
        assert page.stat_labels['wpl'].text() == '15'
        page.open_analysis_button.click()
        destination = 'analysis'
    dest = main_window.page_routes[destination]
    assert main_window.pages.currentWidget() is dest
    assert dest.tree_combo.currentData() == 'array'
    assert dest.queue_combo.currentData() == queue_type


@pytest.mark.parametrize('data', (b'', b'A' * 9))
def test_array_tree_empty_single(main_window, tmp_path, wait_until, no_dialogs, data):
    source = tmp_path / 'demo.txt'
    source.write_bytes(data)
    page = main_window.page_routes['tree']
    main_window._navigate_with_file('tree', str(source), 'static', 'array')
    page.run_button.click()
    wait_until(lambda: not page.is_busy())
    assert page.array_tree == build_array_tree(Counter(data), 'static')
    assert len(page.node_items) == (1 if data else 0)
    assert (page.root is None) == (not data)
    page.tree_combo.setCurrentIndex(page.tree_combo.findData('pointer'))
    assert page.array_tree is None
    assert page.root is None
    assert not page.node_items
