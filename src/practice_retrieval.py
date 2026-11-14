import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "rag_baseline.json"

KEYWORDS = [
    "申购",
    "赎回",
    "金额为空",
    "期末市值",
    "现金流",
]


def extract_terms(question: str) -> set[str]:
    """提取客户ID、账户ID、日期及少量业务关键词。"""
    terms = set(
        re.findall(
            r"\b[CАA][0-9]{2}\b|\b[0-9]{4}-[0-9]{2}-[0-9]{2}\b",
            question,
        )
    )

    for keyword in KEYWORDS:
        if keyword in question:
            terms.add(keyword)

    return terms


def search(question: str, documents: list[dict], top_k: int = 3) -> list[dict]:
    """按命中词数量排序；不使用标准答案。"""
    terms = extract_terms(question)
    matches = []

    for document in documents:
        text = f"{document['title']} {document['content']}"
        score = sum(term in text for term in terms)

        if score > 0:
            matches.append({
                "source_id": document["source_id"],
                "score": score,
                "content": document["content"],
            })

    # 分数相同时按来源编号排序，保证重复运行结果稳定。
    matches.sort(key=lambda item: (-item["score"], item["source_id"]))
    return matches[:top_k]


def main():
    config = json.loads(
        CONFIG_PATH.read_text(encoding="utf-8")
    )

    documents_path = ROOT / config["documents_path"]
    questions_path = ROOT / config["questions_path"]
    output_path = ROOT / config["output_path"]
    top_k = config["top_k"]

    # 本次基线固定检查 Top1 和 Top3。
    if top_k != 3:
        raise ValueError("当前基线要求 top_k 为 3")

    documents = json.loads(
        documents_path.read_text(encoding="utf-8")
    )
    questions = json.loads(
        questions_path.read_text(encoding="utf-8")
    )

    results = []

    for case in questions:
        retrieved = search(
            case["question"],
            documents,
            top_k=top_k,
        )

        source_ids = [
            item["source_id"] for item in retrieved
        ]
        expected = set(case["expected_source_ids"])

        top1_hit = bool(source_ids) and source_ids[0] in expected
        top3_hit = bool(expected.intersection(source_ids))

        results.append({
            "question_id": case["question_id"],
            "question": case["question"],
            "expected_source_ids": case["expected_source_ids"],
            "expected_evidence": case["expected_evidence"],
            "top1_hit": top1_hit,
            "top3_hit": top3_hit,
            "retrieved": retrieved,
        })

        print(
            f"{case['question_id']} | 返回：{source_ids} "
            f"| Top1命中：{top1_hit} | Top3命中：{top3_hit}"
        )

    total = len(results)
    top1_count = sum(item["top1_hit"] for item in results)
    top3_count = sum(item["top3_hit"] for item in results)

    output = {
        "method": config["method"],
        "config": config,
        "document_count": len(documents),
        "question_count": total,
        "top1_hit_count": top1_count,
        "top3_hit_count": top3_count,
        "results": results,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"\nTop1：{top1_count}/{total}")
    print(f"Top3：{top3_count}/{total}")
    print(f"结果已保存：{output_path}")


if __name__ == "__main__":
    main()