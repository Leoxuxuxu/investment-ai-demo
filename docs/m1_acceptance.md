# M1 阶段验收

日期：2026-11-12
范围：个人学习项目、模拟投资数据

| 验收项 | 证据 | 当前状态 |
|---|---|---|
| API分层与依赖注入 | docs/architecture.md、src/ | 已有实现 |
| 上传、清洗、批次入库与报告 | docs/e2e_flow.md、tests/test_e2e.py | 临时SQLite验证通过 |
| 权限与失败路径 | tests/test_permissions.py、tests/test_e2e.py | 已有测试通过记录 |
| 全套回归 | outputs/e2e/full_tests.log | 上次64 passed，需记录本次复现结果 |
| Docker与Compose | Dockerfile、compose.yaml、docs/compose_run.md | 旧版本已有验证 |
| 备份恢复 | docs/backup_restore.md | 已有模拟数据库恢复记录 |
| 版本回滚 | docs/release_rollback.md | v1/v2回滚已有验证 |
| 产品及部署文档 | docs/prd.md、docs/system_design.md | 已完成内容核对 |
| 干净环境安装及业务流程 | 本文后续记录 | 待执行 |
| 新版PostgreSQL批次入库及结构迁移 | 待补充 | 尚未验证 |

## 本次干净环境记录

- 源代码提交号：待填写
- 操作系统及Python版本：待填写
- 新目录：待填写
- 依赖安装退出码：待填写
- pip check结果：待填写
- 数据库初始化结果：待填写
- 全套测试结果：待填写
- 真实登录结果：待填写，不记录密码或token
- 上传结果及batch_id：待填写
- A01查询结果：待填写
- 异常报告内容：待填写
- 问题及修复：待填写

## 边界

本次使用全新目录、虚拟环境和SQLite数据库，
不沿用原项目的.env、数据库或outputs。

这不是全新操作系统，也不能代替Docker和PostgreSQL验证。
旧镜像的部署证据不能直接证明新版批次持久化已部署成功。