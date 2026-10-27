# 数据库约束练习记录

实际执行日期：2026-10-26。本地练习库只读复制到临时SQLite文件，非法插入在副本中执行；没有连接公司数据库。

## 实际错误

|场景|尝试插入|实际数据库错误|结果|
|---|---|---|---|
|duplicate_account|A01 / C01|`UNIQUE constraint failed: accounts.account_id`|捕获IntegrityError并回滚|
|missing_client|A99 / C99|`FOREIGN KEY constraint failed`|捕获IntegrityError并回滚|

## 验证结论

- accounts.account_id已经是主键，具备唯一性，无需重复加一个UNIQUE约束。
- accounts.client_id外键引用clients.client_id；每次新连接开启PRAGMA foreign_keys=ON。
- 两次失败操作后，副本行数保持clients=2、accounts=2、documents=3。
- 副本重复初始化后行数不变，foreign_key_check通过；原始练习库查询也是2、2、3。
- 错误不能被忽略后继续提交；本例的事务上下文在异常退出时回滚。如果手动管理并复用失败的Session，应先rollback。
- 外键只保证引用客户存在，不会验证调用者权限，也不会限制每位客户只能有一个账户。

## 重复运行

```bash
python -m src.check_db_constraints
```

完整机器记录：outputs/db_constraint_errors.json（本地保留，无需提交）。脚本和本说明由辅导方协助完成，不代表学员已经独立掌握全部写法。

## D12理解验收（2026-10-26）

- 功能复核：重复账户与不存在客户均触发IntegrityError；失败后、副本重复初始化后及原练习库查询行数均为2客户、2账户、3文档。
- 主键问答：初答“同一账户只能属于一个客户”；纠正为账户主键直接保证编号唯一，即使属于相同客户也不能重复插入。变式题选择A（账户主键），通过。
- 客户唯一键问答：选择A，正确理解将accounts.client_id设为唯一会限制每位客户只有一个账户。
- 回滚问答：初答“有错需要修正后提交”；补充说明回滚撤销本事务未提交修改，避免部分结果。变式题选择B（回滚整个事务），通过。
- 结论：D12功能及理解验收通过。保留学员已填写的1小时学习时长。脚本由辅导方协助编写，问答通过不等同于已经独立编写全部代码。
