| 项目 | v1 约定 |
|---|---|
| 输入 | 一条自然语言现金流查询 |
| 查询条件齐全 | 返回 `client_id`、`account_id`、`month`、`metric`、`currency`，交给已有的 `CashflowQuery` 验证 |
| 客户、账户或月份不清楚 | 仅返回 `{"status":"needs_clarification"}`，等待用户补充 |
| 响应含额外金额、余额或非法字段 | 校验失败，停止处理 |
| 金额来源 | 只有查询条件验证通过，才可以调用 `lookup_cashflow()` 从数据源读取金额 |