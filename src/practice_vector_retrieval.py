import json
import math
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

ENCODER_NAME = "mock-topic-vector-v1"

# 顺序决定每一维的含义，保存后不能随意调整。
TOPICS = [
    ("空金额", ("空金额", "金额为空")),
    ("负金额", ("负金额", "负现金流", "资金流出")),
    ("日期", ("日期", "yyyy-mm-dd")),
    ("重复记录", ("重复", "去重")),
    ("权限", ("权限", "无权访问", "越权")),
    ("市值", ("市值", "期末估值")),
]

DIMENSION = len(TOPICS)


ENCODER_VERSION = "1.0"


def encoder_config() -> dict:
    return {
        "encoder_name": ENCODER_NAME,
        "encoder_version": ENCODER_VERSION,
        "dimension": DIMENSION,
        "topics": [
            {
                "name": name,
                "keywords": list(words),
            }
            for name, words in TOPICS
        ],
        "normalization": "strip+casefold",
        "encoding": "binary-topic-presence",
        "similarity": "cosine",
    }


CHUNKS_PATH = ROOT / "outputs" / "chunking" / "chunks_v2.json"
OUTPUT_DIR = ROOT / "outputs" / "vector_demo"
INDEX_PATH = OUTPUT_DIR / "vector_index.json"


def embed_text(text: str) -> list[float]:
    """通过手工主题词生成模拟向量，不是真实模型。"""
    normalized = text.strip().casefold()

    return [
        1.0 if any(word in normalized for word in words) else 0.0
        for _, words in TOPICS
    ]


def cosine_similarity(
    vector_a: list[float],
    vector_b: list[float],
) -> float:
    """计算两个向量的余弦相似度。"""
    if len(vector_a) != len(vector_b):
        raise ValueError("两个向量的维度不一致")

    dot_product = sum(
        a * b for a, b in zip(vector_a, vector_b)
    )

    length_a = math.sqrt(sum(a * a for a in vector_a))
    length_b = math.sqrt(sum(b * b for b in vector_b))

    # 没有识别出主题时可能得到全零向量，避免除以零。
    if length_a == 0 or length_b == 0:
        return 0.0

    return dot_product / (length_a * length_b)


def build_index(chunks: list[dict]) -> dict:
    """保留原始分块信息，并附加向量。"""
    records = []

    for chunk in chunks:
        vector = embed_text(chunk["text"])

        records.append({
            **chunk,
            "vector": vector,
        })

    return {
        **encoder_config(),
        "records": records,
    }


# 仅扩展查询，不改变文档编码。不存在的日期也需要找到校验规则。
DATE_EXPRESSION = re.compile(
    r"年月日|(?<!\d)\d{4}([-/.])\d{1,2}\1\d{1,2}(?!\d)"
    r"|(?<!\d)\d{4}年\d{1,2}月\d{1,2}[日号]"
)


def expand_date_query(query: str) -> str:
    if "日期" not in query and DATE_EXPRESSION.search(query):
        return query + " 日期"
    return query


def search_vectors(
    index: dict,
    query: str,
    *,
    allowed_client_ids: set[str],
    top_k: int = 3,
) -> dict:
    """先按权限筛选，再计算相似度并排序。"""
    if top_k < 1:
        raise ValueError("top_k必须至少为1")

    # 查询向量和文档向量必须使用相同编码方案。

    expected_config = encoder_config()

    if any(
        index.get(key) != value
        for key, value in expected_config.items()
    ):
        raise ValueError("索引编码配置不一致，请重新生成索引")

    query_vector = embed_text(expand_date_query(query))

    if not any(query_vector):
        return {
            "query": query,
            "query_vector": query_vector,
            "status": "no_recognized_topic",
            "results": [],
        }

    results = []

    for record in index["records"]:
        # 无权限的分块不参与评分。
        if record["client_id"] not in allowed_client_ids:
            continue

        score = cosine_similarity(
            query_vector,
            record["vector"],
        )

        # 本次模拟练习不返回完全没有主题重叠的分块。
        if score <= 0:
            continue

        results.append({
            "chunk_id": record["chunk_id"],
            "client_id": record["client_id"],
            "source_id": record["source_id"],
            "text": record["text"],
            "score": score,
        })

    results.sort(
        key=lambda item: (-item["score"], item["chunk_id"])
    )

    return {
        "query": query,
        "query_vector": query_vector,
        "status": "ok" if results else "no_match",
        "results": results[:top_k],
    }


def main():
    chunks = json.loads(
        CHUNKS_PATH.read_text(encoding="utf-8")
    )

    # 1. 为文档分块计算向量。
    index = build_index(chunks)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 2. 保存向量及原始分块信息。
    INDEX_PATH.write_text(
        json.dumps(index, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 3. 从磁盘重新加载，确认检索使用已保存的索引。
    saved_index = json.loads(
        INDEX_PATH.read_text(encoding="utf-8")
    )

    print(f"模拟编码器：{saved_index['encoder_name']}")
    print(f"向量维度：{saved_index['dimension']}")
    print(f"分块数量：{len(saved_index['records'])}")

    queries = [
        "金额为空时如何处理？",
        "资金流出是否允许？",
        "日期和重复记录如何检查？",
    ]

    cases = [
        {
            "name": "C01空金额",
            "query": "金额为空时如何处理？",
            "allowed_client_ids": {"C01"},
        },
        {
            "name": "C02空金额",
            "query": "金额为空时如何处理？",
            "allowed_client_ids": {"C02"},
        },
        {
            "name": "无客户权限",
            "query": "金额为空时如何处理？",
            "allowed_client_ids": set(),
        },
        {
            "name": "负金额",
            "query": "资金流出是否允许？",
            "allowed_client_ids": {"C01"},
        },
        {
            "name": "两个主题",
            "query": "日期和重复记录如何检查？",
            "allowed_client_ids": {"C01"},
        },
        {
            "name": "空查询",
            "query": "",
            "allowed_client_ids": {"C01"},
        },
        {
            "name": "纯空白查询",
            "query": "   ",
            "allowed_client_ids": {"C01"},
        },
        {
            "name": "未识别主题",
            "query": "今天天气怎么样？",
            "allowed_client_ids": {"C01"},
        },
    ]

    query_results = []

    for case in cases:
        result = search_vectors(
            saved_index,
            case["query"],
            allowed_client_ids=case["allowed_client_ids"],
            top_k=3,
        )

        query_results.append({
            "case_name": case["name"],
            "allowed_client_ids": sorted(
                case["allowed_client_ids"]
            ),
            **result,
        })

        print(f"\n用例：{case['name']}")
        print(f"查询：{case['query']!r}")
        print(f"查询向量：{result['query_vector']}")
        print(f"状态：{result['status']}")

        for item in result["results"]:
            print(
                f"  {item['client_id']} "
                f"| {item['chunk_id']} "
                f"| 相似度：{item['score']:.4f}"
            )


    results_path = OUTPUT_DIR / "query_results.json"

    results_path.write_text(
        json.dumps(query_results, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"\n向量索引：{INDEX_PATH}")
    print(f"查询结果：{results_path}")


if __name__ == "__main__":
    main()