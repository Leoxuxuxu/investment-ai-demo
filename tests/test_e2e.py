import csv
import io
import json
from decimal import Decimal
import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.app import app
from src.api.routes import get_current_user
from src.repositories.upload_batches import UploadBatch


def test_upload_database_permissions_and_report(
    authenticated_user_a,
    isolated_batch_db,
):
    """上传、清洗、入库、权限检查、报告导出。"""
    content = (
        "client_id,account_id,date,amount\n"
        "C01,A01,2026-07-01,100.50\n"
        "C01,A01,2026-07-02,-20.25\n"
        "C01,A01,bad-date,30\n"
        "C01,A01,2026-07-03,\n"
    ).encode("utf-8")

    with TestClient(app) as client:
        # 1. user_a 上传自己的客户记录。
        response = client.post(
            "/uploads",
            data={"client_id": "C01"},
            files={
                "file": ("e2e.csv", content, "text/csv")
            },
        )

        assert response.status_code == 200
        body = response.json()
        batch_id = body["batch_id"]

        assert batch_id
        assert (
            body["total_rows"],
            body["clean_count"],
            body["error_count"],
        ) == (4, 2, 2)

        # 2. 用新的数据库会话验证已经提交入库。
        with Session(isolated_batch_db) as session:
            count = session.scalar(
                select(func.count()).select_from(UploadBatch)
            )
            assert count == 1

            stored = session.get(UploadBatch, batch_id)
            assert stored is not None
            assert stored.client_id == "C01"

            saved = json.loads(stored.result_json)

        assert saved["clean_count"] == 2
        assert saved["error_count"] == 2

        assert [
            (
                row["client_id"],
                row["account_id"],
                row["date"],
                Decimal(row["amount"]),
            )
            for row in saved["clean"]
        ] == [
            ("C01", "A01", "2026-07-01", Decimal("100.50")),
            ("C01", "A01", "2026-07-02", Decimal("-20.25")),
        ]

        # 3. 同一批次，user_b不能下载C01报告。
        app.dependency_overrides[get_current_user] = (
            lambda: {"username": "user_b"}
        )

        denied = client.get(f"/reports/{batch_id}")
        assert denied.status_code == 403
        assert "content-disposition" not in denied.headers
        assert "bad-date" not in denied.text

        # 4. 切回user_a，可以查询自己的账户并导出报告。
        app.dependency_overrides[get_current_user] = (
            lambda: {"username": "user_a"}
        )

        assert client.get("/accounts/A01").status_code == 200
        assert client.get("/accounts/A02").status_code == 403

        report = client.get(f"/reports/{batch_id}")
        assert report.status_code == 200
        assert "text/csv" in report.headers["content-type"]
        assert batch_id in report.headers["content-disposition"]

        text = report.content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        assert reader.fieldnames == [
            "row", "client_id", "account_id", "date", "amount", "reason"
        ]
        rows = list(reader)

        assert len(rows) == 2
        assert [
            (
                row["client_id"],
                row["account_id"],
                row["date"],
                row["amount"],
                row["reason"],
            )
            for row in rows
        ] == [
            ("C01", "A01", "bad-date", "30", "日期无效"),
            ("C01", "A01", "2026-07-03", "", "金额为空"),
        ]

    output_dir = (
        Path(__file__).resolve().parents[1]
        / "outputs"
        / "e2e"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    (output_dir / "final_errors.csv").write_bytes(
        report.content
    )

    (output_dir / "result.json").write_text(
        json.dumps(
            {
                "batch_id": batch_id,
                "total_rows": body["total_rows"],
                "clean_count": body["clean_count"],
                "error_count": body["error_count"],
                "report_status": report.status_code,
                "report_rows": len(rows),
                "database": "temporary SQLite",
                "authentication": "dependency override",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


HEADER = b"client_id,account_id,date,amount\n"


def count_batches(engine):
    with Session(engine) as session:
        return session.scalar(
            select(func.count()).select_from(UploadBatch)
        )


@pytest.mark.parametrize(
    "target_client,content,expected_status",
    [
        (
            "C01",
            b"client_id,account_id,date\n"
            b"C01,A01,2026-07-01\n",
            400,
        ),
        (
            "C02",
            HEADER + b"C02,A02,2026-07-01,100\n",
            403,
        ),
        (
            "C01",
            HEADER
            + b"C01,A01,2026-07-01,100\n"
            + b"C02,A02,bad-date,200\n",
            403,
        ),
    ],
    ids=[
        "missing-required-column",
        "unauthorized-client",
        "cross-client-error-row",
    ],
)
def test_rejected_upload_has_no_batch(
    authenticated_user_a,
    isolated_batch_db,
    target_client,
    content,
    expected_status,
):
    """坏文件或越权上传，不产生批次或下载响应。"""
    with TestClient(app) as client:
        response = client.post(
            "/uploads",
            data={"client_id": target_client},
            files={
                "file": ("rejected.csv", content, "text/csv")
            },
        )

    assert response.status_code == expected_status
    assert "batch_id" not in response.json()
    assert "content-disposition" not in response.headers
    assert count_batches(isolated_batch_db) == 0


def test_duplicate_upload_does_not_insert_again(
    authenticated_user_a,
    isolated_batch_db,
):
    """重复提交返回409，原批次及其报告仍然有效。"""
    content = (
        HEADER
        + b"C01,A01,2026-07-01,100.50\n"
        + b"C01,A01,bad-date,30\n"
    )

    with TestClient(app) as client:
        first = client.post(
            "/uploads",
            data={"client_id": "C01"},
            files={
                "file": ("first.csv", content, "text/csv")
            },
        )

        assert first.status_code == 200
        batch_id = first.json()["batch_id"]
        assert count_batches(isolated_batch_db) == 1

        # 换文件名但内容相同，仍属于重复批次。
        second = client.post(
            "/uploads",
            data={"client_id": "C01"},
            files={
                "file": ("renamed.csv", content, "text/csv")
            },
        )

        assert second.status_code == 409
        assert "batch_id" not in second.json()
        assert count_batches(isolated_batch_db) == 1

        # 第二次失败没有破坏第一次保存的数据。
        with Session(isolated_batch_db) as session:
            saved = session.get(UploadBatch, batch_id)
            assert saved is not None
            payload = json.loads(saved.result_json)

        assert payload["clean_count"] == 1
        assert payload["error_count"] == 1
        assert Decimal(
            payload["clean"][0]["amount"]
        ) == Decimal("100.50")

        report = client.get(f"/reports/{batch_id}")
        assert report.status_code == 200

        rows = list(
            csv.DictReader(
                io.StringIO(
                    report.content.decode("utf-8-sig")
                )
            )
        )
        assert len(rows) == 1
        assert rows[0]["date"] == "bad-date"
        assert rows[0]["reason"] == "日期无效"