import json

import pytest

from src.practice_grounded_answer import (
    CHUNKS, RESULTS, answer, validate_citations,
)


@pytest.fixture
def data():
    chunks = json.loads(CHUNKS.read_text(encoding="utf-8"))
    run = json.loads(RESULTS.read_text(encoding="utf-8"))
    originals = {c["chunk_id"]: c for c in chunks}
    questions = {q["id"]: q for q in run["questions"]}
    return originals, questions


def test_answer_with_evidence(data):
    originals, questions = data
    q = questions["Q01"]
    options = {"allowed_clients": {"C01"}, "client_id": "C01"}

    result = answer(q["question"], q["fused_hits"], originals, **options)
    assert result["status"] == "answered"
    assert result["conclusion"] == "金额为空时记录异常，不得自动改成零。"
    assert result["unconfirmed"] == []
    assert [c["chunk_id"] for c in result["evidence"]] == [
        "RULEDOC01:rule:p001:r001"
    ]
    validate_citations(result, q["fused_hits"], originals, **options)


def test_no_answer_despite_candidates(data):
    originals, questions = data
    q = questions["Q20"]
    options = {"allowed_clients": {"C02"}, "client_id": "C02"}

    assert q["fused_hits"]  # 确保测的是“有候选但无法回答”
    result = answer(q["question"], q["fused_hits"], originals, **options)
    assert result["status"] == "insufficient_evidence"
    assert result["evidence"] == []
    assert q["question"] in result["unconfirmed"]
    validate_citations(result, q["fused_hits"], originals, **options)


@pytest.mark.parametrize(
    "field,fake_value",
    [
        ("chunk_id", "MADE-UP-ID"),
        ("source_id", "FAKE-SOURCE"),
        ("paragraph_number", 999),
        ("quote", "金额为空时自动填零。"),
    ],
)
def test_fabricated_citation(data, field, fake_value):
    originals, questions = data
    q = questions["Q01"]
    options = {"allowed_clients": {"C01"}, "client_id": "C01"}

    simulated = answer(q["question"], q["fused_hits"], originals, **options)
    simulated["evidence"][0][field] = fake_value

    with pytest.raises(ValueError):
        validate_citations(simulated, q["fused_hits"], originals, **options)


def test_real_citation_missing_from_this_search(data):
    originals, questions = data
    q = questions["Q01"]
    options = {"allowed_clients": {"C01"}, "client_id": "C01"}
    simulated = answer(q["question"], q["fused_hits"], originals, **options)

    # 引用本身真实，但本次传给验证器的候选没有它。
    with pytest.raises(ValueError, match="本次检索"):
        validate_citations(simulated, [], originals, **options)


def test_unauthorized_client(data):
    originals, questions = data
    q = questions["Q20"]

    with pytest.raises(PermissionError):
        answer(
            q["question"], q["fused_hits"], originals,
            allowed_clients={"C01"}, client_id="C02",
        )


def test_foreign_hit_after_valid_hit(data):
    originals, questions = data
    q = questions["Q01"]
    foreign_hit = questions["Q20"]["fused_hits"][0]
    hits = [*q["fused_hits"], foreign_hit]

    with pytest.raises(PermissionError):
        answer(
            q["question"], hits, originals,
            allowed_clients={"C01"}, client_id="C01",
        )