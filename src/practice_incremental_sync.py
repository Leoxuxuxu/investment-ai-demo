import json
from collections import Counter
from pathlib import Path

from src.practice_chunking import INPUT_PATH, chunk_by_rule
from src.practice_vector_retrieval import build_index, embed_text, encoder_config


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "incremental_demo"


def prepare_changes(chunks):
    # 复制每条记录，保留原来的 9 个块用于前后对照。
    updated = [chunk.copy() for chunk in chunks]
    by_id = {chunk["chunk_id"]: chunk for chunk in updated}

    text_id = "RULEDOC01:rule:p001:r001"
    source_id = "RULEDOC01:rule:p001:r002"
    delete_id = "RULEDOC02:rule:p003:r001"

    by_id[text_id]["text"] += " 请在异常报告中记录处理原因。"
    by_id[source_id]["source_id"] = "RULESRC01-REV2"
    updated.remove(by_id[delete_id])

    updated.append({
        **by_id[text_id],
        "chunk_id": "RULEDOC01:rule:p004:r001",
        "paragraph_number": 4,
        "rule_id": "R06",
        "text": "日期：补录日期必须真实存在，并保留补录原因。",
    })
    return updated


def sync_index(old_index, new_chunks):
    config = encoder_config()
    if any(old_index.get(key) != value for key, value in config.items()):
        raise ValueError("编码配置已变化，请全量重建索引")

    old_by_id = {r["chunk_id"]: r for r in old_index["records"]}
    new_ids = {c["chunk_id"] for c in new_chunks}
    if len(old_by_id) != len(old_index["records"]) or len(new_ids) != len(new_chunks):
        raise ValueError("存在重复 chunk_id，无法可靠同步")

    records = []
    changes = []
    counts = Counter()

    for chunk in new_chunks:
        chunk_id = chunk["chunk_id"]
        old = old_by_id.get(chunk_id)

        if old is None or old["text"] != chunk["text"]:
            change = "added" if old is None else "text_modified"
            vector = embed_text(chunk["text"])
            action = "recomputed"
        else:
            old_metadata = {k: v for k, v in old.items() if k != "vector"}
            change = "unchanged" if old_metadata == chunk else "metadata_modified"
            vector = old["vector"]
            action = "reused"

        # 始终使用新快照中的元数据，包括仅修改 source_id 的情况。
        records.append({**chunk, "vector": vector})
        changes.append({"chunk_id": chunk_id, "change": change, "vector_action": action})
        counts[action] += 1

    for chunk_id in sorted(old_by_id.keys() - new_ids):
        changes.append({"chunk_id": chunk_id, "change": "deleted", "vector_action": "none"})
        counts["deleted"] += 1

    return {**config, "records": records}, changes, counts


def main():
    documents = json.loads(INPUT_PATH.read_text(encoding="utf-8"))
    chunks = [chunk for doc in documents for chunk in chunk_by_rule(doc)]

    # 初次全量建立基线。这 9 次编码不计入后续的增量统计。
    baseline = build_index(chunks)
    updated = prepare_changes(chunks)
    new_index, changes, counts = sync_index(baseline, updated)

    summary = {
        "before": len(baseline["records"]),
        "after": len(new_index["records"]),
        "recomputed": counts["recomputed"],
        "reused": counts["reused"],
        "deleted": counts["deleted"],
        "changes": dict(Counter(row["change"] for row in changes)),
    }

    # 对照全量重建结果，检查向量、来源和删除结果是否全部正确。
    # 这是独立验证，不计入增量编码次数。
    assert new_index == build_index(updated), "增量结果与全量重建不一致"

    OUT.mkdir(parents=True, exist_ok=True)
    for filename, data in [
        ("updated_chunks.json", updated),
        ("index_after.json", new_index),
        ("changes.json", changes),
        ("summary.json", summary),
    ]:
        (OUT / filename).write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("与全量重建对照：通过")


if __name__ == "__main__":
    main()