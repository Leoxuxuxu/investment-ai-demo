import csv
import json
import platform
import sqlite3
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from src.practice_query_index import PARAMS, QUERY, ROW_COUNT, SEED, prepare_data


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "query_index"
ROUNDS = 5
BATCH_SIZE = 1_000

INDEX_SQL = """
CREATE INDEX idx_doc_client_date_id
ON document_metadata (client_id, uploaded_on DESC, document_id DESC)
"""

INSERT_SQL = """
INSERT INTO document_metadata (document_id, client_id, title, uploaded_on)
VALUES (?, ?, ?, ?)
"""


def run_variant(indexed, batch):
    conn = sqlite3.connect(":memory:")
    try:
        prepare_data(conn)
        if indexed:
            conn.execute(INDEX_SQL)

        plan = [
            row[3]
            for row in conn.execute("EXPLAIN QUERY PLAN " + QUERY, PARAMS)
        ]
        count_before = conn.execute(
            "SELECT COUNT(*) FROM document_metadata"
        ).fetchone()[0]

        # 先预热，再计时。每次都把结果取完。
        before = conn.execute(QUERY, PARAMS).fetchall()
        read_times = []
        for _ in range(21):
            start = perf_counter_ns()
            rows = conn.execute(QUERY, PARAMS).fetchall()
            read_times.append((perf_counter_ns() - start) / 1_000_000)
            assert rows == before

        # 整批写入使用一个事务。计时包含提交。
        start = perf_counter_ns()
        with conn:
            conn.executemany(INSERT_SQL, batch)
        write_ms = (perf_counter_ns() - start) / 1_000_000

        count_after = conn.execute(
            "SELECT COUNT(*) FROM document_metadata"
        ).fetchone()[0]
        after = conn.execute(QUERY, PARAMS).fetchall()

        assert count_before == ROW_COUNT
        assert count_after == ROW_COUNT + len(batch)
        assert len(before) == len(after) == 20
        assert after[0] == batch_marker_result(batch)

        return {
            "count_before": count_before,
            "count_after": count_after,
            "read_median_ms": median(read_times),
            "write_batch_ms": write_ms,
            "plan": plan,
        }, before, after
    finally:
        conn.close()


def batch_marker_result(batch):
    # INSERT 列顺序是 ID、客户、标题、日期；SELECT 只返回 ID、标题、日期。
    doc_id, _, title, uploaded_on = batch[0]
    return doc_id, title, uploaded_on


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    # 只有第一条属于 C01，且日期是 7 月最后一天。
    # 它的 ID 大于所有原始文档，因此写入后应排第一。
    batch = [
        (ROW_COUNT + 1, "C01", "七月末核验文档", "2026-07-31")
    ]
    batch.extend(
        (ROW_COUNT + i, "C02", f"新增文档-{i}", "2026-07-31")
        for i in range(2, BATCH_SIZE + 1)
    )

    measurements = []
    plans = {}
    for round_no in range(1, ROUNDS + 1):
        # 交替运行顺序，减少“总是先测无索引”的影响。
        order = (False, True) if round_no % 2 else (True, False)
        results = {}

        for indexed in order:
            label = "with_index" if indexed else "without_index"
            stats, before, after = run_variant(indexed, batch)
            results[label] = before, after
            plans[label] = stats.pop("plan")
            measurements.append({"round": round_no, "variant": label, **stats})

        # 写入前比较一次，写入后再比较一次，均核对内容和顺序。
        assert results["without_index"] == results["with_index"]
        print(f"第 {round_no} 轮：写入前后均通过两组结果一致性检查")

    with (OUTPUT / "index_cost.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=measurements[0].keys())
        writer.writeheader()
        writer.writerows(measurements)

    details = {
        "database": "SQLite :memory:",
        "sqlite_version": sqlite3.sqlite_version,
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "seed": SEED,
        "rounds": ROUNDS,
        "read_repetitions_after_warmup": 21,
        "initial_rows": ROW_COUNT,
        "inserted_per_round_per_database": BATCH_SIZE,
        "query_sql": QUERY.strip(),
        "query_params": PARAMS,
        "index_sql": INDEX_SQL.strip(),
        "insert_sql": INSERT_SQL.strip(),
        "plans": plans,
    }
    (OUTPUT / "index_experiment.json").write_text(
        json.dumps(details, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    for label in ("without_index", "with_index"):
        group = [row for row in measurements if row["variant"] == label]
        read_ms = median(row["read_median_ms"] for row in group)
        write_ms = median(row["write_batch_ms"] for row in group)
        print(f"{label}: 读取 {read_ms:.4f} ms，写入整批 {write_ms:.4f} ms")


if __name__ == "__main__":
    main()