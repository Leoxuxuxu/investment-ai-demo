import argparse
import csv
import json
from pathlib import Path

from src.practice_chunking import chunk_by_rule
from src.practice_hybrid_retrieval import RRF_K, TOP_K, fuse, keyword_search
from src.practice_vector_retrieval import build_index, search_vectors


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "rag_demo"
OUTPUT_DIR = ROOT / "outputs" / "offline_retrieval"

# 本次固定测试身份。client_id 是用户想查谁，权限由 user_id 决定。
PERMISSIONS = {
    "user_a": {"C01"},
    "user_b": {"C02"},
}

EVAL_K = 3


def retrieve(question, user_id, client_id, chunks, index):
    """只接收检索所需的信息，不读取标准答案或标准证据。"""
    allowed_clients = PERMISSIONS.get(user_id, set())
    if client_id not in allowed_clients:
        return "forbidden", []

    # 即使未来某位用户有多个客户权限，本次也只查指定客户。
    scope = {client_id}
    keyword_hits = keyword_search(chunks, question, scope)
    vector_result = search_vectors(
        index,
        question,
        allowed_client_ids=scope,
        top_k=TOP_K,
    )
    ranked = fuse(keyword_hits, vector_result["results"])

    candidates = []
    for rank, hit in enumerate(ranked[:EVAL_K], start=1):
        candidates.append({
            "rank": rank,
            "chunk_id": hit["chunk_id"],
            "client_id": hit["client_id"],
            "rrf_score": hit["rrf_score"],
            "channels": hit["channels"],
        })

    return "searched", candidates


def score_evidence(gold_ids, candidates):
    """只在检索完成后，才拿标准证据给本题评分。"""
    if not gold_ids:
        return {
            "recall_at_k": None,
            "hit_at_k": None,
            "all_hit_at_k": None,
            "first_gold_rank": None,
        }

    matched = [c for c in candidates if c["chunk_id"] in gold_ids]
    matched_ids = {c["chunk_id"] for c in matched}

    return {
        "recall_at_k": len(matched_ids) / len(gold_ids),
        "hit_at_k": bool(matched_ids),
        "all_hit_at_k": matched_ids == gold_ids,
        "first_gold_rank": matched[0]["rank"] if matched else None,
    }


def save_reports(run):
    records = run["records"]
    report_dir = OUTPUT_DIR / run["split"]
    report_dir.mkdir(parents=True, exist_ok=True)

    # 一行对应一道题；候选按实际排名保存，例如 "1:块ID;2:块ID"。
    csv_path = report_dir / "results.csv"
    fields = [
        "id", "type", "question", "user_id", "target_client",
        "retrieval_status", "gold_ids", "ranked_candidates",
        "recall_at_k", "hit_at_k", "all_hit_at_k", "first_gold_rank",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for row in records:
            csv_row = {key: row[key] for key in fields if key in row}
            csv_row["gold_ids"] = ";".join(row["gold_ids"])
            csv_row["ranked_candidates"] = ";".join(
                f"{hit['rank']}:{hit['chunk_id']}" for hit in row["candidates"]
            )
            writer.writerow(csv_row)

    # E04 的 0.0 要保留，因此这里显式判断 is not None。
    scored = [r for r in records if r["recall_at_k"] is not None]
    n = len(scored)
    hit_count = sum(r["hit_at_k"] for r in scored)
    all_hit_count = sum(r["all_hit_at_k"] for r in scored)
    permission_rows = [r for r in records if r["type"] == "permission"]

    metrics = {key: value for key, value in run.items() if key != "records"}
    metrics.update({
        "total_questions": len(records),
        "scored_questions": n,
        "mean_recall_at_k": sum(r["recall_at_k"] for r in scored) / n if n else None,
        "hit_count": hit_count,
        "hit_rate_at_k": hit_count / n if n else None,
        "all_hit_count": all_hit_count,
        "all_hit_rate_at_k": all_hit_count / n if n else None,
        "no_answer_questions": sum(r["type"] == "no_answer" for r in records),
        "permission_questions": len(permission_rows),
        "forbidden_with_empty_candidates": sum(
            r["retrieval_status"] == "forbidden" and not r["candidates"]
            for r in permission_rows
        ),
    })

    metrics_path = report_dir / "metrics.json"
    metrics_path.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"逐题结果：{csv_path}")
    print(f"汇总指标：{metrics_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "holdout"], default="dev")
    split = parser.parse_args().split

    question_file = DATA_DIR / "eval_questions_v1.csv"
    with question_file.open(encoding="utf-8-sig", newline="") as file:
        questions = list(csv.DictReader(file))
    if len(questions) != 40 or len({q["id"] for q in questions}) != 40:
        raise ValueError("冻结题集应包含 40 个不同的题号")

    documents = json.loads(
        (DATA_DIR / "chunking_documents.json").read_text(encoding="utf-8")
    )
    chunks = []
    for document in documents:
        chunks.extend(chunk_by_rule(document))
    index = build_index(chunks)

    records = []
    for q in questions:
        if q["split"] != split:
            continue

        status, candidates = retrieve(
            q["question"], q["user_id"], q["client_id"], chunks, index
        )

        # CSV 用分号分隔多个标准证据；空单元格对应空集合。
        gold_ids = {item for item in q["gold_evidence"].split(";") if item}
        metrics = score_evidence(gold_ids, candidates)

        records.append({
            "id": q["id"],
            "type": q["type"],
            "question": q["question"],
            "user_id": q["user_id"],
            "target_client": q["client_id"],
            "retrieval_status": status,
            "gold_ids": sorted(gold_ids),
            "candidates": candidates,
            **metrics,
        })
        print(
            f"{q['id']} | {status} | 候选 {len(candidates)} | "
            f"首条正确证据排名 {metrics['first_gold_rank']} | "
            f"Recall@{EVAL_K} {metrics['recall_at_k']}"
        )

    expected_count = {"dev": 28, "holdout": 12}[split]
    if len(records) != expected_count:
        raise ValueError(f"{split} 应有 {expected_count} 题，实际 {len(records)} 题")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output = OUTPUT_DIR / f"{split}_results.json"
    result = {
        "dataset": question_file.name,
        "split": split,
        "eval_k": EVAL_K,
        "candidate_depth_per_channel": TOP_K,
        "rrf_k": RRF_K,
        "encoder_version": index["encoder_version"],
        "records": records,
    }
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"已保存 {len(records)} 题：{output}")
    save_reports(result)


if __name__ == "__main__":
    main()