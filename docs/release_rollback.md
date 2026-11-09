# 版本发布与回滚练习

## 范围

仅使用本地模拟项目及 PostgreSQL 测试数据库。
本次切换 API 镜像，保留数据库容器和命名卷。

## 版本记录

| 版本 | Git 提交 | 镜像标签 | 说明 |
|---|---|---|---|
| v1 | d4b2b68 | investment-ai-demo:v1 | 新增版本接口前的应用代码 |
| v2 | 64c7203 | investment-ai-demo:v2 | 新增 GET /version，支持选择镜像版本 |

v1 标签中的 Compose 仍引用 d23。
此前构建 v1 镜像时，工作区已修改镜像版本配置。
应用代码对应 v1 基线，但 Compose 配置与标签不完全一致。

v1 镜像 ID（容器与本地镜像一致）：`sha256:1d7922baa160cf6ddd57c8f4bd45c0b6b43e3a41a95442b79caebf3dc22fa97e`。

## 回滚命令

在 Ubuntu 项目目录执行：

    export APP_VERSION=v1
    docker compose --env-file .env.compose up -d --no-build --no-deps --wait api

不重新构建 v1，不删除数据库命名卷，不运行初始化脚本。

## 实际核验结果

核验日期：2026-11-09。依据：本次用户提供的终端执行结果。

| 检查 | 预期 | 实际 |
|---|---|---|
| 容器镜像 ID | 与本地 v1 镜像一致 | 一致，运行 investment-ai-demo:v1 |
| GET /health | 200 | 200，通过 |
| GET /version | 404 | 404，符合 v1 无此接口的预期 |
| user_a 查询 A01 | 200 | 待验证：尚未提供本次回滚后的结果 |
| user_a 查询 A02 | 403 | 待验证：尚未提供本次回滚后的结果 |
| API 容器连接 PostgreSQL | SELECT 1 成功 | postgresql，返回 1，脚本退出码 0 |
| 三表行数比较 | 一致 | clients=3、accounts=2、documents=3；diff 退出码 0 |
| 数据库结构比较 | 一致 | diff 退出码 0，无差异 |
| 三表数据内容比较 | 一致 | diff 退出码 0，无差异 |

账户 API 当前使用模拟数据源；数据库连接和数据核对单独执行。
以上为指定路径的验证，不代表完整回归测试。

## 故障与处理

v1、v2 启动后曾出现首次主机请求连接重置，
再次请求成功；原因尚未确定。

本次回滚提供的输出未显示其他错误。结构、行数和数据导出退出码均为 0；结构和数据比较仅过滤 pg_dump 的随机 restrict / unrestrict 标记。

证据保存在 outputs/releases/：rollback_health.txt、rollback_version.txt、rollback_db_check.txt、before_rollback_*、after_rollback_* 及 rollback_counts_diff.txt、rollback_schema_diff.txt、rollback_data_diff.txt。

## 数据库不兼容时的处理

停止直接回滚，先在独立测试库验证兼容迁移或恢复方案。
保留当前数据，评估旧备份之后的新数据。
镜像回滚不能恢复被修改或删除的数据。

## 结论

镜像回滚、健康接口及本次数据库核对已通过。旧应用可以连接现有数据库，结构和三张指定表的数据保持一致。账户查询与权限两项仍待补充，尚未完成全部预定核验，不代表完整回归测试。
当前运行版本：v1。