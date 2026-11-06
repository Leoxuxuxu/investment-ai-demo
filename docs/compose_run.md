# Compose运行与数据库验证

验证日期：2026-11-06。结果依据本次终端执行记录。

## 环境与配置

- 本地Ubuntu/WSL与Docker Desktop，仅用于模拟数据练习。
- API服务：`api`，主机`127.0.0.1:8030`映射到容器`8000`端口。
- 数据库服务：`db`，使用`postgres:17`，内部端口`5432`。
- API通过Compose网络中的服务名`db`连接PostgreSQL。
- `pgdata`命名卷挂载到`/var/lib/postgresql/data`。
- `.env.compose`用于提供数据库账号、密码和JWT密钥，应保持Git忽略且不打包进镜像；本文不记录其值。
- 本练习账号、密码和密钥仅限本地测试，不用于生产。
- 未设置`DATABASE_URL`时，项目数据库模块仍默认使用SQLite；本次容器通过环境变量使用PostgreSQL。

## 启动与初始化

以下命令在Ubuntu的项目根目录执行：

```bash
mkdir -p outputs
set -o pipefail

docker compose --env-file .env.compose up -d --build --wait api
docker compose --env-file .env.compose ps
```

`--build`构建包含最新代码的镜像，`--wait`等待服务运行或达到已配置的健康状态。`api`依赖`db`的健康检查。

首次初始化曾执行：

```bash
docker compose --env-file .env.compose exec -T api python -m src.init_db
```

实际输出为`clients: 2`、`accounts: 2`、`documents: 3`，数据库类型为`postgresql`。这是脚本插入的模拟数据，不是从SQLite迁移的数据。后续持久化验证期间未重新执行初始化脚本。

## 数据保留验证

本次未添加C03，使用已有模拟记录核对。先定义查询函数：

```bash
check_counts() {
  docker compose --env-file .env.compose exec -T api python -c 'from src.repositories.database import show_counts; show_counts()'
}

check_counts | tee outputs/compose_counts_before.log

docker compose --env-file .env.compose restart
docker compose --env-file .env.compose up -d --wait
check_counts | tee outputs/compose_counts_after_restart.log

docker compose --env-file .env.compose down
docker compose --env-file .env.compose up -d --wait
check_counts | tee outputs/compose_counts_after_recreate.log

diff -u outputs/compose_counts_before.log outputs/compose_counts_after_recreate.log
```

| 阶段 | 客户数 | 账户数 | 文档数 | 证据 |
|---|---|---|---|---|
| 重启前 | 2 | 2 | 3 | `outputs/compose_counts_before.log` |
| 重启后 | 2 | 2 | 3 | `outputs/compose_counts_after_restart.log` |
| 容器重建后 | 2 | 2 | 3 | `outputs/compose_counts_after_recreate.log` |
| 数据库故障恢复后 | 2 | 2 | 3 | `outputs/compose_counts_after_recovery.log` |

`diff -u`没有输出，说明重建前后的行数记录一致。重建过程中容器和网络被移除后重新创建，命名卷保留。

重建后还执行了客户内容查询：

```bash
docker compose --env-file .env.compose exec -T api python -c 'from sqlalchemy import select; from sqlalchemy.orm import Session; from src.repositories.database import engine, Client; session = Session(engine); print(session.execute(select(Client.client_id, Client.client_name).order_by(Client.client_id)).all()); session.close()' | tee outputs/compose_clients_after_recreate.log
```

实际结果：

```text
[('C01', '模拟客户一'), ('C02', '模拟客户二')]
```

以上结果支持本次模拟数据在重启和容器重建后保留；行数比较不是对全部字段内容的逐项校验。

## 数据库故障与恢复

检查脚本为`src/check_database.py`，从API容器通过SQLAlchemy执行`SELECT 1`。当前配置最多尝试4次，即首次尝试加3次重试；失败后重试间隔为2秒，连接超时参数为3秒。实际总耗时还包含连接、名称解析等开销，不应简单视为固定3秒。

正常检查：

```bash
docker compose --env-file .env.compose exec -T api python -m src.check_database 2>&1 | tee outputs/db_ready.log
```

停止数据库，保留API容器运行：

```bash
docker compose --env-file .env.compose stop db

docker compose --env-file .env.compose exec -T api python -m src.check_database 2>&1 | tee outputs/db_unavailable.log
result=$?
echo "exit_code=$result" | tee -a outputs/db_unavailable.log
```

恢复数据库并重新检查：

```bash
docker compose --env-file .env.compose up -d --wait db

docker compose --env-file .env.compose exec -T api python -m src.check_database 2>&1 | tee outputs/db_recovered.log
result=$?
echo "exit_code=$result" | tee -a outputs/db_recovered.log

check_counts | tee outputs/compose_counts_after_recovery.log
```

| 场景 | 实际尝试次数 | 结果 | 退出码 | 证据 |
|---|---|---|---|---|
| 正常连接 | 1 | `database_ready`，`result=1` | 未单独记录 | `outputs/db_ready.log` |
| 数据库停止 | 4 | 每次为`OperationalError`，最终`database_check_failed` | 1 | `outputs/db_unavailable.log` |
| 数据库恢复 | 1 | `database_ready`，`result=1` | 0 | `outputs/db_recovered.log` |

`set -o pipefail`使管道可以反映检查脚本失败；`result=$?`紧接检查命令，保存退出码。失败日志只记录错误类型及尝试次数，不记录密码、完整连接串或JWT。

启动时由`depends_on: service_healthy`等待数据库就绪。本次停止数据库模拟运行期间不可用，检查脚本有限重试后明确失败；恢复数据库后重新运行脚本成功。没有在一次重试过程中启动数据库，因此未验证同一次脚本运行中自动恢复成功。

本次没有修改业务接口的数据来源或故障响应。账户查询仍使用模拟字典；`/health`成功不能替代真实数据库连接检查。

## 停止服务与保留数据

```bash
docker compose --env-file .env.compose down
```

此命令移除本Compose项目的容器和网络，保留命名卷。不要添加`-v`，它会删除本项目声明的命名卷及其中的数据库数据。

## 遇到的问题与修复

- Docker引擎连接失败：最初无法连接`dockerDesktopLinuxEngine`；后续已成功构建并运行容器。具体恢复操作未记录，不推断为某项设置变更。
- PostgreSQL执行`PRAGMA`报错：删除重复的无条件SQLite外键监听函数，保留`if engine.dialect.name == "sqlite"`条件内的监听函数，并重建API镜像。
- Bash出现`>`续行提示符：命令单引号未闭合。处理方式是`Ctrl+C`取消不完整输入，再粘贴完整命令；后续完整命令执行成功。

## 保存范围

配置、代码和本文作为项目文件保存。`outputs/`中的日志仅作为本地证据；`.env.compose`中的真实配置值不提交Git。
