
"""性能实验业务服务自动化测试。"""

import random

from dataclasses import replace

import pytest

from services.benchmark_service import (
    QUEUE_TYPES,
    SYMBOL_SIZES,
    RANDOM_SEED,
    TOTAL_FREQUENCY,
    BenchmarkResult,
    generate_frequencies,
    generate_datasets,
    run_benchmark,
    benchmark_file,
    benchmark_multi,
    validate_result,
    validate_results,
    load_benchmark_csv,
    save_benchmark_csv,
)


# ==================== 公共测试数据 ====================


@pytest.fixture
def sample_results():
    """构建一组合法的三队列实验结果。"""

    return [
        BenchmarkResult(
            symbol_count=8,
            queue_type=name,
            repeat=10,
            mean_ms=0.2,
            median_ms=0.18,
            min_ms=0.1,
            max_ms=0.3,
        )
        for name in QUEUE_TYPES
    ]


# ==================== 实验数据生成测试 ====================


@pytest.mark.parametrize(
    "size",
    SYMBOL_SIZES,
)
def test_generate_frequencies(size):
    """验证六种符号规模及固定总频率。"""

    rng = random.Random(RANDOM_SEED)

    freqs = generate_frequencies(size, rng)

    assert len(freqs) == size
    assert sum(freqs.values()) == TOTAL_FREQUENCY

    assert set(freqs) == set(range(size))

    assert all(
        frequency > 0
        for frequency in freqs.values()
    )


def test_generate_datasets_deterministic():
    """验证固定随机种子能够重现实验数据。"""

    first = generate_datasets()
    second = generate_datasets()

    assert first == second

    assert [
        len(freqs) for freqs in first
    ] == list(SYMBOL_SIZES)


@pytest.mark.parametrize("size", [0, 257])
def test_generate_invalid_size(size):
    """验证非法符号规模能够被拒绝。"""

    with pytest.raises(ValueError):
        generate_frequencies(
            size,
            random.Random(RANDOM_SEED),
        )


# ==================== 核心实验测试 ====================


@pytest.mark.parametrize("repeat", [0, -1])
def test_invalid_repeat(repeat):
    """验证非法重复次数。"""

    with pytest.raises(ValueError):
        run_benchmark(
            [{65: 5, 66: 2}],
            repeat=repeat,
        )


def test_empty_datasets():
    """验证不存在实验数据时抛出异常。"""

    with pytest.raises(ValueError):
        run_benchmark([], repeat=1)


def test_benchmark_results():
    """验证三种队列的真实实验结果。"""

    freqs = {
        65: 5,
        66: 2,
        67: 1,
        68: 1,
    }

    results = run_benchmark(
        [freqs],
        repeat=5,
    )

    assert len(results) == 3

    assert {
        result.queue_type
        for result in results
    } == set(QUEUE_TYPES)

    for result in results:

        assert result.symbol_count == 4
        assert result.repeat == 5

        assert (
            0
            <= result.min_ms
            <= result.mean_ms
            <= result.max_ms
        )

        assert (
            result.min_ms
            <= result.median_ms
            <= result.max_ms
        )

    validate_results(results)


def test_progress_callback():
    """验证实验进度单调递增并最终达到100%。"""

    progress = []

    run_benchmark(
        [
            {65: 5, 66: 2},
            {65: 5, 66: 2, 67: 1},
        ],
        repeat=3,
        progress=progress.append,
    )

    assert progress
    assert progress[-1] == 100

    assert progress == sorted(progress)

    assert all(
        0 <= value <= 100
        for value in progress
    )


def test_message_callback():
    """验证实验状态消息能够正常发送。"""

    messages = []

    run_benchmark(
        [{65: 5, 66: 2}],
        repeat=1,
        message=messages.append,
    )

    assert messages

    assert any(
        "2" in message
        for message in messages
    )


# ==================== 单文件实验测试 ====================


def test_benchmark_file(tmp_path):
    """验证使用实际文本频率表开展实验。"""

    source = tmp_path / "demo.txt"

    source.write_bytes(b"AAAAABBCD")

    results = benchmark_file(
        source,
        repeat=3,
    )

    assert len(results) == 3

    assert all(
        result.symbol_count == 4
        for result in results
    )

    validate_results(results)


def test_benchmark_empty_file(tmp_path):
    """验证默认拒绝空文件性能实验。"""

    source = tmp_path / "empty.txt"
    source.write_bytes(b"")

    with pytest.raises(ValueError):
        benchmark_file(
            source,
            repeat=1,
        )


def test_benchmark_allow_empty(tmp_path):
    """验证命令行兼容模式允许空文件实验。"""

    source = tmp_path / "empty.txt"
    source.write_bytes(b"")

    results = benchmark_file(
        source,
        repeat=1,
        allow_empty=True,
    )

    assert len(results) == 3

    assert all(
        result.symbol_count == 0
        for result in results
    )


# ==================== 多规模实验测试 ====================


def test_benchmark_multi():
    """验证六种规模、三种队列的完整实验。"""

    results = benchmark_multi(
        repeat=1,
    )

    assert len(results) == 18

    assert {
        result.symbol_count
        for result in results
    } == set(SYMBOL_SIZES)

    assert all(
        result.repeat == 1
        for result in results
    )

    validate_results(results)


# ==================== CSV 导入导出测试 ====================


def test_csv_roundtrip(
    tmp_path,
    sample_results,
):
    """验证CSV导出后能够完整恢复实验数据。"""

    target = tmp_path / "benchmark.csv"

    save_benchmark_csv(
        target,
        sample_results,
    )

    assert target.is_file()

    restored = load_benchmark_csv(target)

    assert restored == sample_results


def test_csv_does_not_overwrite(
    tmp_path,
    sample_results,
):
    """验证CSV导出不会覆盖历史实验数据。"""

    target = tmp_path / "benchmark.csv"

    target.write_bytes(b"protected content")

    with pytest.raises(FileExistsError):
        save_benchmark_csv(
            target,
            sample_results,
        )

    assert (
        target.read_bytes()
        == b"protected content"
    )


def test_csv_invalid_header(tmp_path):
    """验证非法CSV字段能够被检测。"""

    source = tmp_path / "invalid.csv"

    source.write_text(
        "name,value\nhello,123\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        load_benchmark_csv(source)


# ==================== 非法数据测试 ====================


@pytest.mark.parametrize(
    "invalid_value",
    [
        -1.0,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_timing(
    sample_results,
    invalid_value,
):
    """拒绝负数、NaN以及无限大的耗时。"""

    invalid = replace(
        sample_results[0],
        mean_ms=invalid_value,
    )

    with pytest.raises(ValueError):
        validate_result(invalid)


def test_duplicate_records(sample_results):
    """验证重复实验记录能够被拒绝。"""

    duplicated = (
        sample_results
        + [sample_results[0]]
    )

    with pytest.raises(ValueError):
        validate_results(duplicated)


def test_incomplete_records(sample_results):
    """验证缺少任意一种队列的实验数据会被拒绝。"""

    incomplete = sample_results[:-1]

    with pytest.raises(ValueError):
        validate_results(incomplete)
