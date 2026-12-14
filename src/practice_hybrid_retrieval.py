import csv
import json
import re
from pathlib import Path

from src.practice_vector_retrieval import build_index, expand_date_query, search_vectors
from src.services.permissions import can_access_client


ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "data/rag_demo/hybrid_questions.csv"
CHUNKS = ROOT / "outputs/chunking/chunks_v2.json"
OUTPUT = ROOT / "outputs/hybrid_demo/results.json"

TOP_K = 3
RRF_K = 60


def bigrams(text):
    terms = set()
    for word in re.findall(r"[\u4e00-\u9fff]+|[a-z0-9]+", text.casefold()):
        if len(word) == 1:
            terms.add(word)
        else:
            for i in range(len(word) - 1):
                terms.add(word[i:i + 2])
    return terms


def keyword_search(chunks, question, allowed):
    query_terms = bigrams(expand_date_query(question))

    # 对金额正负号相关问题进行关键词扩展
    if any(word in question for word in ("负号", "金额符号", "符号规则")):
        query_terms.update(bigrams("负金额 负号"))

    hits = []

    for chunk in chunks:
        if chunk["client_id"] not in allowed:
            continue
        score = len(query_terms & bigrams(chunk["text"]))
        if score:
            hits.append({**chunk, "score": score})

    hits.sort(key=lambda hit: (-hit["score"], hit["chunk_id"]))
    return hits[:TOP_K]


def fuse(keyword_hits, vector_hits):
    merged = {}

    for channel, hits in [("keyword", keyword_hits), ("vector", vector_hits)]:
        for rank, hit in enumerate(hits, start=1):
            chunk_id = hit["chunk_id"]
            if chunk_id not in merged:
                merged[chunk_id] = {
                    "chunk_id": chunk_id,
                    "client_id": hit["client_id"],
                    "source_id": hit["source_id"],
                    "text": hit["text"],
                    "rrf_score": 0.0,
                    "channels": {},
                }

            item = merged[chunk_id]
            if channel in item["channels"]:
                continue
            item["channels"][channel] = {"rank": rank, "score": hit["score"]}
            item["rrf_score"] += 1 / (RRF_K + rank)

    return sorted(
        merged.values(),
        key=lambda item: (-item["rrf_score"], item["chunk_id"]),
    )


def retrieve_for_user(chunks, index, question, user_id, client_id):
    """先核对用户权限，再在本次指定客户范围内执行两路检索。"""
    if not can_access_client(user_id, client_id):
        return {
            "retrieval_status": "forbidden",
            "keyword_hits": [], "vector_status": "not_run",
            "vector_hits": [], "fused_hits": [],
        }

    scope = {client_id}
    keyword_hits = keyword_search(chunks, question, scope)
    vector = search_vectors(index, question, allowed_client_ids=scope, top_k=TOP_K)
    return {
        "retrieval_status": "searched",
        "keyword_hits": keyword_hits,
        "vector_status": vector["status"],
        "vector_hits": vector["results"],
        "fused_hits": fuse(keyword_hits, vector["results"]),
    }


def main():
    chunks = json.loads(CHUNKS.read_text(encoding="utf-8"))
    index = build_index(chunks)

    with QUESTIONS.open(encoding="utf-8-sig", newline="") as file:
        questions = list(csv.DictReader(file))

    if len(questions) != 20 or len({q["id"] for q in questions}) != 20:
        raise ValueError("题集应包含20个不同的问题编号")

    records = []
    for q in questions:
        result = retrieve_for_user(chunks, index, q["question"], q["user_id"], q["client_id"])
        if result["retrieval_status"] == "forbidden":
            records.append({**q, "gold_evidence": [], **result})
            print(f"{q['id']} | forbidden")
            continue
        gold = [
            chunk for chunk in chunks
            if chunk["client_id"] == q["client_id"]
            and chunk["rule_id"] == q["gold_rule"]
        ]
        if q["gold_rule"] and len(gold) != 1:
            raise ValueError(f"{q['id']} 的标准证据无法唯一定位")

        records.append({
            **q,
            "gold_evidence": gold,
            **result,
        })
        print(
            f"{q['id']} | 关键词 {len(result['keyword_hits'])} | "
            f"向量 {len(result['vector_hits'])} | 融合去重后 {len(result['fused_hits'])}"
        )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps({
            "candidate_depth_per_channel": TOP_K,
            "rrf_k": RRF_K,
            "encoder_version": index["encoder_version"],
            "questions": records,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"已保存 {len(records)} 题：{OUTPUT}")


if __name__ == "__main__":
    main()