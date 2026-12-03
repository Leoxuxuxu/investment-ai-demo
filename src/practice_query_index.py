import sqlite3
from datetime import date, timedelta
from random import Random
from statistics import median
from time import perf_counter_ns


ROW_COUNT = 50_000
SEED = 42
PARAMS = ("C01", "2026-07-01", "2026-08-01")

QUERY = """
    SELECT document_id, title, uploaded_on
    FROM document_metadata
    WHERE client_id = ?
      AND uploaded_on >= ?
      AND uploaded_on < ?
    ORDER BY uploaded_on DESC, document_id DESC
    LIMIT 20
"""


def prepare_data(conn):
    conn.execute("""
        CREATE TABLE document_metadata (
            document_id INTEGER PRIMARY KEY,
            client_id   TEXT NOT NULL,
            title       TEXT NOT NULL,
            uploaded_on TEXT NOT NULL
        )
    """)

    rng = Random(SEED)
    first_day = date(2026, 1, 1)
    rows = []

    for document_id in range(1, ROW_COUNT + 1):
        client_id = f"C{rng.randint(1, 50):02d}"
        uploaded_on = first_day + timedelta(days=rng.randrange(365))
        rows.append((
            document_id,
            client_id,
            f"模拟文档-{document_id}",
            uploaded_on.isoformat(),
        ))

    conn.executemany(
        "INSERT INTO document_metadata VALUES (?, ?, ?, ?)",
        rows,
    )
    conn.commit()


def measure(conn, label):
    plan = conn.execute("EXPLAIN QUERY PLAN " + QUERY, PARAMS).fetchall()
    print(f"\n{label}")
    for plan_row in plan:
        print("查询计划：", plan_row[3])

    # 先执行一次预热，再测 21 次。两组采用同一口径。
    expected_rows = conn.execute(QUERY, PARAMS).fetchall()
    timings = []

    for _ in range(21):
        start = perf_counter_ns()
        rows = conn.execute(QUERY, PARAMS).fetchall()
        timings.append((perf_counter_ns() - start) / 1_000_000)
        assert rows == expected_rows

    print(f"返回行数：{len(expected_rows)}")
    print(f"查询耗时中位数：{median(timings):.4f} ms")
    return expected_rows


def main():
    conn = sqlite3.connect(":memory:")
    try:
        prepare_data(conn)
        count = conn.execute("SELECT COUNT(*) FROM document_metadata").fetchone()[0]
        print(f"SQLite {sqlite3.sqlite_version} | 模拟文档 {count} 条 | seed={SEED}")

        before = measure(conn, "建立业务索引前")

        conn.execute("""
            CREATE INDEX idx_doc_client_date_id
            ON document_metadata (
                client_id,
                uploaded_on DESC,
                document_id DESC
            )
        """)

        after = measure(conn, "建立业务索引后")
        assert len(before) == 20
        assert before == after
        print("\n核对通过：两次返回的 20 份文档及顺序完全一致。")
    finally:
        conn.close()


if __name__ == "__main__":
    main()