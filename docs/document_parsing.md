# 文档解析练习

## 数据范围

所有文件均为人工创建的合成学习资料。
不包含公司原始资料、真实客户信息或凭据。

## 预期抽取结果

| 文档ID | 文件 | 页码 | 类型 | 预期内容 |
|---|---|---|---|---|
| DOC01 | text_report.pdf | 1 | 文本PDF | S01、C01、A01、2026-07-01、100.50 |
| DOC02 | scanned_report.pdf | 1 | 图片型PDF | 图片包含与DOC01相同的字段；本次不执行OCR |
| DOC03 | table_report.pdf | 1 | 表格PDF | Synthetic Cashflows表，1行表头、2行数据 |

## 字段核对

- DOC01：source_id=S01，client_id=C01，account_id=A01，
  date=2026-07-01，amount=100.50。
- DOC03第一条：source_id=S02，金额100.50。
- DOC03第二条：source_id=S03，金额-20.25。
- 金额的负号和小数位必须保留。
- 页码从1开始。
- 表名暂由配置人工标注，不宣称自动识别。

## 首次三份文档实际结果

核对日期：2026-11-14。

证据：用户提供的运行输出、DOC01正文及DOC03表格JSON。运行退出码为0。

| 文档ID | 页码 | 文本字符数 | 表格数 | 程序状态 | 核对结论 |
|---|---|---|---|---|---|
| DOC01 | 1 | 174 | 0 | extracted_unverified | 正文中的5个预期字段全部匹配 |
| DOC02 | 1 | 0 | 0 | needs_review | 正确提示需要OCR；本次未执行OCR，未完成扫描件内容抽取 |
| DOC03 | 1 | 204 | 1 | extracted_unverified | 表格为3行6列，包含1行表头与2行数据，内容匹配 |

### DOC01正文核对

抽取正文包含以下字段，与合成原文一致：

```text
source_id: S01
client_id: C01
account_id: A01
date: 2026-07-01
amount: 100.50
```

同时保留标题、合成数据说明及申购现金流描述。

### DOC03表格核对

- 表格ID：`DOC03-P1-T1`。
- 表格序号：`1`。
- 表名：`Synthetic Cashflows`。
- 表名来源：`manual_config`，由配置人工标注，并非自动识别标题。

| source_id | client_id | account_id | date | amount | currency |
|---|---|---|---|---|---|
| S02 | C01 | A01 | 2026-07-01 | 100.50 | CNY |
| S03 | C01 | A01 | 2026-07-02 | -20.25 | CNY |

金额仍为字符串；小数位及负号均保留正确。

### 运行问题与范围说明

- 首次运行经`tee`输出时出现中文乱码，但程序退出码为0；已贴出的正文和表格字段正确。
- 已建议使用以下命令明确启用UTF-8；后续五份文档运行日志已确认中文正常：

```bash
set -o pipefail
python -X utf8 -m src.practice_document_parsing 2>&1 \
  | tee outputs/document_demo/parsing_run.log
echo "运行退出码: $?"
```

- `extracted_unverified`表示已抽取但程序尚未自动验证字段；上述匹配结论来自人工核对，不改变JSON中的程序状态。
- 退出码0表示脚本运行完成，不表示扫描件已完成OCR。
- 本次只验证三份合成单页PDF，不代表复杂排版、多页表格或真实业务文档的解析效果。
- 正文与结构化表格可能包含重复内容，后续构建检索资料时再处理。

结果文件：`outputs/document_demo/parsed_documents.json`。
运行日志：`outputs/document_demo/parsing_run.log`。

## 五份文档检查

2026-11-14核对解析JSON与运行日志：共5份，2份extracted_unverified、2份needs_review、1份failed。用户运行退出码1，符合包含故意损坏样例的预期；另直接调用解析函数复核了五份状态和表格金额。

### 人工核对表

| 文档ID | 类型 | 预期 | 本轮实际结果 | 核对结论 |
|---|---|---|---|---|
| DOC01 | 文本PDF | 五个业务字段完整保留 | extracted_unverified，174字符 | 五字段匹配 |
| DOC02 | 图片型PDF | needs_review，提示需要OCR | needs_review，0字符 | 符合预期，OCR未执行 |
| DOC03 | 表格PDF | 3行6列，金额及列对应正确 | extracted_unverified，1张表 | 逐列匹配，金额准确 |
| DOC04 | 空白PDF | needs_review，不当作有效内容 | needs_review，0字符 | 符合预期 |
| DOC05 | 损坏PDF | failed，记录错误类型，继续处理其他文档 | failed，PdfminerException | 错误明确记录，整批结果已保存 |

### 表格错列检查

逐项核对DOC03，而不只检查行数：

- source_id列：S02、S03。
- client_id列：C01、C01。
- account_id列：A01、A01。
- date列：2026-07-01、2026-07-02。
- amount列：100.50、-20.25。
- currency列：CNY、CNY。

本轮是否发现错列：本样例未发现错列。
如果未发现，只记录“本样例未发现错列”，不推断所有PDF表格都能正确解析。

### 失败处理

每份文档独立处理。失败文档保存failed状态和错误类型，
完整异常堆栈写入本地日志，其他文档继续处理。

整批结果保存后，如果存在failed文档，程序返回退出码1。
空白内容或需要OCR的文档标记为needs_review，不作为已验证的检索资料。

### 扫描件限制

当前使用pdfplumber，不执行OCR。

扫描件只有图片时，不能通过普通文本抽取得到图片中的文字。
抽取结果为空不等于原文没有内容，需要结合页面图像判断。

后续引入OCR后，仍应人工核对账户ID、日期、金额、小数点和负号。
带有OCR文本层的扫描件可能抽出文字，但不代表文字一定正确。

### 证据文件

- 原始样例：data/document_demo/下的五份PDF。
- 解析结果：outputs/document_demo/parsed_documents.json。
- 运行输出：outputs/document_demo/parsing_run.log。
- 诊断日志：outputs/document_demo/parsing_errors.log。
- 人工核对记录：本文档。

本次全部样例为合成学习资料，不包含真实公司或客户信息。