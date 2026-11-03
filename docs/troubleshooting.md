# 上传故障定位

## 定位步骤

1. 查看API响应状态码及request_id。

2. 按request_id搜索outputs/api.log。

3. 找到request_finished，检查接口、耗时、状态及异常类型。

4. 找到同编号的业务日志，判断处理在哪一步失败。

5. 若为500，再检查同编号的internal_error及诊断堆栈。

6. 修复后重新请求，使用新的request_id核对结果。

## 本次模拟场景

user_a向C01上传缺少amount列的CSV。

预期：

- API返回400。

- 业务层记录upload_validation_failed。

- API层记录request_finished。

- 两条日志使用同一个request_id。

- 失败请求不保存上传批次。

实际状态码：400

实际request_id：1678acc0d9f644e09018227b2afbc9be

实际关联日志条数：2

以上结果已根据2026-11-03 17:05:33的实际日志核对。

## 统计口径

只统计event为request_finished的新格式日志。

status大于等于400计为失败，分别统计4xx和5xx。

业务事件和异常堆栈不重复计数。

统计包含文档页面等请求，不包括旧格式日志。

200响应中的行级错误不计为HTTP失败。

统计结果：outputs/log_summary.json。

## 日志样例

脱敏样例：outputs/log_sample_sanitized.jsonl。

仅保留允许的诊断字段。

实际request_id替换为sample-upload-001。

不保留用户/客户标识、请求体、密码或token。

诊断堆栈留在本地日志，不写入API响应。

日志、统计输出及样例保存在已忽略的outputs目录。
