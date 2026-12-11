"""历史 CSV 的真实界面导入、显示及错误保护。"""
import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox
from services.benchmark_service import save_benchmark_csv, load_benchmark_csv
from ui.benchmark_page import BenchmarkPage
from test_benchmark_csv_history import PLANS, rows_for

@pytest.fixture
def history_page(qapp, monkeypatch):
    errors = []
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: errors.append(str(a[2])))
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: QMessageBox.StandardButton.Ok)
    widget = BenchmarkPage()
    yield widget, errors
    widget.close()
    widget.deleteLater()
    qapp.processEvents()


def open_csv(widget, monkeypatch, path):
    monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *a, **k: (str(path), 'CSV'))
    widget._import_csv()


@pytest.mark.parametrize('plan', PLANS)
def test_history_display(history_page, monkeypatch, tmp_path, plan):
    widget, errors = history_page
    rows = rows_for(plan)
    path = tmp_path / 'history.csv'
    save_benchmark_csv(path, rows)
    open_csv(widget, monkeypatch, path)
    assert not errors
    assert widget.results == rows
    assert widget.table.rowCount() == len(rows)
    assert widget.stat_labels['integrity'].text() == '未复验'
    assert '历史 CSV' in widget.source_label.text()
    assert widget.stat_labels['total'].text() == f'{len(rows)*10:,}'
    assert len(widget.chart_view.chart().series()) == len(plan)
    widget.chart_combo.setCurrentIndex(widget.chart_combo.findData('bar'))
    assert len(widget.chart_view.chart().series()[0].barSets()) == len(plan)
    target = tmp_path / 'export.csv'
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *a, **k: (str(target), 'CSV'))
    widget._export_csv()
    assert load_benchmark_csv(target, allow_extended=True) == rows


@pytest.mark.parametrize('bad', [b'bad,header\n1,2\n', b'\xff\xfe\xff'])
def test_history_bad_preserves_results(history_page, monkeypatch, tmp_path, bad):
    widget, errors = history_page
    rows = rows_for(PLANS[4])
    path = tmp_path / 'valid.csv'
    save_benchmark_csv(path, rows)
    open_csv(widget, monkeypatch, path)
    assert not errors
    invalid = tmp_path / 'bad.csv'
    invalid.write_bytes(bad)
    open_csv(widget, monkeypatch, invalid)
    assert errors
    assert widget.results == rows
    assert widget.table.rowCount() == len(rows)
    assert widget.stat_labels['integrity'].text() == '未复验'


def test_history_cancel(history_page, monkeypatch, tmp_path):
    widget, errors = history_page
    path = tmp_path / 'valid.csv'
    rows = rows_for(PLANS[0])
    save_benchmark_csv(path, rows)
    open_csv(widget, monkeypatch, path)
    open_csv(widget, monkeypatch, '')
    assert not errors
    assert widget.results == rows
