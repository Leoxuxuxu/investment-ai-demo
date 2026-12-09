import pytest
from fastapi.testclient import TestClient
from src.app import app
from src.services.uploads import MAX_UPLOAD_BYTES

HEADER = b"client_id,account_id,date,amount\n"


@pytest.mark.parametrize("filename,content,mime,status", [
    ("valid.csv", HEADER + b"C01,A01,2026-07-01,-200\n", "text/csv", 200),
    ("missing.csv", b"client_id,account_id,date\nC01,A01,2026-07-01\n", "text/csv", 400),
    ("bad.txt", HEADER, "text/plain", 415),
    ("large.csv", b"x" * (MAX_UPLOAD_BYTES + 1), "text/csv", 413),
    ("empty.csv", b"", "text/csv", 400),
    ("bad.csv", b"\xff\xfe", "text/csv", 400),
    ("bad.csv", HEADER, "image/png", 415),
    ("short.csv", HEADER + b"C01,A01,2026-07-01\n", "text/csv", 400),
], ids=["valid", "missing-column", "wrong-extension", "oversize", "empty", "bad-encoding", "bad-mime", "short-row"])
def test_upload_validation(
    filename,
    content,
    mime,
    status,
    authenticated_user_a,
):
    with TestClient(app) as client:
        response = client.post(
            "/uploads",
            data={"client_id": "C01"},
            files={"file": (filename, content, mime)},
        )
    assert response.status_code == status
    body = response.json()
    if status == 200:
        assert body["clean_count"] == 1
        assert body["clean"][0]["amount"] == "-200"
    else:
        assert body["request_id"] == response.headers["X-Request-ID"]
        assert body["code"] == f"HTTP_{status}"
        assert body["message"] != "请求未能完成"


def test_rows_cleaned_and_errors_reported(authenticated_user_a):
    content = HEADER + b"C01,A01,2026-07-01,10\nC01,A01,2026-07-01,10\nC01,A01,bad,20\nC01,A01,2026-07-02,\n"
    with TestClient(app) as client:
        response = client.post(
            "/uploads",
            data={"client_id": "C01"},
            files={"file": ("rows.csv", content, "text/csv")},
        )
    assert response.status_code == 200
    body = response.json()
    assert (body["total_rows"], body["clean_count"], body["error_count"]) == (4, 1, 3)
    assert {e["reason"] for e in body["errors"]} == {"重复记录", "日期无效", "金额为空"}


def test_demo_sample_download_and_upload(authenticated_user_a):
    with TestClient(app) as client:
        assert 'href="/demo/samples/c01.csv"' in client.get("/demo").text
        sample = client.get("/demo/samples/c01.csv")
        assert sample.status_code == 200
        response = client.post("/uploads", data={"client_id": "C01"},
                               files={"file": ("c01.csv", sample.content, "text/csv")})
        assert response.status_code == 200
        result = response.json()
        assert (result["total_rows"], result["clean_count"], result["error_count"]) == (4, 2, 2)
