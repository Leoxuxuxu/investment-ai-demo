# PostgreSQL模拟数据库备份与恢复

## 范围与结果

2026-11-07完成本地Compose模拟数据库的逻辑备份、独立空库恢复和数据核对。通过Docker Desktop管理容器，在db容器的Exec终端执行数据库命令。未操作公司数据库，未覆盖原库investment。

备份前停止API，基线查询至导出完成期间不修改数据。本次核对通过：各表行数、客户及现金流记录、金额汇总一致；恢复练习时补录的原库账户记录与恢复库一致。

## 本次备份

| 项目 | 实际结果 |
|---|---|
| 源数据库 | investment |
| 工具 | pg_dump 17.11 |
| 格式 | CUSTOM（-Fc） |
| 开始时间（UTC） | 2026-11-07 07:28:05 |
| 结束时间（UTC） | 2026-11-07 07:28:15 |
| 对应香港时间 | 2026-11-07 15:28:05至15:28:15 |
| 基线查询退出码 | 0 |
| pg_dump退出码 | 0 |
| 归档目录检查退出码 | 0 |
| 备份大小 | 6287字节 |
| 电脑端SHA256与导出时记录比较 | 一致 |

SHA256：

```text
de931a4481b72d92bdf0ebc2f5045fb84a2a9a9e9b1870ecba11aa071fee38b6
```

本地备份目录：`outputs/backups/backup_20261107_072135/`。
备份文件：该目录下的`investment.dump`。

`baseline_errors.log`、`pg_dump.log`、`archive_list_errors.log`均为空。归档目录包含四张表、表数据、主键和外键。哈希一致说明复制后的文件与记录相符，不单独构成可恢复性证明。

## 独立数据库恢复

| 项目 | 实际结果 |
|---|---|
| 原数据库 | investment |
| 新建恢复数据库 | investment_restore_20261107_074315 |
| 恢复参数 | --no-owner --single-transaction --verbose |
| 创建数据库退出码 | 0 |
| 记录开始时间（UTC） | 2026-11-07 07:44:41 |
| 记录结束时间（UTC） | 2026-11-07 07:45:58 |
| 对应香港时间 | 2026-11-07 15:44:41至15:45:58 |
| 恢复退出码 | 0 |

通过新建空库验证恢复，不删除原库数据。记录时间包括命令间的人工操作间隔，不作为纯恢复性能耗时。

`restore.log`记录了schema、四张表、表数据、主键及外键的恢复过程。详细进度写入该日志，因此文件非空不代表失败。

## 核对结果

| 项目 | 备份基线 | 恢复后结果 |
|---|---:|---:|
| clients行数 | 3 | 3 |
| accounts行数 | 2 | 2 |
| documents行数 | 3 | 3 |
| backup_practice.cashflows行数 | 3 | 3 |
| 正金额合计 | 1300.25 | 1300.25 |
| 负金额合计 | -200.50 | -200.50 |
| 净金额 | 1099.75 | 1099.75 |

恢复后的客户记录保留C01、C02和C03。现金流记录为B001/C01/1000.00、B002/C01/-200.50、B003/C02/300.25，与备份基线一致。

| 账户ID | 客户ID | 账户名称 |
|---|---|---|
| A01 | C01 | 模拟账户一 |
| A02 | C02 | 模拟账户二 |

账户内容基线在恢复练习时从原库补录，并非备份时的历史快照。

| 检查 | 退出码或结果 |
|---|---|
| 恢复库基线查询 | 0 |
| 基线diff比较 | 0，差异文件为空 |
| 恢复库账户查询 | 0 |
| 账户内容diff比较 | 0，差异文件为空 |
| 恢复库基线、原库账户、恢复库账户查询错误日志 | 均为空 |

结论：本次独立数据库恢复和所列数据检查通过。文档正文及全部数据库对象内容未逐项比较，不宣称全库逐字节一致。

## 复现步骤

以下命令在Docker Desktop的db容器Exec终端运行。备份目录必须包含已导出的investment.dump及backup_checks.sql。

```bash
backup_dir="/tmp/backup_20261107_072135"
```

本次采用的备份命令（以后应使用新的时间目录，避免覆盖既有证据）：

```bash
pg_dump -U investment -d investment -Fc -f "$backup_dir/investment.dump" 2> "$backup_dir/pg_dump.log"
pg_restore --list "$backup_dir/investment.dump" > "$backup_dir/archive_list.txt" 2> "$backup_dir/archive_list_errors.log"
```

新建独立数据库，再恢复。每一步检查退出码，出错时停止，不继续标记成功：

```bash
restore_db="investment_restore_$(date -u +%Y%m%d_%H%M%S)"
createdb -U investment -T template0 "$restore_db"

pg_restore -U investment -d "$restore_db" --no-owner --single-transaction --verbose "$backup_dir/investment.dump" > "$backup_dir/restore_stdout.log" 2> "$backup_dir/restore.log"
```

`--single-transaction`使恢复在一个事务中执行，错误时退出并回滚。

执行与备份前相同的验证SQL并比较：

```bash
psql -X -U investment -d "$restore_db" -v ON_ERROR_STOP=1 -f "$backup_dir/backup_checks.sql" > "$backup_dir/restored_baseline.txt" 2> "$backup_dir/restored_baseline_errors.log"
diff -u "$backup_dir/baseline.txt" "$backup_dir/restored_baseline.txt"
```

对原库及恢复库分别执行以下SQL，并按account_id排序后比较输出：

```sql
SELECT account_id, client_id, account_name
FROM public.accounts
ORDER BY account_id;
```

通过Files页面将文件导出到电脑。备份和日志不能仅保存在容器/tmp目录中；删除容器可能导致这些临时文件丢失。恢复库暂时保留以供复核。

## 执行证据

原备份证据目录：`outputs/backups/backup_20261107_072135/`。

- `baseline.txt`：备份前行数、客户、现金流和金额。
- `metadata.txt`：备份时间、版本、退出码。
- `investment.dump`：数据库备份。
- `checksum.sha256`：文件校验值。
- `archive_list.txt`：归档对象目录。

恢复文件导出时形成一层同名子目录，实际恢复证据目录为：

```text
outputs/backups/backup_20261107_072135/backup_20261107_072135/
```

- `restore_metadata.txt`：恢复库名称、时间及退出码。
- `restore.log`：恢复过程。
- `restored_baseline.txt`：恢复后行数、客户、现金流及金额。
- `baseline_diff.txt`：基线比较结果，空文件。
- `accounts_source.txt`：恢复练习时补录的原库账户。
- `accounts_restored.txt`：恢复库账户。
- `accounts_diff.txt`：账户内容比较结果，空文件。

文件夹嵌套不影响数据库恢复结果。本文按实际路径引用，不移动或覆盖原始证据。

## 保存范围与参考

提交验证SQL及操作文档；outputs中的备份和日志仅保存在本地，不提交Git。不记录密码或JWT密钥。

- [PostgreSQL 17：pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html)
- [PostgreSQL 17：pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html)
