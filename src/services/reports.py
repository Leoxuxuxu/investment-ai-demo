import csv
import io


def build_error_csv(batch: dict) -> str:
    """根据一个上传批次生成异常行CSV。"""
    output = io.StringIO(newline="")

    fieldnames = [
        "row",
        "client_id",
        "account_id",
        "date",
        "amount",
        "reason",
    ]

    writer = csv.DictWriter(
        output,
        fieldnames=fieldnames,
        extrasaction="ignore",
    )
    writer.writeheader()

    for error in batch["errors"]:
        record = error.get("record", {})
        writer.writerow({
            "row": error.get("row", ""),
            "client_id": record.get("client_id", ""),
            "account_id": record.get("account_id", ""),
            "date": record.get("date", ""),
            "amount": record.get("amount", ""),
            "reason": error.get("reason", ""),
        })

    return output.getvalue()