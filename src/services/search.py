def search_documents(
    query: str,
    documents: list[dict],
    allowed_clients: set[str],
) -> list[dict]:
    # 先限定可访问范围，再执行关键词匹配。
    visible_documents = [
        document
        for document in documents
        if document["client_id"] in allowed_clients
    ]

    return [
        dict(document)
        for document in visible_documents
        if query.casefold() in document["text"].casefold()
    ]