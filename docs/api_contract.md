# API 接口约定

本文根据当前 src/api.py 整理，描述本地模拟接口，不代表已连接真实客户系统。文档中的状态码及响应为实现约定和预期结果，尚未在本次文档编写中执行HTTP请求验证。

## 启动与访问

在Git Bash中进入项目根目录，激活虚拟环境后启动：

```bash
cd "/c/Users/leoxu/Desktop/个人练习/investment-ai-demo"
source .venv/Scripts/activate
python -m uvicorn src.api:app --reload
```

- 本地地址：http://127.0.0.1:8000
- 交互式接口文档：http://127.0.0.1:8000/docs
- OpenAPI描述：http://127.0.0.1:8000/openapi.json
- 响应数据格式：JSON。
- 以下接口均使用GET方法，不需要请求体或认证。当前未实现身份认证与客户权限隔离，不用于真实客户资料。
- 停止服务：在运行服务的终端按Ctrl + C。

## 接口一：健康检查

**请求：** GET /health

用途：确认当前服务能够响应请求，不检查数据库或其他外部服务的可用性。

预期状态：200 OK。

```json
{"status": "ok"}
```

## 接口二：查询模拟客户清单

**请求：** GET /clients

无需路径参数或查询参数。返回代码中固定的C01、C02模拟客户，尚未实现筛选与分页。

预期状态：200 OK。

```json
[
  {"client_id": "C01", "client_name": "模拟客户一"},
  {"client_id": "C02", "client_name": "模拟客户二"}
]
```

## 接口三：按账户ID查询

**请求：** GET /accounts/{account_id}

花括号表示路径参数占位位置，实际访问时不输入花括号，例如 /accounts/A01。

### 参数规则

| 参数 | 位置 | 类型 | 必填 | 规则 |
|---|---|---|---|---|
| account_id | URL路径 | 字符串 | 是 | 大写A开头，后接两位ASCII数字；正则为 ^A[0-9]{2}$ |

- 区分大小写：A01符合格式，a01不符合。
- 整个ID共3个字符，不接受前后空格，不自动补零或转换大小写。
- 格式合法不代表账户存在；当前只包含A01、A02。
- A01属于C01，A02属于C02。此对应关系来自固定模拟数据，并非真实权限验证。

### 成功响应

请求 /accounts/A01，预期状态200 OK：

```json
{
  "account_id": "A01",
  "client_id": "C01",
  "account_name": "模拟账户一"
}
```

请求 /accounts/A02，预期状态200 OK：

```json
{
  "account_id": "A02",
  "client_id": "C02",
  "account_name": "模拟账户二"
}
```

### 格式合法但账户不存在

请求 /accounts/A99，预期状态404 Not Found：

```json
{"detail": "账户不存在"}
```

实现使用 raise HTTPException(status_code=404, detail="账户不存在")，返回真实404状态，不是仅在200响应中放入错误文字。

### 参数格式错误

请求 /accounts/a01、/accounts/A1 等，预期状态422 Unprocessable Entity。FastAPI在进入查询函数之前校验路径参数。

响应detail为校验错误列表，其中包含参数位置、错误类型和说明。具体错误文本可能随FastAPI/Pydantic版本变化，不在本约定中固定整段内容。应检查状态码与错误位置是否对应account_id。

### 缺少路径段

请求 /accounts/ 没有匹配的接口，预期状态404 Not Found，默认响应：

```json
{"detail": "Not Found"}
```

此404表示路由未匹配，与A99进入查询函数后返回的“账户不存在”不同。当前也未定义根路径 /，直接访问根地址返回404不表示启动失败。

## 手动验证清单

在 /docs 中选择接口，点击Try it out，填写参数并Execute，核对响应状态与内容。浏览器直接访问也可查看JSON，但状态码需通过开发者工具的Network面板或接口文档查看。

| 请求 | 预期状态 | 检查内容 |
|---|---|---|
| GET /health | 200 | status为ok |
| GET /clients | 200 | 返回C01、C02两条模拟客户 |
| GET /accounts/A01 | 200 | 账户A01，客户C01 |
| GET /accounts/A02 | 200 | 账户A02，客户C02 |
| GET /accounts/A99 | 404 | detail为账户不存在 |
| GET /accounts/a01 | 422 | account_id格式错误 |
| GET /accounts/A1 | 422 | account_id格式错误 |
| GET /accounts/ | 404 | 没有匹配的路由 |

实际调用后记录结果或保存请求与响应截图；不要仅根据预期清单认定验证已通过。

## 当前范围

- 数据全部写在代码中，没有连接数据库或外部API。
- 没有新增、修改、删除接口。
- 尚未定义统一错误代码、request_id或正式响应模型，后续学习时再补充。
- 本文件与代码一同由Git管理；接口行为变化后同步更新。

## 实际调用记录

- 验证日期：
- GET /health：
- GET /clients：
- GET /accounts/A01：
- GET /accounts/A02：
- GET /accounts/A99：
- GET /accounts/a01：
- 截图位置：docs/screenshots/