import json
import sys
from pathlib import Path


ALLOWED_FIELDS = {
    "event",
    "request_id",
    "method",
    "route",
    "duration_ms",
    "status",
    "exception_type",
    "reason_code",
    "total_rows",
    "clean_count",
    "error_count",
}


def main():
    if len(sys.argv) != 2:
        raise SystemExit(
            "用法：python -m src.export_log_sample 实际request_id"
        )

    target_id = sys.argv[1]
    root = Path(__file__).resolve().parent.parent
    source = root / "outputs" / "api.log"
    output = root / "outputs" / "log_sample_sanitized.jsonl"

    samples = []

    with source.open(encoding="utf-8") as file:
        for line in file:
            start = line.find("{")
            if start == -1:
                continue

            try:
                record = json.loads(line[start:])
            except json.JSONDecodeError:
                continue

            if not isinstance(record, dict):
                continue

            if record.get("request_id") != target_id:
                continue

            if record.get("event") not in {
                "upload_validation_failed",
                "request_finished",
            }:
                continue

            sample = {
                key: value
                for key, value in record.items()
                if key in ALLOWED_FIELDS
            }

            # 对外样例保留关联关系，但替换实际追踪编号。
            sample["request_id"] = "sample-upload-001"
            samples.append(sample)

    if not samples:
        raise SystemExit("没有找到对应日志，请检查request_id")

    with output.open("w", encoding="utf-8") as file:
        for sample in samples:
            file.write(
                json.dumps(sample, ensure_ascii=False) + "\n"
            )

    print(f"已保存 {len(samples)} 条样例：{output}")


if __name__ == "__main__":
    main()