import pytest

from src.practice_exact_retrieval import search_documents


@pytest.fixture
def documents():
    """独立的合成数据，不依赖真实客户文件或外部服务。"""
    return [
        {
            "source_id": "S01",
            "client_id": "C01",
            "account_id": "A01",
            "date": "2026-07-01",
            "title": "七月申购报告",
            "content": "申购金额100.50元。",
        },
        {
            # 故意放入相似编号，用于检查完整匹配。
            "source_id": "S02",
            "client_id": "C01",
            "account_id": "A010",
            "date": "2026-07-01",
            "title": "相似账户申购报告",
            "content": "申购金额200元。",
        },
        {
            "source_id": "S03",
            "client_id": "C02",
            "account_id": "A02",
            "date": "2026-07-01",
            "title": "其他客户申购报告",
            "content": "申购金额300元。",
        },
        {
            "source_id": "S04",
            "client_id": "C01",
            "account_id": "A01",
            "date": "2026-08-01",
            "title": "八月申购报告",
            "content": "申购金额150元。",
        },
    ]


def source_ids(results):
    return [item["source_id"] for item in results]


def test_account_id_requires_exact_match(documents):
    """防止查询A01时错误返回A010。"""
    results = search_documents(
        documents,
        allowed_client_ids={"C01"},
        account_id="A01",
        keywords=["申购"],
    )

    assert source_ids(results) == ["S01", "S04"]
    assert all(item["account_id"] == "A01" for item in results)


def test_invalid_account_id_is_rejected(documents):
    """输入A010不符合当前两位数字规则，不能截断成A01。"""
    with pytest.raises(ValueError, match="编号格式错误"):
        search_documents(
            documents,
            allowed_client_ids={"C01"},
            account_id="A010",
        )


def test_account_id_normalization(documents):
    """允许去除首尾空格并统一大小写，保留完整编号。"""
    results = search_documents(
        documents,
        allowed_client_ids={"C01"},
        account_id=" a01 ",
        month="2026-07",
        keywords=["申购"],
    )

    assert source_ids(results) == ["S01"]


@pytest.mark.parametrize("name", ["模拟客户一", "客户一"])
def test_registered_client_names(documents, name):
    """完整名称和明确登记的别名应找到同一客户。"""
    results = search_documents(
        documents,
        allowed_client_ids={"C01"},
        client_name=name,
        account_id="A01",
        month="2026-07",
        keywords=["申购"],
    )

    assert source_ids(results) == ["S01"]


def test_unknown_alias_is_rejected(documents):
    """未登记的名称不能模糊猜测，也不能忽略条件。"""
    with pytest.raises(ValueError, match="客户名称未登记"):
        search_documents(
            documents,
            allowed_client_ids={"C01"},
            client_name="客户",
        )


def test_conflicting_name_and_id_is_rejected(documents):
    """名称与客户ID不一致时拒绝，不能任选一个。"""
    with pytest.raises(ValueError, match="客户名称与客户ID不一致"):
        search_documents(
            documents,
            allowed_client_ids={"C01", "C02"},
            client_id="C02",
            client_name="客户一",
        )


@pytest.mark.parametrize(
    "keywords",
    [None, [], ["", "   "]],
    ids=["none", "empty-list", "blank-strings"],
)
def test_empty_keywords_keep_field_filters(documents, keywords):
    """没有关键词时，账户、月份和权限限制仍然生效。"""
    results = search_documents(
        documents,
        allowed_client_ids={"C01"},
        account_id="A01",
        month="2026-07",
        keywords=keywords,
    )

    assert source_ids(results) == ["S01"]
    assert results[0]["score"] == 0


def test_nonexistent_account_returns_empty(documents):
    """不存在的账户返回空列表，不能改为返回其他账户。"""
    results = search_documents(
        documents,
        allowed_client_ids={"C01"},
        account_id="A99",
        keywords=["申购"],
    )

    assert results == []


def test_alias_cannot_bypass_permissions(documents):
    """使用别名查询C02，也必须执行权限检查。"""
    with pytest.raises(PermissionError, match="无权检索该客户"):
        search_documents(
            documents,
            allowed_client_ids={"C01"},
            client_name="客户二",
            keywords=["申购"],
        )


def test_omitted_client_filter_still_checks_permissions(documents):
    """不填写客户条件，也不能检索到无权访问的客户资料。"""
    results = search_documents(
        documents,
        allowed_client_ids={"C01"},
        keywords=["申购"],
        top_k=10,
    )

    assert results
    assert all(item["client_id"] == "C01" for item in results)
    assert "S03" not in source_ids(results)