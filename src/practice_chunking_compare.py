import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "outputs" / "chunking"

KEYWORDS = [
    "金额为空",
    "负金额",
    "市值",
    "现金流",
    "上传",
    "无权访问",
]

TOP_K = 3


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def retrieve(
    question: str,
    chunks: list[dict],
    allowed_client_id: str,
) -> list[dict]:
    """先限定客户范围，再按关键词命中数量排序。"""
    terms = [
        word for word in KEYWORDS
        if word in question
    ]

    matches = []

    for chunk in chunks:
        if chunk["client_id"] != allowed_client_id:
            continue

        score = sum(
            term in chunk["text"] for term in terms
        )

        if score > 0:
            matches.append({
                **chunk,
                "score": score,
            })

    matches.sort(
        key=lambda item: (-item["score"], item["chunk_id"])
    )

    return matches[:TOP_K]


def evidence_matches(chunk: dict, case: dict) -> bool:
    """结果必须属于正确客户、来源，并包含完整标准证据。"""
    return (
        chunk["client_id"] == case["client_id"]
        and chunk["source_id"] == case["source_id"]
        and case["expected_evidence"] in chunk["text"]
    )


def compare_one(
    version: str,
    chunks: list[dict],
    case: dict,
) -> dict:
    results = retrieve(
        question=case["question"],
        chunks=chunks,
        allowed_client_id=case["client_id"],
    )

    top1_hit = (
        bool(results)
        and evidence_matches(results[0], case)
    )

    top3_hit = any(
        evidence_matches(chunk, case)
        for chunk in results
    )

    # 检查分块集合中是否存在完整标准证据。
    # 不等于自动证明所有原文都没有被截断。
    evidence_preserved = any(
        evidence_matches(chunk, case)
        for chunk in chunks
    )

    cross_client_count = sum(
        chunk["client_id"] != case["client_id"]
        for chunk in results
    )

    return {
        "version": version,
        "question_id": case["question_id"],
        "question": case["question"],
        "allowed_client_id": case["client_id"],
        "expected_source_id": case["source_id"],
        "expected_evidence": case["expected_evidence"],
        "evidence_preserved": evidence_preserved,
        "top1_hit": top1_hit,
        "top3_hit": top3_hit,
        "cross_client_count": cross_client_count,
        "returned_count": len(results),
        "returned_characters": sum(
            len(chunk["text"]) for chunk in results
        ),
        "retrieved": results,
    }


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    versions = {
        "v1_paragraph": read_json(
            OUTPUT_DIR / "paragraph_chunks.json"
        ),
        "v2_rule": read_json(
            OUTPUT_DIR / "rule_chunks.json"
        ),
    }

    questions = read_json(
        ROOT / "data" / "rag_demo" / "chunking_questions.json"
    )

    if not questions:
        raise ValueError("问题集不能为空")

    # 保存明确版本名，便于后续检查与比较。
    save_json(
        OUTPUT_DIR / "chunks_v1.json",
        versions["v1_paragraph"],
    )
    save_json(
        OUTPUT_DIR / "chunks_v2.json",
        versions["v2_rule"],
    )

    records = []
    summaries = {}

    for version, chunks in versions.items():
        if not chunks:
            raise ValueError(f"{version}没有分块")

        current = [
            compare_one(version, chunks, case)
            for case in questions
        ]
        records.extend(current)

        summaries[version] = {
            "chunk_count": len(chunks),
            "question_count": len(questions),
            "top1_hits": sum(x["top1_hit"] for x in current),
            "top3_hits": sum(x["top3_hit"] for x in current),
            "preserved_evidence_count": sum(
                x["evidence_preserved"] for x in current
            ),
            "cross_client_count": sum(
                x["cross_client_count"] for x in current
            ),
            "mean_returned_characters": round(
                sum(x["returned_characters"] for x in current)
                / len(current),
                2,
            ),
        }

    save_json(
        OUTPUT_DIR / "comparison_results.json",
        {
            "parameters": {
                "top_k": TOP_K,
                "keywords": KEYWORDS,
                "scoring": "one point per matched keyword",
                "tie_break": "chunk_id ascending",
                "client_filter": "before ranking",
                "overlap": 0,
                "length_limit": None,
                "v1_boundary": "blank line",
                "v2_boundary": "explicit rule marker within paragraph",
            },
            "summary": summaries,
            "results": records,
        },
    )

    lines = [
        "# 分块检索实测对比",
        "",
        "| 方案 | 问题 | 完整证据保留 | Top1 | Top3 | 跨客户结果数 | 返回字符数 |",
        "|---|---|---|---|---|---|---|",
    ]

    for item in records:
        lines.append(
            f"| {item['version']} "
            f"| {item['question_id']} "
            f"| {item['evidence_preserved']} "
            f"| {item['top1_hit']} "
            f"| {item['top3_hit']} "
            f"| {item['cross_client_count']} "
            f"| {item['returned_characters']} |"
        )

    (OUTPUT_DIR / "comparison_table.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    print(json.dumps(summaries, ensure_ascii=False, indent=2))
    print(f"\n结果目录：{OUTPUT_DIR}")


if __name__ == "__main__":
    main()