import json
from copy import deepcopy

import pytest

from src import practice_incremental_sync as sync
from src.practice_vector_retrieval import search_vectors
from src.practice_hybrid_retrieval import keyword_search


TEXT_ID = "RULEDOC01:rule:p001:r001"
SOURCE_ID = "RULEDOC01:rule:p001:r002"
DELETE_ID = "RULEDOC02:rule:p003:r001"


@pytest.fixture
def snapshots():
    documents = json.loads(sync.INPUT_PATH.read_text(encoding="utf-8"))
    chunks = [
        chunk
        for document in documents
        for chunk in sync.chunk_by_rule(document)
    ]
    return sync.build_index(chunks), sync.prepare_changes(chunks)


def search(index, query, client_id):
    result = search_vectors(
        index,
        query,
        allowed_client_ids={client_id},
        top_k=len(index["records"]),
    )
    return result["results"]


def matching(records, chunk_id):
    return [row for row in records if row["chunk_id"] == chunk_id]


def test_deleted_rule_disappears(snapshots):
    old, updated = snapshots
    new, _, _ = sync.sync_index(old, updated)

    old_hits = keyword_search(old["records"], "报告导出", {"C02"})
    new_hits = keyword_search(new["records"], "报告导出", {"C02"})

    assert matching(old_hits, DELETE_ID)
    assert not matching(new_hits, DELETE_ID)
    assert not matching(new["records"], DELETE_ID)


def test_modified_rule_returns_only_new_text(snapshots):
    old, updated = snapshots
    new, _, _ = sync.sync_index(old, updated)

    old_hit, = matching(search(old, "金额为空", "C01"), TEXT_ID)
    expected = old_hit["text"] + " 请在异常报告中记录处理原因。"

    stored, = matching(new["records"], TEXT_ID)
    new_hit, = matching(search(new, "金额为空", "C01"), TEXT_ID)

    assert stored["text"] == expected
    assert new_hit["text"] == expected
    assert new_hit["text"] != old_hit["text"]


def test_metadata_change_reaches_search_results(snapshots):
    old, updated = snapshots
    new, changes, _ = sync.sync_index(old, updated)

    old_hit, = matching(search(old, "负现金流", "C01"), SOURCE_ID)
    new_hit, = matching(search(new, "负现金流", "C01"), SOURCE_ID)
    change, = matching(changes, SOURCE_ID)

    assert old_hit["source_id"] != new_hit["source_id"]
    assert new_hit["source_id"] == "RULESRC01-REV2"
    assert new_hit["text"] == old_hit["text"]
    assert change["vector_action"] == "reused"


def test_encoding_failure_preserves_searchable_old_index(snapshots, monkeypatch):
    old, updated = snapshots
    before = deepcopy(old)
    old_hits = search(old, "金额为空", "C01")
    assert matching(old_hits, TEXT_ID)

    real_embed = sync.embed_text
    calls = 0

    def fail_on_second_call(text):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("模拟编码失败")
        return real_embed(text)

    monkeypatch.setattr(sync, "embed_text", fail_on_second_call)

    with pytest.raises(RuntimeError, match="模拟编码失败"):
        sync.sync_index(old, updated)

    assert calls == 2
    assert old == before
    assert search(old, "金额为空", "C01") == old_hits


def test_repeat_sync_reuses_all_vectors(snapshots, monkeypatch):
    old, updated = snapshots
    first, _, _ = sync.sync_index(old, updated)

    def unexpected_embed(text):
        pytest.fail("重复同步不应再次调用编码器")

    monkeypatch.setattr(sync, "embed_text", unexpected_embed)
    second, changes, counts = sync.sync_index(first, updated)

    assert second == first
    assert counts["recomputed"] == 0
    assert counts["reused"] == 9
    assert counts["deleted"] == 0
    assert all(row["change"] == "unchanged" for row in changes)