# HTTP响应与统一错误约定

验证日期：2026-10-24。使用项目虚拟环境中的httpx ASGITransport（进程内请求），对当前代码补齐缺失导入后的隔离副本测试；未启动真实外部服务。以下为实际测试结果，不代替学员的手工调用练习。

## 状态码规则

|状态|场景|
|---|---|
|200|查询成功，或当前POST只校验并返回现金流|
|201|以后实际创建资源时使用；当前接口未实现，不伪造201测试|
|404|账户不存在或路由不存在|
|422|路径参数或请求体未通过校验|
|500|未处理的内部异常|

## 统一错误结构

```json
{
  "code": "NOT_FOUND",
  "message": "账户不存在",
  "request_id": "ed96c0f5b9fb4b54932e0ba796f6bcac",
  "details": []
}
```

code为稳定错误代码，message为可读提示，request_id为本次请求编号，details记录字段位置及错误类型。错误响应头X-Request-ID与响应体request_id相同；成功响应在响应头中提供编号。422不再使用旧版detail列表，而使用details中的field和type；相关测试与接口文档须同步。

## 实际验证结果

|场景|请求|实际状态|
|---|---|---|
|health|GET /health|200|
|clients|GET /clients|200|
|account|GET /accounts/A01|200|
|negative|POST /cashflows|200|
|missing_account|GET /accounts/A99|404|
|missing_route|GET /not-a-route|404|
|bad_account_id|GET /accounts/a01|422|
|empty_id|POST /cashflows|422|
|bad_date|POST /cashflows|422|
|bad_amount|POST /cashflows|422|
|missing_field|POST /cashflows|422|
|extra_field|POST /cashflows|422|
|internal_error|GET /accounts/A01|500|

## 代表性响应

### empty_id

```json
{
  "code": "VALIDATION_ERROR",
  "message": "输入格式有误，请检查指定字段",
  "request_id": "cd3e7a82cb734b28a163d6372a6c7067",
  "details": [
    {
      "field": "body.client_id",
      "type": "string_pattern_mismatch"
    }
  ]
}
```

### internal_error

```json
{
  "code": "INTERNAL_ERROR",
  "message": "服务内部错误，请稍后重试",
  "request_id": "341d79296bcd46ef92cc351c3a8d6c51",
  "details": []
}
```

## 内部信息检查

- 上述13个响应均未出现测试哨兵中的内部路径、模拟密钥、异常类型或Traceback。未使用真实密钥。
- 通过临时替换隔离副本的账户数据对象模拟内部异常，响应为500及固定提示；测试结束恢复对象，未新增故障路由。
- 对应日志含相同request_id和完整堆栈，异常原文仅保存在服务端日志，不出现在响应体中。日志包含排错信息，不随公开接口返回。
- 422未回显错误输入值。此为本次场景核验，不代表穷尽所有敏感信息泄漏情况。
- 当前api.py缺失FastAPI、Pydantic、日期及金额等导入，已补齐导入并同步回项目；功能代码未改动。
- 尚未运行或更新原有pytest测试；旧版断言若读取detail/loc，需要改为details/field。
