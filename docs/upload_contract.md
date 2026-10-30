# CSV上传与清洗接口

POST /uploads，multipart/form-data，文件字段名file。在/docs中选择文件并Execute。

最大文件内容1 MiB（1048576字节），扩展名.csv（大小写均可），UTF-8或UTF-8 BOM。必需列：client_id、account_id、date、amount；不接受重复列名和字段数不匹配的行。允许额外列，清洗结果仅保留业务字段。MIME为辅助检查，不证明文件内容合法。

- 200：解析成功，返回total_rows、clean_count、error_count、clean、errors。200可以包含行级错误，不代表每行合法。金额序列化为字符串，日期为YYYY-MM-DD；负金额保留。错误行号从第一条数据算1，不含表头。
- 400：缺列、编码错误、空文件、CSV结构错误。
- 413：文件内容超过上限。
- 415：扩展名或MIME不支持。
- 422：未提供file字段。

文件只在内存中读取并清洗，不落盘、不插入数据库，故返回200而非201。业务层接收bytes，不接收HTTP Request；继续调用现有clean_cashflows。当前清洗函数未校验ID正则及客户账户关系，不能将上传成功理解为这些关系已经核验。

读取上限+1字节用于检查文件内容大小；框架会先解析multipart，本实现不是整个HTTP请求体的流量限制。实际部署需另设代理/服务端请求体限制。

## 四份本地模拟输入

outputs/upload_samples/下：valid.csv（2行，含负金额）、missing_column.csv（缺amount）、wrong_extension.txt（错误扩展名）、too_large.csv（超过1 MiB）。均为模拟数据，outputs已忽略。无需访问真实客户网站。

启动命令：python -m uvicorn src.app:app --reload，然后访问http://127.0.0.1:8000/docs。

## 本次接口调用记录（2026-10-30）

使用模拟文件with_errors.csv上传成功后取得批次ID `993087208cdb4d4da26ed721be43b6e4`，总计3行：1条合法记录、2条异常记录。调用`GET /reports/993087208cdb4d4da26ed721be43b6e4`成功，导出文件为`outputs/errors-993087208cdb4d4da26ed721be43b6e4.csv`。核对CSV仅包含第2行坏日期（日期无效）和第3行空金额两项；合法的第1行未出现在异常报告中。

本地测试日志：`outputs/upload_tests.log`（9 passed）及`outputs/upload_full_tests.log`（47 passed，1条既有弃用警告）。输出文件和日志位于已忽略的`outputs/`，不提交。