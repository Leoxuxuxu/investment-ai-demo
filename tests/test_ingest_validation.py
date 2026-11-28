from copy import deepcopy

import pytest

from src import practice_ingest_validation as ingest


@pytest.fixture
def batch():
    registry = {"DOC01": {"client_id": "C01", "source_id": "S01"}}
    base = {
        "document_id": "DOC01",
        "client_id": "C01",
        "source_id": "S01",
    }
    rows = [
        {**base, "chunk_id": "K01", "text": "金额必须核实。"},
        {**base, "chunk_id": "K01", "text": "金额可以直接入库。"},
        {**base, "chunk_id": "K02", "text": "日期必须有效。"},
        {**base, "chunk_id": "K03", "text": "   ", "source_id": "WRONG"},
    ]
    return rows, registry


def test_full_snapshot_rejects_whole_batch(batch):
    rows, registry = batch
    status, selected, errors = ingest.apply_policy(rows, registry, "full_snapshot")

    assert status == "rejected"
    assert selected == []
    assert {e["row"] for e in errors} == {1, 2, 4}


def test_partial_review_keeps_only_valid_rows(batch):
    rows, registry = batch
    before = deepcopy(rows)

    status, selected, errors = ingest.apply_policy(rows, registry, "partial_review")

    assert status == "partially_rejected"
    assert selected == [rows[2]]
    assert rows == before
    assert {(e["row"], e["code"]) for e in errors} == {
        (1, "DUPLICATE_ID"),
        (2, "DUPLICATE_ID"),
        (4, "SOURCE_MISMATCH"),
        (4, "EMPTY_TEXT"),
    }


@pytest.mark.parametrize("reverse", [False, True])
def test_conflict_never_picks_a_winner(batch, reverse):
    rows, registry = batch
    conflict = rows[:2]
    if reverse:
        conflict.reverse()

    status, selected, errors = ingest.apply_policy(
        conflict, registry, "partial_review"
    )

    assert status == "rejected"
    assert selected == []
    assert [e["code"] for e in errors] == ["DUPLICATE_ID", "DUPLICATE_ID"]


def test_clean_snapshot_can_proceed(batch):
    rows, registry = batch
    clean = [rows[2]]

    status, selected, errors = ingest.apply_policy(clean, registry, "full_snapshot")

    assert status == "accepted"
    assert selected == clean
    assert errors == []