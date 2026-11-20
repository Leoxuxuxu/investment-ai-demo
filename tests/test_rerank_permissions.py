import json

import pytest

from src.practice_hybrid_retrieval import CHUNKS, keyword_search, fuse
from src.practice_vector_retrieval import build_index, search_vectors
from src.practice_reranking import rank_candidates


QUESTION = "市值和期间现金流能混用吗"
C02_EVIDENCE = "RULEDOC02:rule:p002:r002"


@pytest.fixture
def chunks():
    return json.loads(CHUNKS.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "allowed",
    [{"C02"}, {"C01"}, set()],
    ids=["authorized-c02", "only-c01", "no-permissions"],
)
@pytest.mark.parametrize("enabled", [False, True], ids=["off", "on"])
def test_permissions_and_sources(chunks, allowed, enabled):
    originals = {chunk["chunk_id"]: chunk for chunk in chunks}
    target = originals[C02_EVIDENCE]
    assert target["client_id"] == "C02"
    assert target["rule_id"] == "R03"

    # 同一份问题文本。模拟服务端提供的权限独立传入。
    keyword_hits = keyword_search(chunks, QUESTION, allowed)
    vector_hits = search_vectors(
        build_index(chunks),
        QUESTION,
        allowed_client_ids=allowed,
    )["results"]

    candidates = fuse(keyword_hits, vector_hits)
    final_hits = rank_candidates(QUESTION, candidates, enabled)

    # 两路候选、融合结果、最终返回分别核对。
    # 这样即使末端恰好排除了越权块，也能发现上游泄漏。
    for stage in (keyword_hits, vector_hits, candidates, final_hits):
        for hit in stage:
            original = originals[hit["chunk_id"]]
            assert original["client_id"] in allowed
            assert hit["client_id"] == original["client_id"]
            assert hit["source_id"] == original["source_id"]
            assert hit["text"] == original["text"]

    final_ids = [hit["chunk_id"] for hit in final_hits]
    if allowed == {"C02"}:
        assert C02_EVIDENCE in final_ids
    else:
        assert C02_EVIDENCE not in final_ids

    if not allowed:
        assert final_hits == []