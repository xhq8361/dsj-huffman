"""CLI 扩展参数、文件兼容及性能实验测试。"""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from subprocess import CompletedProcess

import pytest
from main import main
from services.benchmark_service import load_benchmark_csv

QUEUES = ("heap", "list", "linked", "circular", "doubly", "circular_doubly", "static")
TREES = ("pointer", "array")


def cli(*args):
    """直接调用真实 CLI 入口，捕获 argparse 退出状态及输出。"""
    argv = list(map(str, args))
    stdout, stderr = StringIO(), StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = exc.code
    return CompletedProcess(argv, code, stdout.getvalue(), stderr.getvalue())


@pytest.mark.parametrize("queue", QUEUES)
@pytest.mark.parametrize("tree", TREES)
def test_cli_roundtrip(tmp_path, queue, tree):
    source = tmp_path / "source.txt"
    source.write_bytes("AAAAABBCD 哈夫曼\n".encode())
    reference = tmp_path / "reference.cod"
    target = tmp_path / "new.cod"
    restored = tmp_path / "restored.txt"
    assert cli("encode", source, "-o", reference).returncode == 0
    result = cli("encode", source, "-o", target, "--queue", queue, "--tree", tree)
    assert result.returncode == 0, result.stderr
    assert target.read_bytes() == reference.read_bytes()
    result = cli("decode", reference, "-o", restored, "--queue", queue, "--tree", tree)
    assert result.returncode == 0, result.stderr
    assert restored.read_bytes() == source.read_bytes()
    restored.unlink()
    assert cli("decode", target, "-o", restored).returncode == 0
    assert restored.read_bytes() == source.read_bytes()


@pytest.mark.parametrize("queue", ("legacy", "all", "heap"))
@pytest.mark.parametrize("tree", TREES)
def test_cli_benchmark_csv(tmp_path, queue, tree):
    source = tmp_path / "source.txt"
    source.write_bytes(b"AAAAABBCD")
    csv = tmp_path / "bench.csv"
    result = cli("bench", source, "--repeat", 2, "--queue", queue, "--tree", tree, "--csv", csv)
    assert result.returncode == 0, result.stderr
    rows = load_benchmark_csv(csv, allow_extended=True)
    assert len(rows) == {"legacy": 3, "all": 7, "heap": 1}[queue]
    assert all(row.tree_type == tree and row.repeat == 2 for row in rows)
    before = csv.read_bytes()
    assert cli("bench", source, "--repeat", 1, "--queue", queue, "--tree", tree, "--csv", csv).returncode == 2
    assert csv.read_bytes() == before


@pytest.mark.parametrize("queue", ("legacy", "all", "heap"))
@pytest.mark.parametrize("tree", TREES)
def test_cli_benchmark_display(tmp_path, queue, tree):
    source = tmp_path / "source.txt"
    source.write_bytes(b"AAAAABBCD")
    result = cli("bench", source, "--repeat", 1, "--queue", queue, "--tree", tree)
    assert result.returncode == 0, result.stderr
    assert "建树结果一致性" in result.stdout


@pytest.mark.parametrize("command", ("encode", "decode", "bench"))
@pytest.mark.parametrize("option", ("--queue", "--tree"))
def test_cli_invalid_option(tmp_path, command, option):
    assert cli(command, tmp_path / "missing.txt", option, "invalid").returncode == 2


def test_cli_unsupported_benchmark_mode(tmp_path):
    source = tmp_path / "source.txt"
    source.write_bytes(b"abc")
    target = tmp_path / "bench.csv"
    assert cli("bench", source, "--queue", "static", "--csv", target).returncode == 2
    assert not target.exists()
