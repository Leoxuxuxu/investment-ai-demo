import argparse
import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from src.services.permissions import allowed_client_ids

from src.practice_chunking import chunk_by_rule
from src.practice_vector_retrieval import build_index

from src.practice_offline_retrieval import (
    retrieve,
    score_evidence,
)

from src.practice_grounded_answer import (
    answer,
    validate_citations,
)

from src.practice_live_rag import RAGAnswer, live_answer


ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data" / "rag_demo"

QUESTION_FILE = DATA_DIR / "eval_questions_v1.csv"

DOCUMENT_FILE = DATA_DIR / "chunking_documents.json"

OUTPUT_DIR = ROOT / "outputs" / "m2"


def load_questions(split):
    with QUESTION_FILE.open(
        encoding="utf-8-sig",
        newline="",
    ) as file:
        questions = list(csv.DictReader(file))

    if len(questions) != 40:
        raise ValueError("评测集必须包含40道题")

    if len({q["id"] for q in questions}) != 40:
        raise ValueError("存在重复题目ID")

    selected = [
        q for q in questions
        if q["split"] == split
    ]

    expected_count = {
        "dev": 28,
        "holdout": 12,
    }

    if len(selected) != expected_count[split]:
        raise ValueError("评测集划分数量异常")

    return selected


def load_knowledge():
    documents = json.loads(
        DOCUMENT_FILE.read_text(encoding="utf-8")
    )

    chunks = []

    for document in documents:
        chunks.extend(chunk_by_rule(document))

    originals = {
        chunk["chunk_id"]: chunk
        for chunk in chunks
    }

    if len(originals) != len(chunks):
        raise ValueError("存在重复分块ID")

    index = build_index(chunks)

    return chunks, originals, index


def evaluate_one(q, chunks, originals, index, mode):
    question = q["question"]
    user_id = q["user_id"]
    client_id = q["client_id"]

    allowed_clients = allowed_client_ids(user_id)

    # 1. 执行检索
    retrieval_status, candidates = retrieve(
        question,
        user_id,
        client_id,
        chunks,
        index,
    )

    # 2. 初始化评测结果
    record = {
        "id": q["id"],
        "split": q["split"],
        "question": question,
        "client_id": client_id,
        "expected_status": q["expected_status"],
        "gold_answer": q["gold_answer"],
        "gold_evidence": q["gold_evidence"],
        "retrieval_status": retrieval_status,
        "actual_status": None,
        "conclusion": "",
        "evidence": [],
        "citation_check": "not_applicable",
        "answer_review": "待人工审核",
        "permission_api_check": "未验证",
    }

    # 3. 无权限时提前结束
    if retrieval_status == "forbidden":
        if candidates:
            raise PermissionError("越权请求返回了候选证据")

        record["actual_status"] = "forbidden"

        return record

    # 4. 根据候选ID获取原文
    hits = []

    for candidate in candidates:
        chunk = originals[candidate["chunk_id"]]

        if (
            chunk["client_id"] != client_id
            or candidate["client_id"] != client_id
            or client_id not in allowed_clients
        ):
            raise PermissionError("候选证据客户权限异常")

        hits.append(chunk)

    record["retrieved_ids"] = [
        hit["chunk_id"] for hit in hits
    ]

    # 5. 根据运行模式选择回答方式
    if mode == "live":
        result = live_answer(
            question,
            hits,
            allowed_clients=allowed_clients,
            client_id=client_id,
        )

    else:
        result = answer(
            question,
            hits,
            originals,
            allowed_clients=allowed_clients,
            client_id=client_id,
        )

    # 6. Pydantic验证
    validated = RAGAnswer.model_validate(result)

    result = validated.model_dump()

    record["actual_status"] = result["status"]
    record["conclusion"] = result["conclusion"]
    record["evidence"] = result["evidence"]

    # 7. 引用验证
    try:
        validate_citations(
            result,
            hits,
            originals,
            allowed_clients=allowed_clients,
            client_id=client_id,
        )

        if result["status"] == "answered":
            record["citation_check"] = "passed"

    except ValueError as error:
        record["citation_check"] = "failed"
        record["citation_error"] = str(error)

    # 8. 计算检索指标
    gold_ids = {
        item
        for item in q["gold_evidence"].split(";")
        if item
    }

    metrics = score_evidence(
        gold_ids,
        candidates,
    )

    record.update(metrics)

    return record


def save_results(records, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)

    json_path = output_dir / "answer_results.json"

    json_path.write_text(
        json.dumps(
            records,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    csv_path = output_dir / "answer_review.csv"

    fields = [
        "id",
        "split",
        "mode",
        "question",
        "client_id",
        "expected_status",
        "actual_status",
        "gold_answer",
        "conclusion",
        "gold_evidence",
        "evidence",
        "recall_at_k",
        "citation_check",
        "permission_api_check",
        "answer_review",
    ]

    with csv_path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields,
            extrasaction="ignore",
        )

        writer.writeheader()

        for record in records:
            row = record.copy()

            row["evidence"] = json.dumps(
                record["evidence"],
                ensure_ascii=False,
            )

            writer.writerow(row)

    print("JSON已保存：", json_path)
    print("审核表已保存：", csv_path)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--split",
        choices=["dev", "holdout"],
        default="dev",
    )

    parser.add_argument(
        "--mode",
        choices=["mock", "live"],
        default="mock",
        help="选择模拟模型或真实模型",
    )

    args = parser.parse_args()

    questions = load_questions(args.split)

    chunks, originals, index = load_knowledge()

    records = []

    for q in questions:
        try:
            record = evaluate_one(
                q,
                chunks,
                originals,
                index,
                args.mode,
            )

        except Exception as error:
            record = {
                "id": q["id"],
                "split": q["split"],
                "question": q["question"],
                "expected_status": q["expected_status"],
                "actual_status": "error",
                "error_type": type(error).__name__,
                "evidence": [],
                "answer_review": "未验证",
            }

        record["mode"] = args.mode
        records.append(record)

        print(
            f"{record['id']} | "
            f"预期：{record['expected_status']} | "
            f"实际：{record['actual_status']}"
        )

    # 汇总回答状态
    counts = Counter(
        record["actual_status"]
        for record in records
    )

    # 汇总Recall@3
    recalls = [
        r["recall_at_k"]
        for r in records
        if r.get("recall_at_k") is not None
    ]

    print("\n状态分布：", dict(counts))

    if recalls:
        print(
            f"平均Recall@3：{sum(recalls) / len(recalls):.2%}"
        )

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    output_dir = OUTPUT_DIR / args.mode / args.split / run_id

    save_results(records, output_dir)

    failed = any(
        r["actual_status"] == "error"
        or r.get("citation_check") == "failed"
        for r in records
    )

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()