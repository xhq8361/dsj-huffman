"""新版性能实验页面：真实后台任务、图表与导出。"""
import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox
from services.benchmark_service import ALL_QUEUE_TYPES, SYMBOL_SIZES, load_benchmark_csv
from ui.benchmark_page import BenchmarkPage


@pytest.fixture
def page(qapp, wait_until, monkeypatch):
    errors = []
    def error(*args, **kwargs):
        errors.append(str(args[2]))
        return QMessageBox.StandardButton.Ok
    for name in ('warning', 'critical'):
        monkeypatch.setattr(QMessageBox, name, error)
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: QMessageBox.StandardButton.Ok)
    widget = BenchmarkPage()
    try:
        yield widget, errors
    finally:
        wait_until(lambda: not widget.is_busy(), timeout_ms=15000)
        widget.close()
        widget.deleteLater()
        qapp.processEvents()


def choose(combo, value):
    index = combo.findData(value)
    assert index >= 0
    combo.setCurrentIndex(index)


@pytest.mark.parametrize('mode', ['file', 'multi'])
@pytest.mark.parametrize('plan,tree_type', [('all','pointer'), ('all','array'), ('trees','pointer'), ('legacy','array')])
def test_extended_live(page, wait_until, tmp_path, mode, plan, tree_type):
    widget, errors = page
    source = tmp_path / 'demo.txt'
    source.write_bytes(b'AAAAABBCD')
    choose(widget.mode_combo, mode)
    choose(widget.plan_combo, plan)
    choose(widget.tree_combo, tree_type)
    widget.file_edit.setText(str(source))
    widget.repeat_spin.setValue(2)
    widget._start_benchmark()
    assert widget.is_busy()
    assert not widget.plan_combo.isEnabled() and not widget.tree_combo.isEnabled()
    wait_until(lambda: not widget.is_busy(), timeout_ms=15000)
    assert not errors
    expected = ({('heap','pointer'), ('heap','array')} if plan == 'trees' else
                {(q,tree_type) for q in (ALL_QUEUE_TYPES if plan == 'all' else ('heap','list','linked'))})
    sizes = (4,) if mode == 'file' else SYMBOL_SIZES
    assert {(r.symbol_count,r.queue_type,r.tree_type) for r in widget.results} == {(n,q,t) for n in sizes for q,t in expected}
    assert widget.table.rowCount() == len(sizes)*len(expected)
    assert widget.stat_labels['total'].text() == f'{len(sizes)*len(expected)*2:,}'
    assert widget.stat_labels['integrity'].text() == '通过'
    assert widget.progress_bar.value() == 100
    assert widget.plan_combo.isEnabled()
    assert widget.tree_combo.isEnabled() == (plan != 'trees')
    for metric in ('mean_ms','median_ms','min_ms','max_ms'):
        choose(widget.metric_combo, metric)
        choose(widget.chart_combo,'line')
        chart = widget.chart_view.chart()
        assert len(chart.series()) == len(expected)
        for series in chart.series():
            key = next(k for k in expected if widget._series_name(k) == series.name())
            rows = sorted((r for r in widget.results if (r.queue_type,r.tree_type)==key), key=lambda r:r.symbol_count)
            assert [(p.x(),p.y()) for p in series.points()] == [(r.symbol_count,getattr(r,metric)) for r in rows]
        choose(widget.chart_combo,'bar')
        for size in sizes:
            choose(widget.size_combo,size)
            bars = widget.chart_view.chart().series()[0].barSets()
            assert len(bars) == len(expected)
            for bar in bars:
                row = next(r for r in widget.results if r.symbol_count==size and widget._series_name((r.queue_type,r.tree_type))==bar.label())
                assert bar.at(0) == pytest.approx(getattr(row,metric))


def test_extended_csv_export(page, wait_until, tmp_path, monkeypatch):
    widget, errors = page
    choose(widget.plan_combo,'trees')
    widget.repeat_spin.setValue(1)
    widget._start_benchmark()
    wait_until(lambda: not widget.is_busy(), timeout_ms=15000)
    target = tmp_path / 'trees.csv'
    monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:(str(target),'CSV 文件 (*.csv)'))
    widget._export_csv()
    assert not errors
    assert load_benchmark_csv(target, allow_extended=True) == widget.results
