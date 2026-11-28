import json
from collections import Counter
from pathlib import Path
import csv

from src.practice_chunking import INPUT_PATH, chunk_by_rule
from src.practice_incremental_sync import sync_index
from src.practice_vector_retrieval import build_index


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "ingest_validation"


def prepare_bad_snapshot(chunks):
    records = [chunk.copy() for chunk in chunks]

    records.append(records[0].copy())          # 让同一个 chunk_id 出现两次
    records[1].pop("client_id")               # 缺少客户字段
    records[2]["source_id"] = "RULESRC02"     # C01 文档却标成 C02 的来源
    records[3]["text"] = "   "                # 只有空格，也属于空文本

    return records


def validate_snapshot(records, registry):
    errors = []

    def add_error(row, chunk_id, code, field, message):
        errors.append({
            "row": row,
            "chunk_id": chunk_id,
            "code": code,
            "field": field,
            "message": message,
        })

    # 先统计整批 ID，才能把首次出现的重复记录也找出来。
    id_counts = Counter(record.get("chunk_id") for record in records)

    for row, record in enumerate(records, start=1):
        chunk_id = record.get("chunk_id")
        client_id = record.get("client_id")
        document_id = record.get("document_id")
        text = record.get("text")

        if not isinstance(chunk_id, str) or not chunk_id.strip():
            add_error(row, chunk_id, "MISSING_CHUNK_ID", "chunk_id", "缺少分块 ID")
        elif id_counts[chunk_id] > 1:
            add_error(row, chunk_id, "DUPLICATE_ID", "chunk_id", "批次内分块 ID 重复")

        has_client = isinstance(client_id, str) and bool(client_id.strip())
        if not has_client:
            add_error(row, chunk_id, "MISSING_CLIENT", "client_id", "缺少客户 ID")

        expected = registry.get(document_id)
        if expected is None:
            add_error(row, chunk_id, "UNKNOWN_DOCUMENT", "document_id", "文档未登记")
        else:
            if has_client and client_id != expected["client_id"]:
                add_error(row, chunk_id, "CLIENT_MISMATCH", "client_id",
                          "客户与文档登记信息不一致")

            if record.get("source_id") != expected["source_id"]:
                add_error(row, chunk_id, "SOURCE_MISMATCH", "source_id",
                          "来源与文档登记信息不一致")

        if not isinstance(text, str) or not text.strip():
            add_error(row, chunk_id, "EMPTY_TEXT", "text", "正文为空")

    return errors


def apply_policy(records, registry, policy):
    if policy not in {"full_snapshot", "partial_review"}:
        raise ValueError(f"未知处理策略：{policy}")

    errors = validate_snapshot(records, registry)
    invalid_rows = {error["row"] for error in errors}

    if policy == "full_snapshot" and errors:
        return "rejected", [], errors

    selected = [
        record
        for row, record in enumerate(records, start=1)
        if row not in invalid_rows
    ]

    if policy == "partial_review":
        status = "partially_rejected" if errors and selected else "ready_for_review"
        if errors and not selected:
            status = "rejected"
        return status, selected, errors

    return "accepted", selected, errors


def main():
    documents = json.loads(INPUT_PATH.read_text(encoding="utf-8"))
    registry = {
        doc["document_id"]: {
            "client_id": doc["client_id"],
            "source_id": doc["source_id"],
        }
        for doc in documents
    }
    chunks = [chunk for doc in documents for chunk in chunk_by_rule(doc)]

    # 用原始有效数据建立旧索引，再检查待入库的新快照。
    old_index = build_index(chunks)
    incoming = prepare_bad_snapshot(chunks)
    status, accepted, errors = apply_policy(incoming, registry, "full_snapshot")

    if status == "accepted":
        active_index, _, _ = sync_index(old_index, accepted)
    else:
        active_index = old_index

    report = {
        "status": status,
        "input_rows": len(incoming),
        "invalid_rows": len({error["row"] for error in errors}),
        "error_count": len(errors),
        "errors_by_code": dict(Counter(error["code"] for error in errors)),
        "active_index_records": len(active_index["records"]),
        "errors": errors,
    }

    OUT.mkdir(parents=True, exist_ok=True)
    review_status, review_rows, review_errors = apply_policy(
        incoming, registry, "partial_review"
    )

    with (OUT / "validation_errors.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["row", "chunk_id", "code", "field", "message"],
        )
        writer.writeheader()
        writer.writerows(review_errors)

    (OUT / "review_candidates.json").write_text(
        json.dumps(review_rows, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"部分拒收结果：{review_status}")
    print(f"待业务复核：{len(review_rows)} 行")
    print(f"错误明细：{len(review_errors)} 条")

    for filename, data in [
        ("incoming_snapshot.json", incoming),
        ("validation_report.json", report),
    ]:
        (OUT / filename).write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())