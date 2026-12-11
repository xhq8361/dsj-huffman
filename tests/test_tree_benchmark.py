"""两种树存储方式的真实性能实验测试。"""
import pytest
from services import benchmark_service as service


@pytest.mark.parametrize('mode', ['multi', 'file'])
def test_tree_comparison(mode, tmp_path):
    source = tmp_path / 'demo.txt'
    source.write_bytes(b'AAAAABBCD')
    progress = []
    rows = service.benchmark_tree_comparison(
        repeat=2, progress=progress.append,
        source=source if mode == 'file' else None,
    )
    sizes = (4,) if mode == 'file' else service.SYMBOL_SIZES
    assert len(rows) == len(sizes) * 2
    assert {(r.symbol_count, r.queue_type, r.tree_type) for r in rows} == {
        (n, 'heap', t) for n in sizes for t in ('pointer', 'array')
    }
    assert all(r.repeat == 2 for r in rows)
    assert progress == sorted(set(progress)) and progress[-1] == 100
    service.validate_results(rows)
    target = tmp_path / 'trees.csv'
    service.save_benchmark_csv(target, rows)
    assert service.load_benchmark_csv(target, allow_extended=True) == rows


def test_tree_comparison_rotates_and_uses_same_frequencies(monkeypatch, tmp_path):
    original = service.build_selected_tree
    calls = []
    def build(freqs, queue_type, tree_type):
        calls.append((dict(freqs), queue_type, tree_type))
        return original(freqs, queue_type, tree_type)
    monkeypatch.setattr(service, 'build_selected_tree', build)
    source = tmp_path / 'demo.txt'
    source.write_bytes(b'AAAAABBCD')
    service.benchmark_tree_comparison(repeat=3, source=source)
    assert all(f == {65:5, 66:2, 67:1, 68:1} and q == 'heap' for f, q, _ in calls)
    assert [t for _, _, t in calls[3:]] == ['pointer', 'array', 'array', 'pointer', 'pointer', 'array']


@pytest.mark.parametrize('repeat', [0, -1])
def test_invalid_repeat(repeat):
    with pytest.raises(ValueError):
        service.benchmark_tree_comparison(repeat=repeat)


def test_empty_file(tmp_path):
    source = tmp_path / 'empty.txt'
    source.touch()
    with pytest.raises(ValueError):
        service.benchmark_tree_comparison(source=source)


def test_preflight_rejects_bad_codes(monkeypatch, tmp_path):
    original = service.selected_codes
    calls = 0
    def codes(tree):
        nonlocal calls
        calls += 1
        return {} if calls == 3 else original(tree)
    monkeypatch.setattr(service, 'selected_codes', codes)
    source = tmp_path / 'demo.txt'
    source.write_bytes(b'AAAAABBCD')
    progress = []
    with pytest.raises(RuntimeError, match='不一致'):
        service.benchmark_tree_comparison(source=source, progress=progress.append)
    assert not progress
