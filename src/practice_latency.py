import csv
import hashlib
import json
import platform
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter_ns

from src import practice_hybrid_retrieval as hybrid
from src.practice_chunking import chunk_by_rule
from src.practice_grounded_answer import answer, validate_citations
from src.practice_vector_retrieval import build_index, encoder_config
from src.services.permissions import allowed_client_ids


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "rag_demo"
OUT = ROOT / "outputs" / "latency_demo"

# 用函数的代码对象识别真实调用，避免根据题目类型猜次数。
TRACKED = {
    hybrid.keyword_search.__code__: "keyword_calls",
    hybrid.search_vectors.__code__: "vector_calls",
    hybrid.fuse.__code__: "fusion_calls",
    answer.__code__: "answer_calls",
    validate_citations.__code__: "citation_check_calls",
}


def run_one(q, chunks, index, originals):
    user = q["user_id"]
    client = q["client_id"]
    question = q["question"]

    found = hybrid.retrieve_for_user(chunks, index, question, user, client)
    if found["retrieval_status"] == "forbidden":
        return "forbidden"

    hits = found["fused_hits"]
    allowed = allowed_client_ids(user)
    result = answer(
        question, hits, originals, allowed_clients=allowed, client_id=client
    )
    validate_citations(
        result, hits, originals, allowed_clients=allowed, client_id=client
    )
    return result["status"]


def count_one(q, chunks, index, originals):
    counts = Counter()

    def record_call(frame, event, arg):
        if event == "call":
            name = TRACKED.get(frame.f_code)
            if name:
                counts[name] += 1

    previous = sys.getprofile()
    sys.setprofile(record_call)
    try:
        status = run_one(q, chunks, index, originals)
    finally:
        sys.setprofile(previous)

    return status, {name: counts[name] for name in TRACKED.values()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    question_path = DATA / "eval_questions_v1.csv"
    document_path = DATA / "chunking_documents.json"

    with question_path.open(encoding="utf-8-sig", newline="") as f:
        questions = list(csv.DictReader(f))
    if len(questions) != 40 or len({q["id"] for q in questions}) != 40:
        raise ValueError("需要 40 个不同题号")

    documents = json.loads(document_path.read_text(encoding="utf-8"))
    chunks = [chunk for doc in documents for chunk in chunk_by_rule(doc)]
    originals = {chunk["chunk_id"]: chunk for chunk in chunks}
    index = build_index(chunks)

    config = {
        "machine_label": "本机 Windows 学习环境",
        "os": platform.platform(),
        "processor": platform.processor(),
        "python": sys.version,
        "encoder": encoder_config(),
        "top_k_per_channel": hybrid.TOP_K,
        "rrf_k": hybrid.RRF_K,
        "document_count": len(documents),
        "chunk_count": len(chunks),
        "documents_sha256": hashlib.sha256(document_path.read_bytes()).hexdigest(),
        "questions_sha256": hashlib.sha256(question_path.read_bytes()).hexdigest(),
        "cold_start": False,
        "warmup_requests": len(questions),
        "timed_requests": len(questions),
        "counting_replay_requests": len(questions),
        "token_source": "本地模拟流程，无服务商 usage，未使用 tokenizer 估算",
        "input_tokens": None,
        "output_tokens": None,
    }

    # 第一轮：预热，不计入结果。
    for q in questions:
        run_one(q, chunks, index, originals)

    # 第二轮：只计时。CSV 写入在计时结束后进行。
    rows = []
    for q in questions:
        start = perf_counter_ns()
        status = run_one(q, chunks, index, originals)
        elapsed_ms = (perf_counter_ns() - start) / 1_000_000
        rows.append({
            "id": q["id"],
            "split": q["split"],
            "user_id": q["user_id"],
            "client_id": q["client_id"],
            "status": status,
            "latency_ms": round(elapsed_ms, 6),
        })

    # 第三轮：相同请求单独重放，记录实际函数调用次数。
    for q, row in zip(questions, rows, strict=True):
        status, counts = count_one(q, chunks, index, originals)
        if status != row["status"]:
            raise RuntimeError(f"{q['id']} 两轮状态不同，请检查后再比较")
        row.update(counts)
        row["external_model_calls"] = 0  # 当前代码路径全部在本地执行

    with (OUT / "requests.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

    (OUT / "config.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"完成 {len(rows)} 道题，输出目录：{OUT}")
    print("状态分布：", dict(Counter(r["status"] for r in rows)))
    print("各函数调用总数：", {
        name: sum(r[name] for r in rows) for name in TRACKED.values()
    })


if __name__ == "__main__":
    main()