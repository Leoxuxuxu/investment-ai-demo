from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from src.api import routes
from src.app import app
from src.practice_m2_evaluation import evaluate_one, load_knowledge, load_questions
from src.practice_offline_retrieval import retrieve
from src.practice_vector_retrieval import expand_date_query
from src.services.permissions import USER_PERMISSIONS


@pytest.mark.parametrize("question", [
    "2026-02-30符合年月日的外形，可以接受吗？",
    "2028/2/29能填吗？", "2026年4月31日有效吗？", "年月日怎么写？",
])
def test_date_rule(question):
    chunks, _, index = load_knowledge()
    _, hits = retrieve(question, "user_a", "C01", chunks, index)
    assert hits[0]["chunk_id"] == "RULEDOC01:rule:p002:r001"
    assert set(hits[0]["channels"]) == {"keyword", "vector"}


def test_month_and_amount_are_not_dates():
    query = "2026-07 的金额为 -120"
    assert expand_date_query(query) == query


def test_permission_changes_apply_to_api_and_evaluation(monkeypatch, authenticated_user_a):
    data = load_knowledge()
    q = next(q for q in load_questions("dev") if q["id"] == "E17")
    q = {**q, "user_id": "user_a"}
    body = {"client_id": "C02", "question": q["question"]}
    generate = Mock(return_value={
        "status": "insufficient_evidence", "conclusion": "测试", "evidence": []
    })
    monkeypatch.setattr(routes, "live_answer", generate)
    with TestClient(app) as client:
        for allowed in (False, True, False):
            clients = {"C01", "C02"} if allowed else {"C01"}
            monkeypatch.setitem(USER_PERMISSIONS["user_a"], "client_ids", clients)
            result = evaluate_one(q, *data, "mock")
            response = client.post("/rag/ask", json=body)
            if allowed:
                assert result["retrieval_status"] == "searched"
                assert result["retrieved_ids"]
                assert response.status_code == 200
                generate.assert_called_once()
                hits = generate.call_args.args[1]
                assert hits and all(hit["client_id"] == "C02" for hit in hits)
                generate.reset_mock()
            else:
                assert result["actual_status"] == "forbidden"
                assert response.status_code == 403
                generate.assert_not_called()
