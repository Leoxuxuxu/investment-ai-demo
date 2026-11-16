import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INPUT_PATH = ROOT / "data" / "rag_demo" / "chunking_documents.json"
OUTPUT_DIR = ROOT / "outputs" / "chunking"

# 每条规则必须从一行开头的 [R数字] 开始。
RULE_START = re.compile(
    r"^\[(R[0-9]+)\][ \t]*",
    flags=re.MULTILINE,
)


def get_paragraphs(text: str) -> list[str]:
    """统一换行符，然后按空行划分原文段落。"""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")

    return [
        paragraph.strip()
        for paragraph in re.split(r"\n[ \t]*\n+", normalized)
        if paragraph.strip()
    ]


def chunk_by_paragraph(document: dict) -> list[dict]:
    """每个非空段落作为一个块。"""
    chunks = []

    for paragraph_number, paragraph in enumerate(
        get_paragraphs(document["text"]),
        start=1,
    ):
        chunks.append({
            "chunk_id": (
                f"{document['document_id']}:paragraph:"
                f"p{paragraph_number:03d}"
            ),
            "document_id": document["document_id"],
            "client_id": document["client_id"],
            "source_id": document["source_id"],
            "strategy": "paragraph",
            "paragraph_number": paragraph_number,
            "rule_id": None,
            "text": paragraph,
        })

    return chunks


def chunk_by_rule(document: dict) -> list[dict]:
    """按明确的规则编号切分，同时保留原文段号。"""
    chunks = []
    seen_rule_ids = set()

    for paragraph_number, paragraph in enumerate(
        get_paragraphs(document["text"]),
        start=1,
    ):
        matches = list(RULE_START.finditer(paragraph))

        if not matches:
            raise ValueError(
                f"{document['document_id']} 第{paragraph_number}段"
                "没有规则编号，不能静默丢弃"
            )

        # 规则标记前有正文时，也不能直接丢掉。
        if paragraph[:matches[0].start()].strip():
            raise ValueError(
                f"{document['document_id']} 第{paragraph_number}段"
                "存在未归属规则的前置文本"
            )

        for rule_number, match in enumerate(matches, start=1):
            rule_id = match.group(1)

            if rule_id in seen_rule_ids:
                raise ValueError(
                    f"{document['document_id']} 规则编号重复：{rule_id}"
                )

            # 当前规则正文到下一条规则标记之前结束。
            next_start = (
                matches[rule_number].start()
                if rule_number < len(matches)
                else len(paragraph)
            )

            rule_text = paragraph[match.end():next_start].strip()

            if not rule_text:
                raise ValueError(
                    f"{document['document_id']} {rule_id} 正文为空"
                )

            seen_rule_ids.add(rule_id)

            chunks.append({
                "chunk_id": (
                    f"{document['document_id']}:rule:"
                    f"p{paragraph_number:03d}:r{rule_number:03d}"
                ),
                "document_id": document["document_id"],
                "client_id": document["client_id"],
                "source_id": document["source_id"],
                "strategy": "rule",
                "paragraph_number": paragraph_number,
                "rule_id": rule_id,
                "text": rule_text,
            })

    return chunks


def save_json(path: Path, data: list[dict]) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main():
    documents = json.loads(
        INPUT_PATH.read_text(encoding="utf-8")
    )

    document_ids = [doc["document_id"] for doc in documents]

    if len(document_ids) != len(set(document_ids)):
        raise ValueError("document_id重复，可能导致分块ID冲突")

    paragraph_chunks = []
    rule_chunks = []

    for document in documents:
        if not document["text"].strip():
            raise ValueError(
                f"{document['document_id']} 正文为空"
            )

        paragraphs = chunk_by_paragraph(document)
        rules = chunk_by_rule(document)

        paragraph_chunks.extend(paragraphs)
        rule_chunks.extend(rules)

        print(
            f"{document['document_id']} "
            f"| 客户：{document['client_id']} "
            f"| 段落块：{len(paragraphs)} "
            f"| 规则块：{len(rules)}"
        )

    all_chunks = paragraph_chunks + rule_chunks
    chunk_ids = [chunk["chunk_id"] for chunk in all_chunks]

    if len(chunk_ids) != len(set(chunk_ids)):
        raise ValueError("生成的chunk_id存在重复")

    # 全部输入处理成功后，再保存本次结果。
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    save_json(
        OUTPUT_DIR / "paragraph_chunks.json",
        paragraph_chunks,
    )
    save_json(
        OUTPUT_DIR / "rule_chunks.json",
        rule_chunks,
    )

    print(f"\n段落块总数：{len(paragraph_chunks)}")
    print(f"规则块总数：{len(rule_chunks)}")
    print(f"结果目录：{OUTPUT_DIR}")


if __name__ == "__main__":
    main()