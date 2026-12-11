"""四个功能页面的七种队列选项、后台调用及页面联动测试。"""
from pathlib import Path
from collections import Counter

import pytest
from PySide6.QtWidgets import QMessageBox

from services.tree_service import QUEUE_TYPES
from services.codec_service import compress_file
from huffman import build_tree
from ui import worker, analysis_page, tree_page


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


@pytest.mark.parametrize('route', ('encode', 'decode', 'analysis', 'tree'))
def test_seven_queue_options(main_window, route):
    combo = main_window.page_routes[route].queue_combo
    assert combo.count() == 7
    assert tuple(combo.itemData(i) for i in range(combo.count())) == QUEUE_TYPES
    assert combo.currentData() == 'heap'


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
def test_queue_navigation(main_window, tmp_path, queue_type, no_dialogs):
    source = tmp_path / 'demo.txt'
    source.write_bytes(b'AAAAABBCD')
    cod = tmp_path / 'demo.cod'
    compress_file(source, cod)
    for route in ('encode', 'decode', 'analysis', 'tree'):
        path = cod if route == 'decode' else source
        main_window._navigate_with_file(route, str(path), queue_type)
        page = main_window.page_routes[route]
        assert main_window.pages.currentWidget() is page
        assert page.queue_combo.currentData() == queue_type
        assert Path(page.input_edit.text()) == path


@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
@pytest.mark.parametrize('route', ('encode', 'decode', 'analysis', 'tree'))
def test_selected_queue_reaches_algorithm(main_window, tmp_path, wait_until, monkeypatch, no_dialogs, route, queue_type):
    data = b'AAAAABBCD'
    source = tmp_path / 'demo.txt'
    source.write_bytes(data)
    reference = tmp_path / 'reference.cod'
    compress_file(source, reference)
    target = tmp_path / ('new.cod' if route == 'encode' else 'restored.txt')
    page = main_window.page_routes[route]
    main_window._navigate_with_file(route, str(reference if route == 'decode' else source), queue_type)
    calls = []
    if route in ('encode', 'decode'):
        name = 'compress_file' if route == 'encode' else 'decompress_file'
        original = getattr(worker, name)
        def spy(*args, **kwargs):
            calls.append(kwargs['queue_type'])
            return original(*args, **kwargs)
        monkeypatch.setattr(worker, name, spy)
        page.output_edit.setText(str(target))
    else:
        module = analysis_page if route == 'analysis' else tree_page
        name = 'analyze_file' if route == 'analysis' else 'build_tree'
        original = getattr(module, name)
        def spy(*args, **kwargs):
            calls.append(kwargs.get('queue_type', args[1] if len(args) > 1 else None))
            return original(*args, **kwargs)
        monkeypatch.setattr(module, name, spy)
    assert page.run_button.isEnabled()
    page.run_button.click()
    wait_until(lambda: not page.is_busy(), timeout_ms=15000)
    assert calls == [queue_type]
    assert page.queue_combo.isEnabled()
    if route == 'encode':
        assert target.read_bytes() == reference.read_bytes()
    elif route == 'decode':
        assert target.read_bytes() == data
    elif route == 'analysis':
        assert page.result is not None
        assert page.result.queue_type == queue_type
    else:
        assert page.root == build_tree(Counter(data))
