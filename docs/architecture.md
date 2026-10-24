# 三层结构与依赖注入

## 调用与数据流

```text
浏览器 / API测试 → app.py → api/routes.py
                              │ Depends调用数据提供函数
                              ▼
                   repositories/accounts.py
                     提供模拟账户字典
                              │
                              ▼
                   services/accounts.py
                   get_account(账户ID, 字典)
                              │
                              ▼
                  API层转换成HTTP响应
```

这是本阶段的轻量实现：API层组装数据源与业务函数，业务层不主动读取固定仓库，也不接收Request、Depends或HTTPException。

## 职责

|位置|职责|
|---|---|
|src/app.py|创建应用，配置日志、中间件、统一错误处理及注册路由|
|src/api/routes.py|验证HTTP参数，通过Depends获取数据，将业务异常转换为404|
|src/schemas.py|定义Pydantic输入与响应模型|
|src/services/accounts.py|接收字符串和字典，查询账户；不存在时抛出AccountNotFoundError|
|src/services/cleaning.py|清洗传入记录，不读取HTTP请求|
|src/repositories/accounts.py|保存并提供默认模拟账户字典；原find_account暂保留兼容，业务层不再调用它|
|src/repositories/data_io.py|CSV/JSONL文件读写|

## Depends如何切换数据源

路由参数写为 `accounts: Annotated[dict, Depends(get_accounts_source)]`。FastAPI先调用提供函数取得字典，再执行路由。路由调用 `get_account(account_id, accounts)`；业务函数不关心字典来自哪里。

测试使用 `app.dependency_overrides[get_accounts_source] = lambda: alternate` 提供另一份模拟字典。在此期间A88可查，默认数据源中的A01不可查，证明切换生效。测试结束必须恢复依赖覆盖，避免影响其他测试。此例未增加生产环境配置、数据库连接或真实外部服务。

## 为什么更便于测试

- 业务单元测试直接调用 `get_account("A01", sample_accounts)`，无需启动服务、创建HTTP请求或连接真实数据库。
- 用空字典或不含目标账户的字典即可测试不存在场景；业务层抛普通异常，API层单独负责404。
- API测试通过替换依赖检查组装逻辑与响应；TestClient在进程内运行，不需要另开Uvicorn。
- 测试替代数据互相隔离，返回账户使用浅复制，修改当前平面结构的返回值不会改动源字典。

## 运行与验证

项目根目录激活虚拟环境后：

```bash
python -m pytest tests/test_accounts.py -v
python -m pytest -v
python -m uvicorn src.app:app --reload
```

新增测试由辅导方协助编写；运行结果以实际输出为准，不据此推断学员已经独立掌握依赖注入。
