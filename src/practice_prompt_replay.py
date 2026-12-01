import hashlib
import json

from pydantic import ValidationError

from src.practice_cashflow_lookup import ROOT
from src.practice_prompt_contract import CONFIG_DIR, Clarification, response_contract


def evaluate(mock_response, selected_client):
    try:
        parsed = response_contract.validate_json(
            json.dumps(mock_response, ensure_ascii=False)
        )
    except ValidationError:
        return "reject_schema"

    if isinstance(parsed, Clarification):
        return "clarify"

    if parsed.client_id != selected_client:
        return "reject_client"

    return "ready_to_query"


def main():
    config_path = CONFIG_DIR / "model_v1.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    prompt_path = CONFIG_DIR / config["prompt_file"]
    prompt_hash = hashlib.sha256(prompt_path.read_bytes()).hexdigest()

    cases_path = ROOT / "data" / "sample" / "prompt_cases_v1.jsonl"
    output_path = ROOT / "outputs" / "prompt_contract" / "replay_results.jsonl"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    results = []
    for line in cases_path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue

        case = json.loads(line)
        actual = evaluate(case["mock_response"], case["selected_client"])
        passed = actual == case["expected"]
        results.append({
            **case,
            "prompt_id": config["prompt_id"],
            "prompt_sha256": prompt_hash,
            "config_id": config["config_id"],
            "model": config["model"],
            "actual": actual,
            "passed": passed,
        })
        print(f"{case['id']} | 预期 {case['expected']} | 实际 {actual} | {passed}")

    with output_path.open("w", encoding="utf-8", newline="\n") as file:
        for result in results:
            file.write(json.dumps(result, ensure_ascii=False) + "\n")

    passed_count = sum(row["passed"] for row in results)
    print(f"通过 {passed_count}/{len(results)}，结果保存在 {output_path}")
    if not results or passed_count != len(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()