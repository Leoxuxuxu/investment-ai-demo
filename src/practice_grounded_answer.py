import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "outputs/hybrid_demo/results.json"
CHUNKS = ROOT / "outputs/chunking/chunks_v2.json"


def reply(status, conclusion, *, evidence=None, unconfirmed=None):
    return {
        "status": status,
        "conclusion": conclusion,
        "evidence": evidence or [],
        "unconfirmed": unconfirmed or [],
    }


def validate_citations(result, hits, originals, *, allowed_clients, client_id):
    if client_id not in allowed_clients:
        raise PermissionError("无权查询该客户")

    status = result["status"]
    citations = result["evidence"]

    if status in {"insufficient_evidence", "needs_clarification"}:
        if citations:
            raise ValueError("拒答或澄清结果不应附带支持结论的引用")
        return

    if status != "answered" or not citations:
        raise ValueError("成功回答必须包含证据")

    retrieved = {hit["chunk_id"]: hit for hit in hits}

    for citation in citations:
        chunk_id = citation["chunk_id"]
        if chunk_id not in retrieved or chunk_id not in originals:
            raise ValueError("引用不在本次检索结果或原始资料中")

        hit = retrieved[chunk_id]
        original = originals[chunk_id]

        if hit["client_id"] != client_id or original["client_id"] != client_id:
            raise PermissionError("引用属于其他客户")

        if (
            citation["source_id"] != original["source_id"]
            or citation["paragraph_number"] != original["paragraph_number"]
            or citation["quote"] != original["text"]
            or hit["source_id"] != original["source_id"]
            or hit["text"] != original["text"]
        ):
            raise ValueError("引用的来源、段号或原文不一致")


def answer(question, hits, originals, *, allowed_clients,
           client_id=None, month=None, requires_month=False):
    # allowed_clients 由服务端提供，client_id 是本次查询指定的客户。
    if client_id is None:
        if len(allowed_clients) == 1:
            client_id = next(iter(allowed_clients))
        elif allowed_clients:
            return reply(
                "needs_clarification", "请问要查询哪位客户的资料？",
                unconfirmed=["目标客户"],
            )

    if client_id not in allowed_clients:
        raise PermissionError("无权查询该客户")

    if requires_month and not month:
        return reply(
            "needs_clarification", "请问要查询哪个月份？请使用 YYYY-MM。",
            unconfirmed=["目标月份"],
        )

    # 只遍历本次返回的 hits。用原始分块核对归属、来源、正文并补回段号。
    # originals 只作回查，不能用它另找一条未被检索到的证据。
    for hit in hits:
        chunk = originals[hit["chunk_id"]]
        if chunk["client_id"] != client_id or hit["client_id"] != client_id:
            raise PermissionError("检索结果中含有非目标客户的分块")
        if (hit["source_id"], hit["text"]) != (chunk["source_id"], chunk["text"]):
            raise ValueError("候选的来源或原文与原始分块不一致")

    # 当前规则块没有业务月份；月度事实需要带日期的报告作为证据。
    asks_about_empty_amount = any(
        term in question for term in ("金额为空", "空金额")
    )
    if asks_about_empty_amount and not requires_month:
        for hit in hits:
            chunk = originals[hit["chunk_id"]]
            text = chunk["text"]
            if text.startswith("空金额："):
                return reply(
                    "answered",
                    text.removeprefix("空金额："),
                    evidence=[{
                        "chunk_id": chunk["chunk_id"],
                        "source_id": chunk["source_id"],
                        "paragraph_number": chunk["paragraph_number"],
                        "quote": text,
                    }],
                )

    return reply(
        "insufficient_evidence",
        "当前检索到的资料无法确认该问题。",
        unconfirmed=[question],
    )


def main():
    run = json.loads(RESULTS.read_text(encoding="utf-8"))
    questions = {q["id"]: q for q in run["questions"]}
    chunks = json.loads(CHUNKS.read_text(encoding="utf-8"))
    originals = {c["chunk_id"]: c for c in chunks}

    # 只传问题和检索候选。gold_evidence 留给评测阶段。
    q01, q20 = questions["Q01"], questions["Q20"]
    cases = [
        ("有证据", q01["question"], q01["fused_hits"],
         {"allowed_clients": {"C01"}, "client_id": "C01"}),
        ("有候选但缺保存年限", q20["question"], q20["fused_hits"],
         {"allowed_clients": {"C02"}, "client_id": "C02"}),
        ("完全没有候选", q01["question"], [],
         {"allowed_clients": {"C01"}, "client_id": "C01"}),
        ("客户不清楚", q01["question"], [],
         {"allowed_clients": {"C01", "C02"}}),
        ("月份不清楚", "申购金额是多少？", [],
         {"allowed_clients": {"C01"}, "requires_month": True}),
    ]

    for name, question, hits, options in cases:
        result = answer(question, hits, originals, **options)
        clients = options["allowed_clients"]
        target = options.get("client_id")
        if target is None and len(clients) == 1:
            target = next(iter(clients))

        if target is not None:
            validate_citations(
                result, hits, originals,
                allowed_clients=clients, client_id=target,
            )
        print(name)
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()