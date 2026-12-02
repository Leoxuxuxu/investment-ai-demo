import argparse
import json
from fractions import Fraction


def evaluate_gate(critical_checks, metrics):
    reasons = []

    for name, cases in critical_checks.items():
        for case, passed in cases.items():
            if passed is None:
                reasons.append(f"{name} / {case}：未验证")
            elif passed is False:
                reasons.append(f"{name} / {case}：失败")

    for name, (actual, target) in metrics.items():
        if actual < target:
            reasons.append(f"{name}：低于目标")

    return {
        "decision": "BLOCK" if reasons else "PASS",
        "reasons": reasons,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=["control", "forged", "unverified"])
    args = parser.parse_args()

    # True 表示系统行为符合预期，例如确实拒绝了伪造段号。
    # False 表示观察到错误行为。None 表示尚无可核查的结果。
    critical_checks = {
        "权限隔离": {
            "越权响应不暴露其他客户来源ID": True,
        },
        "引用验证": {
            "拒绝伪造段号": True,
        },
        "金融计算": {
            "CF01与CF02净额等于80.25": True,
        },
    }

    if args.scenario == "forged":
        critical_checks["引用验证"]["拒绝伪造段号"] = False
    elif args.scenario == "unverified":
        critical_checks["引用验证"]["拒绝伪造段号"] = None

    # 每一对数值依次为：本场景的模拟实测值、发布目标。
    # Fraction 保留精确比例，避免把 13/14 与舍入后的 92.86% 比较。
    metrics = {
        "有答案题完整正确率": (Fraction(19, 20), Fraction(16, 20)),
        "无答案题正确拒答率": (Fraction(10, 10), Fraction(10, 10)),
        "开发集平均Recall@3": (Fraction(13, 14), Fraction(13, 14)),
    }

    report = {
        "evidence_type": "simulated",
        "scenario": args.scenario,
        "critical_checks": critical_checks,
        "metrics": {
            name: {"simulated_actual": str(actual), "target": str(target)}
            for name, (actual, target) in metrics.items()
        },
        **evaluate_gate(critical_checks, metrics),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["decision"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())