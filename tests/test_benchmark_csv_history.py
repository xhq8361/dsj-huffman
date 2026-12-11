"""新旧历史实验文件导入、校验与往返测试。"""
import csv
from dataclasses import replace

import pytest
from services.benchmark_service import (
    ALL_QUEUE_TYPES, QUEUE_TYPES, CSV_FIELDS, BenchmarkResult,
    load_benchmark_csv, save_benchmark_csv,
)

PLANS = [
    tuple((q, 'pointer') for q in QUEUE_TYPES),
    tuple((q, 'array') for q in QUEUE_TYPES),
    tuple((q, 'pointer') for q in ALL_QUEUE_TYPES),
    tuple((q, 'array') for q in ALL_QUEUE_TYPES),
    (('heap', 'pointer'), ('heap', 'array')),
    (('heap', 'pointer'),),
    (('heap', 'array'),),
]


def rows_for(plan):
    return [BenchmarkResult(n, q, 10, 0.2, 0.2, 0.1, 0.3, t)
            for n in (8, 16) for q, t in plan]


@pytest.mark.parametrize('plan', PLANS)
def test_history_roundtrip(tmp_path, plan):
    rows = rows_for(plan)
    path = tmp_path / 'history.csv'
    save_benchmark_csv(path, rows)
    assert load_benchmark_csv(path, allow_extended=True) == rows
    with path.open(encoding='utf-8-sig') as f:
        header = next(csv.reader(f))
    assert ('tree_type' in header) == (plan != PLANS[0])


@pytest.mark.parametrize('kind', ['missing_series', 'mixed_plan', 'repeat', 'duplicate', 'nan', 'unknown_tree', 'unknown_queue', 'missing_cell', 'extra_cell', 'duplicate_header', 'extra_header', 'empty'])
def test_invalid_history(tmp_path, kind):
    rows = rows_for(PLANS[4])
    if kind == 'missing_series': rows.pop()
    if kind == 'mixed_plan': rows = rows_for(PLANS[2]) + rows_for(PLANS[4])[1::2]
    if kind == 'repeat': rows[1] = replace(rows[1], repeat=11)
    if kind == 'duplicate': rows.append(rows[0])
    if kind == 'nan': rows[0] = replace(rows[0], mean_ms=float('nan'))
    if kind == 'unknown_tree': rows[0] = replace(rows[0], tree_type='bad')
    if kind == 'unknown_queue': rows[0] = replace(rows[0], queue_type='bad')
    header = CSV_FIELDS + ['tree_type']
    data = [[getattr(r, k) for k in header] for r in rows]
    if kind == 'missing_cell': data[0].pop()
    if kind == 'extra_cell': data[0].append('extra')
    if kind == 'duplicate_header': header.append('tree_type')
    if kind == 'extra_header': header.append('extra')
    if kind == 'empty': data = []
    path = tmp_path / 'invalid.csv'
    with path.open('w', encoding='utf-8', newline='') as f:
        csv.writer(f).writerows([header, *data])
    with pytest.raises(ValueError):
        load_benchmark_csv(path, allow_extended=True)
