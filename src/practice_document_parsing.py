import json
from pathlib import Path

import pdfplumber
import logging


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "document_parsing.json"


def parse_pdf(document: dict) -> list[dict]:
    """按页抽取原始文本和表格，并保留来源信息。"""
    pdf_path = ROOT / document["path"]

    if not pdf_path.is_file():
        raise FileNotFoundError(
            f"找不到输入文件：{document['path']}"
        )

    pages = []

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            raw_tables = page.extract_tables()
            tables = []

            for table_index, rows in enumerate(raw_tables, start=1):
                table_key = f"{page.page_number}:{table_index}"
                table_name = document["table_names"].get(table_key)

                tables.append({
                    "table_id": (
                        f"{document['document_id']}"
                        f"-P{page.page_number}-T{table_index}"
                    ),
                    "table_index": table_index,
                    "table_name": table_name,
                    "table_name_source": (
                        "manual_config" if table_name else None
                    ),
                    "rows": rows,
                })

            warnings = []

            if not text.strip():
                status = "needs_review"

                if document["kind"] == "scanned_pdf":
                    warnings.append(
                        "扫描样例未提取到文本，需要OCR；本次未执行OCR。"
                    )
                else:
                    warnings.append(
                        "未提取到文本，请检查是否为空白页、图片页或解析失败。"
                    )
            else:
                # 有输出并不等于字段已经正确。
                status = "extracted_unverified"

            if document["kind"] == "table_pdf" and not tables:
                status = "needs_review"
                warnings.append(
                    "预期包含表格，但未检测到表格，请人工核对。"
                )

            pages.append({
                "document_id": document["document_id"],
                "source_file": document["path"],
                "page_number": page.page_number,
                "parser": "pdfplumber",
                "status": status,
                "text": text,
                "tables": tables,
                "warnings": warnings,
            })

    return pages


def parse_document_safely(document: dict) -> dict:
    """单份文档失败时保留错误记录，不伪造空内容成功结果。"""
    try:
        pages = parse_pdf(document)

        if not pages:
            raise ValueError("文档没有可处理的页面")

    except Exception as exc:
        # 在批量处理边界捕获异常，让其他文档仍能继续处理。
        # 完整堆栈保存在本地诊断日志中。
        logging.exception(
            "文档解析失败 document_id=%s",
            document["document_id"],
        )

        return {
            "document_id": document["document_id"],
            "source_file": document["path"],
            "status": "failed",
            "pages": [],
            "error": {
                "type": type(exc).__name__,
                "message": "文档解析失败，请查看本地解析日志。",
            },
        }

    status = (
        "needs_review"
        if any(page["status"] == "needs_review" for page in pages)
        else "extracted_unverified"
    )

    return {
        "document_id": document["document_id"],
        "source_file": document["path"],
        "status": status,
        "pages": pages,
        "error": None,
    }


def main():
    config = json.loads(
        CONFIG_PATH.read_text(encoding="utf-8")
    )

    output_path = ROOT / config["output_path"]
    output_path.parent.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(
                output_path.parent / "parsing_errors.log",
                encoding="utf-8",
            )
        ],
    )

    results = []

    for document in config["documents"]:
        result = parse_document_safely(document)
        results.append(result)

        print(
            f"{result['document_id']} "
            f"| 状态：{result['status']} "
            f"| 页数：{len(result['pages'])}"
        )

        if result["error"]:
            print(
                f"  错误类型：{result['error']['type']}"
            )

        for page in result["pages"]:
            print(
                f"  第{page['page_number']}页 "
                f"| 文本字符数：{len(page['text'])} "
                f"| 表格数：{len(page['tables'])}"
            )

            for warning in page["warnings"]:
                print(f"  提示：{warning}")

    summary = {
        "document_count": len(results),
        "extracted_unverified": sum(
            item["status"] == "extracted_unverified"
            for item in results
        ),
        "needs_review": sum(
            item["status"] == "needs_review"
            for item in results
        ),
        "failed": sum(
            item["status"] == "failed"
            for item in results
        ),
    }

    output = {
        "config": config,
        "summary": summary,
        "documents": results,
    }

    output_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("\n汇总：")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"结果已保存：{output_path}")

    # 结果先保存，再告诉终端本批存在失败文档。
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())