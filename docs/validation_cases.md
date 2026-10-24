# 现金流输入验证记录

接口：`POST /cashflows`。

记录依据：学员按五种场景依次提供的响应JSON文件。实际响应体如下完整保留；请求根据此前练习模板及响应中的错误输入整理，除响应明确包含的字段外，未逐字段核验原始请求。

五种场景的实际HTTP状态均为 **422**，由学员在 `/docs` 中逐项确认。下列JSON文件保存完整响应体，状态码依据学员确认记录。

## 汇总

| 场景 | 实际错误类型 | 错误位置 | 实际状态（学员确认） |
|---|---|---|---|
| 空客户ID | `string_pattern_mismatch` | `body / client_id` | 422 |
| 非法日期 | `date_from_datetime_parsing` | `body / date` | 422 |
| 非数字金额 | `decimal_parsing` | `body / amount` | 422 |
| 缺少必填字段 | `missing` | `body / amount` | 422 |
| 额外不允许字段 | `extra_forbidden` | `body / unexpected` | 422 |

## 1. 空客户ID

请求示例（按练习模板整理）：

```json
{
  "client_id": "",
  "account_id": "A01",
  "date": "2026-07-01",
  "amount": "100"
}
```

实际HTTP状态：422（学员在 `/docs` 中确认）。

实际响应体：

```json
{
  "detail": [
    {
      "type": "string_pattern_mismatch",
      "loc": [
        "body",
        "client_id"
      ],
      "msg": "String should match pattern '^C[0-9]{2}$'",
      "input": "",
      "ctx": {
        "pattern": "^C[0-9]{2}$"
      }
    }
  ]
}
```

说明：client_id必须符合大写C加两位数字的格式，空字符串不合法。

原始响应文件：[response_1792736288189.json](response_1792736288189.json)。

## 2. 非法日期

请求示例（按练习模板整理）：

```json
{
  "client_id": "C01",
  "account_id": "A01",
  "date": "2026-02-30",
  "amount": "100"
}
```

实际HTTP状态：422（学员在 `/docs` 中确认）。

实际响应体：

```json
{
  "detail": [
    {
      "type": "date_from_datetime_parsing",
      "loc": [
        "body",
        "date"
      ],
      "msg": "Input should be a valid date or datetime, day value is outside expected range",
      "input": "2026-02-30",
      "ctx": {
        "error": "day value is outside expected range"
      }
    }
  ]
}
```

说明：2月30日不存在，日期转换失败。

原始响应文件：[response_1792736390195.json](response_1792736390195.json)。

## 3. 非数字金额

请求示例（按练习模板整理）：

```json
{
  "client_id": "C01",
  "account_id": "A01",
  "date": "2026-07-01",
  "amount": "abc"
}
```

实际HTTP状态：422（学员在 `/docs` 中确认）。

实际响应体：

```json
{
  "detail": [
    {
      "type": "decimal_parsing",
      "loc": [
        "body",
        "amount"
      ],
      "msg": "Input should be a valid decimal",
      "input": "abc"
    }
  ]
}
```

说明：abc无法转换为Decimal金额。

原始响应文件：[response_1792736424451.json](response_1792736424451.json)。

## 4. 缺少必填字段

请求示例（按练习模板整理）：

```json
{
  "client_id": "C01",
  "account_id": "A01",
  "date": "2026-07-01"
}
```

实际HTTP状态：422（学员在 `/docs` 中确认）。

实际响应体：

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": [
        "body",
        "amount"
      ],
      "msg": "Field required",
      "input": {
        "client_id": "C01",
        "account_id": "A01",
        "date": "2026-07-01"
      }
    }
  ]
}
```

说明：amount没有默认值，必须提供；缺失不能当作零。

原始响应文件：[response_1792736436482.json](response_1792736436482.json)。

## 5. 额外不允许字段

请求示例（按练习模板整理）：

```json
{
  "client_id": "C01",
  "account_id": "A01",
  "date": "2026-07-01",
  "amount": "100",
  "unexpected": "test"
}
```

实际HTTP状态：422（学员在 `/docs` 中确认）。

实际响应体：

```json
{
  "detail": [
    {
      "type": "extra_forbidden",
      "loc": [
        "body",
        "unexpected"
      ],
      "msg": "Extra inputs are not permitted",
      "input": "test"
    }
  ]
}
```

说明：模型设置extra="forbid"，拒绝未定义的unexpected字段。

原始响应文件：[response_1792736447002.json](response_1792736447002.json)。

## 合法负现金流与自动化测试

客户、账户是否存在及其归属需要单独的业务验证。

合法负金额请求示例（尚无本次响应证据）：

```json
{"client_id":"C01","account_id":"A01","date":"2026-07-01","amount":"-100.50"}
```

预期返回200，并保留负金额。后续使用tests/test_api.py检查五种坏输入返回422且错误位置正确，同时检查正数、负数和零均可接受。具体错误文字可能随库版本变化，不宜对完整错误文案进行硬编码断言。

- 五种响应体：已整理，错误类型与练习场景一致。
- 五种实际HTTP状态：学员已确认全部为422。
- 负金额实际调用结果：待记录。
- 自动化测试命令：`python -m pytest tests/test_api.py -v`。
- 自动化测试实际结果：待运行并记录，不根据响应文件推断测试通过。

负现金流可能表示资金流出，不能仅因金额小于零就拒绝。金额应根据业务约定解释；当前模型允许有限的正数、负数和零，但拒绝缺失、非数字及非有限金额。
