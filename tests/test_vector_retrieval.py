import json

import pytest

from src.practice_vector_retrieval import (
    DIMENSION,
    build_index,
    cosine_similarity,
    embed_text,
    encoder_config,
    search_vectors,
)


@pytest.fixture
def index():
    """两个客户使用相同文本，确保权限测试不依赖分数差异。"""
    chunks = [
        {
            "chunk_id": "TEST-C01-R01",
            "client_id": "C01",
            "source_id": "TEST-S01",
            "text": "金额为空时记录异常。",
        },
        {
            "chunk_id": "TEST-C02-R01",
            "client_id": "C02",
            "source_id": "TEST-S02",
            "text": "金额为空时记录异常。",
        },
    ]

    return build_index(chunks)


def test_same_text_produces_same_vector():
    """相同文本重复编码，结果应完全一致。"""
    text = "日期和重复记录如何检查？"

    first = embed_text(text)
    second = embed_text(text)

    assert first == second
    assert first == [0.0, 0.0, 1.0, 1.0, 0.0, 0.0]
    assert len(first) == DIMENSION


def test_index_survives_json_round_trip(index, tmp_path):
    """保存并重新加载后，配置、向量和查询结果应一致。"""
    path = tmp_path / "vector_index.json"

    path.write_text(
        json.dumps(index, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    loaded = json.loads(path.read_text(encoding="utf-8"))

    assert loaded == index

    for key, value in encoder_config().items():
        assert loaded[key] == value

    before = search_vectors(
        index,
        "金额为空",
        allowed_client_ids={"C01"},
    )
    after = search_vectors(
        loaded,
        "金额为空",
        allowed_client_ids={"C01"},
    )

    assert after == before


@pytest.mark.parametrize("client_id", ["C01", "C02"])
def test_only_authorized_client_is_returned(index, client_id):
    """两个分块同样相关，也只能返回有权限的客户资料。"""
    result = search_vectors(
        index,
        "金额为空",
        allowed_client_ids={client_id},
        top_k=10,
    )

    assert result["status"] == "ok"
    assert [
        item["chunk_id"] for item in result["results"]
    ] == [f"TEST-{client_id}-R01"]


def test_no_permissions_returns_no_results(index):
    """空权限集合不能被解释为允许访问所有客户。"""
    result = search_vectors(
        index,
        "金额为空",
        allowed_client_ids=set(),
    )

    assert result["status"] == "no_match"
    assert result["results"] == []


@pytest.mark.parametrize(
    "query",
    ["", "   ", "今天天气怎么样？"],
    ids=["empty", "whitespace", "unknown-topic"],
)
def test_unrecognized_query_returns_no_results(index, query):
    """零向量不应导致除零，也不应返回任意文档。"""
    result = search_vectors(
        index,
        query,
        allowed_client_ids={"C01"},
    )

    assert result["query_vector"] == [0.0] * DIMENSION
    assert result["status"] == "no_recognized_topic"
    assert result["results"] == []


def test_zero_vector_similarity():
    """直接验证余弦函数可以安全处理零向量。"""
    assert cosine_similarity(
        [0.0] * DIMENSION,
        embed_text("金额为空"),
    ) == 0.0


@pytest.mark.parametrize(
    "field,value",
    [
        ("encoder_version", "old-version"),
        ("dimension", 99),
        ("topics", []),
    ],
)
def test_incompatible_config_is_rejected(index, field, value):
    """配置不一致时拒绝检索，避免混用不兼容向量。"""
    index[field] = value

    with pytest.raises(ValueError, match="索引编码配置不一致"):
        search_vectors(
            index,
            "金额为空",
            allowed_client_ids={"C01"},
        )