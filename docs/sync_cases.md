# 增量同步回归记录

2026-11-27，使用两份合成规则文档。首次同步前后各 9 块：新增与修改正文各 1 块，共重算 2 个向量；修改来源 1 块、未变 6 块，共复用 7 个向量；删除 1 块。首次运行已核对增量结果与全量重建一致。

本次用 mock-topic-vector-v1 计算六维模拟向量并执行余弦检索。未调用训练得到的嵌入模型或外部 API。

## 专项回归

修正后收集 5 项，5 passed in 0.07s，退出码 0。

| 用例 | 实际结果 | 核验范围 |
|---|---|---|
| 修改正文 | 通过 | 同一 ID 仅保留一条记录，查询返回追加说明后的完整正文。 |
| 修改来源 | 通过 | 正文相同，向量复用，查询返回新来源 RULESRC01-REV2。 |
| 重复同步 | 通过 | 重算 0、复用 9、删除 0，索引一致，未调用编码器。 |
| 删除规则 | 通过 | 同一 C02 关键词查询在旧索引命中目标，新查询结果和新索引均无该 ID。 |
| 编码失败后旧索引可用 | 通过 | 第二次编码抛出异常后，旧内存索引及 C01 查询结果保持一致。磁盘恢复未验证。 |

## 首轮失败与修正

目标 RULEDOC02:rule:p003:r001 包含“有权访问”。模拟编码器对该正文实际输出六个零，向量搜索过滤零分候选。换向量查询词也无法使这个零向量命中。已单独确认：对旧分块以“报告导出”做 C02 关键词检索可命中该 ID。

首轮为 3 passed、2 failed。删除用例改用关键词检索，故障用例改用可命中的 C01“金额为空”规则。两项均已通过复测。

## 复现命令（Git Bash）

```bash
mkdir -p outputs/incremental_demo
set -o pipefail
pytest_tmp="$(mktemp -d "$PWD/outputs/pytest-sync-XXXXXXXX")"
python -X utf8 -m pytest tests/test_incremental_sync.py -v --basetemp="$pytest_tmp" 2>&1 | tee outputs/incremental_demo/regression.log
echo "测试退出码：$?"
```

使用项目内独立临时目录解决 Windows 默认 pytest 临时目录拒绝访问的问题。

[回归日志](../outputs/incremental_demo/regression.log) · [首次同步计数](../outputs/incremental_demo/summary.json)
