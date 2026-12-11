"""新增数据结构在真实 HUF1 文件及公共业务服务中的兼容性。"""
from dataclasses import replace
import pytest
from services.tree_service import QUEUE_TYPES, TREE_TYPES
from services.codec_service import compress_file, decompress_file
from services.analysis_service import analyze_file
from services.benchmark_service import (
    ALL_QUEUE_TYPES, run_benchmark, save_benchmark_csv, load_benchmark_csv,
)

@pytest.mark.parametrize('queue_type', QUEUE_TYPES)
@pytest.mark.parametrize('tree_type', TREE_TYPES)
@pytest.mark.parametrize('data', [b'', b'A'*37, b'AAAAABBCD', '中文\r\nHuffman'.encode()])
def test_file_compatibility(tmp_path, queue_type, tree_type, data):
    src = tmp_path/'input.txt'
    src.write_bytes(data)
    old = tmp_path/'old.cod'
    new = tmp_path/'new.cod'
    compress_file(src, old)
    result = compress_file(src, new, queue_type, tree_type=tree_type)
    assert result['tree_type'] == tree_type
    assert new.read_bytes() == old.read_bytes()
    out = tmp_path/'out.txt'
    decompress_file(old, out, queue_type=queue_type, tree_type=tree_type)
    assert out.read_bytes() == data
    out2 = tmp_path/'out2.txt'
    decompress_file(new, out2)
    assert out2.read_bytes() == data
    for path in (src, new):
        baseline = analyze_file(path)
        actual = analyze_file(path, queue_type, tree_type=tree_type)
        assert actual == replace(baseline, tree_ms=actual.tree_ms, queue_type=queue_type, tree_type=tree_type)

@pytest.mark.parametrize('tree_type', TREE_TYPES)
def test_extended_benchmark(tmp_path, tree_type):
    progress = []
    rows = run_benchmark([{65:5,66:2,67:1,68:1}], repeat=2, queue_types=ALL_QUEUE_TYPES, tree_type=tree_type, progress=progress.append)
    assert len(rows) == 7
    assert progress[-1] == 100
    assert {r.tree_type for r in rows} == {tree_type}
    path = tmp_path/'results.csv'
    save_benchmark_csv(path, rows)
    assert load_benchmark_csv(path, allow_extended=True) == rows

def test_tree_comparison_csv(tmp_path):
    rows = [r for t in TREE_TYPES for r in run_benchmark([{65:5,66:2}], repeat=1, queue_types=('heap',), tree_type=t)]
    path = tmp_path/'trees.csv'
    save_benchmark_csv(path, rows)
    assert load_benchmark_csv(path, allow_extended=True) == rows

@pytest.mark.parametrize('queue_type,tree_type', [('bad','pointer'),('heap','bad'),('bad','array')])
def test_bad_options_do_not_write(tmp_path, queue_type, tree_type):
    src = tmp_path/'input.txt'; src.write_bytes(b'ABC')
    target = tmp_path/'output.cod'
    with pytest.raises(ValueError):
        compress_file(src,target,queue_type,tree_type=tree_type)
    assert not target.exists()
    compress_file(src,target)
    out = tmp_path/'out.txt'
    with pytest.raises(ValueError):
        decompress_file(target,out,queue_type=queue_type,tree_type=tree_type)
    assert not out.exists()
    with pytest.raises(ValueError):
        analyze_file(src,queue_type,tree_type=tree_type)

@pytest.mark.parametrize('tree_type', TREE_TYPES)
def test_corrupt_file_not_published(tmp_path, tree_type):
    src = tmp_path/'input.txt'; src.write_bytes(b'AAAAABBCD')
    cod = tmp_path/'input.cod'; compress_file(src,cod)
    raw = bytearray(cod.read_bytes()); raw[32] ^= 1  # CRC 的第一个字节：12 + 4*5
    cod.write_bytes(raw)
    out = tmp_path/'out.txt'
    with pytest.raises(ValueError, match='CRC32'):
        decompress_file(cod,out,tree_type=tree_type)
    assert not out.exists()


def test_extended_csv_rejected_by_legacy_import(tmp_path):
    rows = run_benchmark([{65: 5, 66: 2}], repeat=1, queue_types=ALL_QUEUE_TYPES)
    path = tmp_path / "new.csv"
    save_benchmark_csv(path, rows)
    with pytest.raises(ValueError, match="新版实验 CSV"):
        load_benchmark_csv(path)
    assert load_benchmark_csv(path, allow_extended=True) == rows
