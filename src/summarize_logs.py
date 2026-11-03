import json
from collections import Counter
from pathlib import Path


def summarize_logs(path: Path) -> dict:
    counts = Counter()
    statuses = Counter()

    with path.open(encoding="utf-8") as file:
        for line in file:
            # 日志前面有时间和级别，从第一个“{”开始解析。
            start = line.find("{")
            if start == -1:
                continue

            try:
                record = json.loads(line[start:])
            except json.JSONDecodeError:
                continue

            if not isinstance(record, dict):
                continue

            # 业务日志和异常堆栈不能重复算作请求。
            if record.get("event") != "request_finished":
                continue

            status = record.get("status")
            if type(status) is not int or not 100 <= status <= 599:
                continue

            counts["requests"] += 1
            statuses[str(status)] += 1

            if 400 <= status < 500:
                counts["client_errors"] += 1
            elif 500 <= status < 600:
                counts["server_errors"] += 1

    failures = counts["client_errors"] + counts["server_errors"]

    return {
        "requests": counts["requests"],
        "failures": failures,
        "client_errors": counts["client_errors"],
        "server_errors": counts["server_errors"],
        "status_counts": dict(sorted(statuses.items())),
    }


def main():
    project_root = Path(__file__).resolve().parent.parent
    log_path = project_root / "outputs" / "api.log"

    result = summarize_logs(log_path)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()