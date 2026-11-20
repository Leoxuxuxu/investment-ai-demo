import hashlib
import json
from difflib import SequenceMatcher
from pathlib import Path
from statistics import median
from time import perf_counter_ns


ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "outputs" / "rerank_demo"
SNAPSHOT = FOLDER / "candidates.json"
REPEATS = 101


def rank_candidates(question, candidates, enabled):
    if not enabled:
        return list(candidates)  # 保留原始 RRF 顺序

    def match_length(hit):
        matcher = SequenceMatcher(
            None, question, hit["text"], autojunk=False
        )
        return matcher.find_longest_match().size

    # Python 排序是稳定的，同分时保留输入顺序。
    return sorted(candidates, key=match_length, reverse=True)


def evidence_rank(ranked, gold_ids):
    for rank, hit in enumerate(ranked, start=1):
        if hit["chunk_id"] in gold_ids:
            return rank
    return None


def main():
    raw = SNAPSHOT.read_bytes()
    dataset = json.loads(raw)
    questions = dataset["questions"]

    if len(questions) != 20 or {q["id"] for q in questions} != {
        f"Q{i:02d}" for i in range(1, 21)
    }:
        raise ValueError("快照应包含 Q01 至 Q20，每题一次")

    rows = []
    for q in questions:
        candidates = q["fused_hits"]
        if any(hit["client_id"] != q["client_id"] for hit in candidates):
            raise ValueError(f"{q['id']} 含越权候选，请检查上游权限过滤")

        # 计时只覆盖排序函数。交替先后顺序，取每题每种模式的中位数。
        times = {False: [], True: []}
        rankings = {}
        for i in range(REPEATS):
            order = (False, True) if i % 2 == 0 else (True, False)
            for enabled in order:
                start = perf_counter_ns()
                ranked = rank_candidates(q["question"], candidates, enabled)
                elapsed = perf_counter_ns() - start
                times[enabled].append(elapsed / 1_000)  # 纳秒转微秒
                rankings[enabled] = ranked

        before = [h["chunk_id"] for h in rankings[False]]
        after = [h["chunk_id"] for h in rankings[True]]
        if sorted(before) != sorted(after):
            raise ValueError(f"{q['id']} 重排序改变了候选集合")

        # 标准证据只在排序完成后用于评测。
        gold = {h["chunk_id"] for h in q["gold_evidence"]}
        row = {
            "id": q["id"],
            "answerable": bool(gold),
            "before": before,
            "after": after,
            "rank_before": evidence_rank(rankings[False], gold),
            "rank_after": evidence_rank(rankings[True], gold),
            "off_us": median(times[False]),
            "on_us": median(times[True]),
        }
        rows.append(row)
        print(
            f"{q['id']} | 候选 {len(before)} | 顺序改变 {before != after} "
            f"| 证据名次 {row['rank_before']} → {row['rank_after']} "
            f"| 耗时 {row['off_us']:.1f} → {row['on_us']:.1f} 微秒"
        )

    answerable = [r for r in rows if r["answerable"]]
    for key in ("rank_before", "rank_after"):
        top1 = sum(r[key] == 1 for r in answerable)
        top3 = sum(r[key] in (1, 2, 3) for r in answerable)
        print(f"{key} | Top1 {top1}/{len(answerable)} "
              f"| Top3 {top3}/{len(answerable)}")

    report = {
        "snapshot_sha256": hashlib.sha256(raw).hexdigest(),
        "reranker": "longest-common-substring-v1",
        "timing": "每题每种模式101次的中位数，单位微秒，仅计排序",
        "rows": rows,
    }
    (FOLDER / "comparison.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()