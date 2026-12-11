
"""公共业务服务自动化测试。"""

import pytest

from services.file_service import (
    read_frequencies,
    unique_path,
    same_file,
    publish_file,
    format_size,
)

from services.analysis_service import (
    analyze_file,
    display_symbol,
)


def test_read_frequencies(tmp_path):

    source = tmp_path / "demo.txt"

    source.write_bytes(b"AAAAABBCD")

    assert read_frequencies(source) == {
        65: 5,
        66: 2,
        67: 1,
        68: 1,
    }


def test_empty_frequencies(tmp_path):

    source = tmp_path / "empty.txt"

    source.write_bytes(b"")

    assert read_frequencies(source) == {}


def test_missing_file(tmp_path):

    with pytest.raises(FileNotFoundError):

        read_frequencies(
            tmp_path / "missing.txt"
        )


def test_invalid_suffix(tmp_path):

    source = tmp_path / "demo.bin"

    source.write_bytes(b"ABC")

    with pytest.raises(ValueError):

        read_frequencies(source)


def test_unique_path(tmp_path):

    target = tmp_path / "demo.cod"

    assert unique_path(target) == target

    target.touch()

    assert unique_path(target).name == (
        "demo (1).cod"
    )

    (tmp_path / "demo (1).cod").touch()

    assert unique_path(target).name == (
        "demo (2).cod"
    )


def test_same_file(tmp_path):

    source = tmp_path / "demo.txt"

    source.touch()

    assert same_file(source, source)

    assert not same_file(
        source,
        tmp_path / "other.txt",
    )


def test_publish_file(tmp_path):

    temporary = tmp_path / "temp.cod"

    target = tmp_path / "demo.cod"

    temporary.write_bytes(b"NEW")

    publish_file(temporary, target)

    assert target.read_bytes() == b"NEW"

    assert not temporary.exists()


def test_publish_without_overwrite(tmp_path):

    temporary = tmp_path / "temp.cod"

    target = tmp_path / "demo.cod"

    temporary.write_bytes(b"NEW")

    target.write_bytes(b"OLD")

    with pytest.raises(FileExistsError):

        publish_file(
            temporary,
            target,
            overwrite=False,
        )

    assert target.read_bytes() == b"OLD"


def test_publish_with_overwrite(tmp_path):

    temporary = tmp_path / "temp.cod"

    target = tmp_path / "demo.cod"

    temporary.write_bytes(b"NEW")

    target.write_bytes(b"OLD")

    publish_file(
        temporary,
        target,
        overwrite=True,
    )

    assert target.read_bytes() == b"NEW"

    assert not temporary.exists()


@pytest.mark.parametrize(
    "size, expected",
    [
        (0, "0 B"),
        (512, "512 B"),
        (1024, "1.00 KiB"),
        (1048576, "1.00 MiB"),
        (1073741824, "1.00 GiB"),
    ],
)
def test_format_size(size, expected):

    assert format_size(size) == expected


@pytest.mark.parametrize(
    "queue_type",
    ["heap", "list", "linked"],
)
def test_analyze_file(tmp_path, queue_type):

    source = tmp_path / "demo.txt"

    source.write_bytes(b"AAAAABBCD")

    result = analyze_file(
        source,
        queue_type,
    )

    assert result.total == 9

    assert result.symbol_count == 4

    assert result.weighted_path_length == 15

    assert result.encoded_bits == 15

    assert result.average_length == pytest.approx(
        15 / 9
    )

    assert 0 < result.efficiency <= 100

    assert len(result.rows) == 4

    assert sum(
        row.probability
        for row in result.rows
    ) == pytest.approx(1.0)


def test_analyze_empty_file(tmp_path):

    source = tmp_path / "empty.txt"

    source.write_bytes(b"")

    result = analyze_file(source)

    assert result.total == 0

    assert result.symbol_count == 0

    assert result.encoded_bits == 0

    assert result.rows == ()


def test_analyze_single_symbol(tmp_path):

    source = tmp_path / "single.txt"

    source.write_bytes(b"A" * 100)

    result = analyze_file(source)

    assert result.total == 100

    assert result.symbol_count == 1

    assert result.entropy == 0

    assert result.weighted_path_length == 0

    assert result.average_length == 1

    assert result.encoded_bits == 100

    assert result.rows[0].code == "0"


@pytest.mark.parametrize(
    "symbol, expected",
    [
        (65, "A"),
        (0, "NUL"),
        (9, "TAB"),
        (32, "SPACE（空格）"),
        (255, "0xFF"),
    ],
)
def test_display_symbol(symbol, expected):

    assert display_symbol(symbol) == expected
