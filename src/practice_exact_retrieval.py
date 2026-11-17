import json
import re
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

# 仅使用本次练习明确登记的合成客户名称和别名。
CLIENT_NAMES = {
    "模拟客户一": "C01",
    "客户一": "C01",
    "模拟客户二": "C02",
    "客户二": "C02",
}


def normalize_id(value: str | None, prefix: str) -> str | None:
    """统一大小写，并验证整个编号。"""
    if value is None:
        return None

    normalized = value.strip().upper()

    if not re.fullmatch(rf"{prefix}[0-9]{{2}}", normalized):
        raise ValueError(
            f"编号格式错误：应为{prefix}加两位数字"
        )

    return normalized


def validate_month(value: str | None) -> str | None:
    if value is None:
        return None

    normalized = value.strip()

    if not re.fullmatch(
        r"[0-9]{4}-(0[1-9]|1[0-2])",
        normalized,
    ):
        raise ValueError("月份必须为YYYY-MM，例如2026-07")

    # 同时排除0000等无效年份。
    date.fromisoformat(f"{normalized}-01")
    return normalized


def search_documents(
    documents: list[dict],
    *,
    allowed_client_ids: set[str],
    client_id: str | None = None,
    client_name: str | None = None,
    account_id: str | None = None,
    month: str | None = None,
    source_id: str | None = None,
    keywords: list[str] | None = None,
    top_k: int = 3,
) -> list[dict]:
    """先权限和字段筛选，再对关键词计分。"""
    if top_k < 1:
        raise ValueError("top_k必须至少为1")

    client_id = normalize_id(client_id, "C")
    account_id = normalize_id(account_id, "A")
    source_id = normalize_id(source_id, "S")
    month = validate_month(month)

    if client_name is not None:
        registered_id = CLIENT_NAMES.get(client_name.strip())

        if registered_id is None:
            raise ValueError("客户名称未登记")

        if client_id is not None and client_id != registered_id:
            raise ValueError("客户名称与客户ID不一致")

        client_id = registered_id

    if client_id is not None and client_id not in allowed_client_ids:
        raise PermissionError("无权检索该客户")

    terms = {
        word.strip().casefold()
        for word in (keywords or [])
        if word.strip()
    }

    results = []

    for document in documents:
        # 1. 权限范围：无权访问的资料不参与后续检索。
        if document["client_id"] not in allowed_client_ids:
            continue

        # 2. 结构化字段：使用完整相等比较，不是包含关系。
        if client_id is not None:
            if document["client_id"] != client_id:
                continue

        if account_id is not None:
            if document["account_id"] != account_id:
                continue

        if source_id is not None:
            if document["source_id"] != source_id:
                continue

        if month is not None:
            # 本练习的源日期格式为YYYY-MM-DD。
            raw_date = document["date"]

            if not re.fullmatch(
                r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
                raw_date,
            ):
                raise ValueError(
                    f"{document['source_id']}源日期格式无效"
                )

            document_date = date.fromisoformat(raw_date)

            if document_date.isoformat()[:7] != month:
                continue

        # 3. 只对通过筛选的资料计算关键词分数。
        text = (
            f"{document['title']} {document['content']}"
        ).casefold()

        score = sum(term in text for term in terms)

        if terms and score == 0:
            continue

        results.append({
            **document,
            "score": score,
        })

    results.sort(
        key=lambda item: (-item["score"], item["source_id"])
    )

    return results[:top_k]


def main():
    documents = json.loads(
        (ROOT / "data" / "rag_demo" / "documents.json")
        .read_text(encoding="utf-8")
    )

    # 模拟服务端已经确认的权限，不从查询文本获取。
    allowed_client_ids = {"C01"}

    cases = [
        {
            "name": "七月A01申购",
            "filters": {
                "client_id": "C01",
                "account_id": "A01",
                "month": "2026-07",
                "keywords": ["申购"],
            },
            "expected": ["S01"],
        },
        {
            "name": "八月A01申购",
            "filters": {
                "client_id": "C01",
                "account_id": "A01",
                "month": "2026-08",
                "keywords": ["申购"],
            },
            "expected": ["S10"],
        },
        {
            "name": "通过完整客户名称检索",
            "filters": {
                "client_name": "模拟客户一",
                "account_id": "A01",
                "month": "2026-07",
                "keywords": ["申购"],
            },
            "expected": ["S01"],
        },
        {
            "name": "账户不存在时不放宽条件",
            "filters": {
                "client_id": "C01",
                "account_id": "A99",
                "keywords": ["申购"],
            },
            "expected": [],
        },
    ]

    records = []

    for case in cases:
        results = search_documents(
            documents,
            allowed_client_ids=allowed_client_ids,
            **case["filters"],
        )

        actual = [item["source_id"] for item in results]

        assert actual == case["expected"], (
            f"{case['name']}："
            f"预期{case['expected']}，实际{actual}"
        )

        print(f"{case['name']}：{actual}，通过")

        records.append({
            "name": case["name"],
            "filters": case["filters"],
            "expected": case["expected"],
            "actual": actual,
            "results": results,
        })

    output_path = (
        ROOT / "outputs" / "exact_retrieval" / "results.json"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    output_path.write_text(
        json.dumps(
            {
                "allowed_client_ids": sorted(allowed_client_ids),
                "cases": records,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\n结果已保存：{output_path}")


if __name__ == "__main__":
    main()