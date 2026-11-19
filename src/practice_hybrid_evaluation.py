import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS_PATH = ROOT / "outputs/hybrid_demo/results.json"
REPORT_PATH = ROOT / "docs/hybrid_evaluation.md"

METHODS = {
    "关键词": "keyword_hits",
    "模拟向量": "vector_hits",
    "RRF融合": "fused_hits",
}
EVAL_K = 3


def main():
    run = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    questions = run["questions"]

    expected_ids = {f"Q{i:02d}" for i in range(1, 21)}
    if len(questions) != 20 or {q["id"] for q in questions} != expected_ids:
        raise ValueError("题集应包含Q01至Q20，每题恰好一次")

    stats = {
        name: {"top1": 0, "top3": 0, "empty": 0}
        for name in METHODS
    }
    rows = []
    fusion_misses = []
    fusion_no_answer_hits = []
    answerable = 0

    for q in questions:
        gold = q["gold_evidence"]
        if q["gold_rule"]:
            if (
                len(gold) != 1
                or gold[0]["client_id"] != q["client_id"]
                or gold[0]["rule_id"] != q["gold_rule"]
            ):
                raise ValueError(f"{q['id']} 的标准证据与标注不一致")
            gold_id = gold[0]["chunk_id"]
            answerable += 1
        else:
            if gold:
                raise ValueError(f"{q['id']} 标为无答案却含有标准证据")
            gold_id = None

        cells = [q["id"], q["client_id"], q["question"], gold_id or "无答案"]

        for name, field in METHODS.items():
            hits = q[field][:EVAL_K]
            ids = [hit["chunk_id"] for hit in hits]

            if any(hit["client_id"] != q["client_id"] for hit in hits):
                raise ValueError(f"{q['id']} 的{name}结果出现跨客户候选")

            if gold_id is None:
                cells.append(f"返回 {len(hits)} 条")
                if not hits:
                    stats[name]["empty"] += 1
                elif field == "fused_hits":
                    fusion_no_answer_hits.append(f"{q['id']}（{len(hits)} 条）")
            elif gold_id in ids:
                rank = ids.index(gold_id) + 1
                cells.append(f"第 {rank} 名")
                stats[name]["top3"] += 1
                if rank == 1:
                    stats[name]["top1"] += 1
            else:
                cells.append("未命中")
                if field == "fused_hits":
                    fusion_misses.append(q["id"])

        rows.append("| " + " | ".join(cells) + " |")

    no_answer = len(questions) - answerable

    lines = [
        "# 混合检索评估",
        "",
        "## 测量口径与参数",
        "",
        "- 固定题集：data/rag_demo/hybrid_questions.csv。",
        "- 输入结果：outputs/hybrid_demo/results.json。三路使用相同题目、分块和客户范围。",
        "- 关键词按共有相邻双字符计分；向量使用6维模拟主题编码与余弦相似度。",
        f"- 模拟编码器版本：{run['encoder_version']}。",
        f"- 各路候选深度：{run['candidate_depth_per_channel']}；"
        f"RRF常数：{run['rrf_k']}；评估深度：{EVAL_K}。",
        "- 有答案题按完整chunk_id检查Top1和Top3；无答案题单独统计空返回。",
        "",
        "## 汇总",
        "",
        "| 方法 | Top1命中 | Top3命中 | 无答案题空返回 |",
        "|---|---:|---:|---:|",
    ]

    for name, counts in stats.items():
        lines.append(
            f"| {name} | {counts['top1']}/{answerable} "
            f"| {counts['top3']}/{answerable} "
            f"| {counts['empty']}/{no_answer} |"
        )

    lines.extend([
        "",
        "## 逐题对照",
        "",
        "| 题号 | 客户 | 问题 | 标准分块 | 关键词 | 模拟向量 | RRF融合 |",
        "|---|---|---|---|---|---|---|",
        *rows,
        "",
        "## 融合仍存在的问题",
        "",
        "- 有答案但Top3未命中：" + ("、".join(fusion_misses) or "无") + "。",
        "- 无答案但返回候选：" + ("、".join(fusion_no_answer_hits) or "无") + "。",
    ])

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"已评估 {len(questions)} 题，其中有答案 {answerable} 题。")
    print(f"报告已保存：{REPORT_PATH}")


if __name__ == "__main__":
    main()