import json
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from src.practice_chunking import INPUT_PATH, chunk_by_rule
from src.practice_vector_retrieval import DIMENSION, embed_text


COLLECTION = "fund_rules_mock_v1"


def load_chunks():
    documents = json.loads(INPUT_PATH.read_text(encoding="utf-8"))
    return [
        chunk
        for document in documents
        for chunk in chunk_by_rule(document)
    ]


def store_chunks(client, chunks):
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=models.VectorParams(
                size=DIMENSION,
                distance=models.Distance.COSINE,
            ),
        )

    points = []
    stats = {
        "recomputed": 0,
        "reused": 0,
        "metadata_updated": 0,
        "unchanged": 0,
    }

    # 使用与原脚本完全相同的 UUID 生成方式，才能找到已写入的 9 条记录。
    incoming = {}
    for chunk in chunks:
        point_id = str(uuid5(NAMESPACE_URL, chunk["chunk_id"]))
        if point_id in incoming:
            raise ValueError(f"本批次存在重复 chunk_id：{chunk['chunk_id']}")
        incoming[point_id] = chunk

    if not incoming:
        return stats

    # 一次读取这批 ID 的旧 payload。比较正文不需要下载向量。
    stored = client.retrieve(
        collection_name=COLLECTION,
        ids=list(incoming),
        with_payload=True,
        with_vectors=False,
    )
    old_by_id = {str(point.id): point.payload for point in stored}

    points_to_write = []
    for point_id, chunk in incoming.items():
        old = old_by_id.get(point_id)

        if old is None or old.get("text") != chunk["text"]:
            vector = embed_text(chunk["text"])
            stats["recomputed"] += 1
            points_to_write.append(
                models.PointStruct(id=point_id, vector=vector, payload=chunk)
            )
            continue

        # 走到这里，说明正文相同。向量留在 Qdrant，直接复用。
        stats["reused"] += 1

        if old == chunk:
            stats["unchanged"] += 1
        else:
            client.overwrite_payload(
                collection_name=COLLECTION,
                points=[point_id],
                payload=chunk,
                wait=True,
            )
            stats["metadata_updated"] += 1

    if points_to_write:
        client.upsert(
            collection_name=COLLECTION,
            points=points_to_write,
            wait=True,
        )

    return stats


def search_rules(client, question, client_id):
    vector = embed_text(question)
    if not any(vector):
        return []

    result = client.query_points(
        collection_name=COLLECTION,
        query=vector,
        query_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="client_id",
                    match=models.MatchValue(value=client_id),
                )
            ]
        ),
        limit=3,
        with_payload=True,
    )

    # 与原练习保持相同口径：只展示正相似度结果。
    return [point for point in result.points if point.score > 0]


def main():
    client = QdrantClient(url="http://127.0.0.1:6333")
    try:
        chunks = load_chunks()
        stats = store_chunks(client, chunks)
        print("文档向量同步：", stats)

        count = client.count(collection_name=COLLECTION, exact=True).count
        print(f"本地规则块：{len(chunks)}，Qdrant 记录：{count}")

        question = "金额为空时如何处理？"
        for client_id in ["C01", "C02"]:
            print(f"\n查询 {client_id}：{question}")
            for hit in search_rules(client, question, client_id):
                data = hit.payload
                print(f"{data['chunk_id']} | {hit.score:.4f} | {data['text']}")
    finally:
        client.close()


if __name__ == "__main__":
    main()