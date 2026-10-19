# 项目安装与运行

## 环境要求

- Windows、PowerShell，已安装 Python。
- 输入文件须为真正的 CSV UTF-8 文件，并包含 `client_id`、`account_id`、`date`、`amount` 四列。
- 以下命令均从项目根目录执行。直接调用虚拟环境中的 Python，无需先激活环境。

## 首次安装

进入项目目录：

```powershell
cd "C:\Users\leoxu\Desktop\个人练习\investment-ai-demo"
```

创建虚拟环境；已有 `.venv` 时跳过：

```powershell
python -m venv .venv
```

安装依赖：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 日常运行

新开 PowerShell 终端，先进入项目根目录：

```powershell
cd "C:\Users\leoxu\Desktop\个人练习\investment-ai-demo"
```

查看参数：

```powershell
.\.venv\Scripts\python.exe .\src\main.py --help
```

按默认配置运行：

```powershell
.\.venv\Scripts\python.exe .\src\main.py
```

指定输出目录：

```powershell
.\.venv\Scripts\python.exe .\src\main.py --output .\outputs_check
```

明确指定输入文件与输出目录：

```powershell
.\.venv\Scripts\python.exe .\src\main.py --input .\data\sample\cashflows.csv --output .\outputs_check
```

相对路径以终端当前目录为起点；也可以传入绝对路径。路径包含空格时，请加双引号。

## 输入、输出及日志

- 默认输入：`data/sample/cashflows.csv`。
- 默认输出目录：`outputs`；指定 `--output` 后，以下文件均写入指定目录。
- `clean.jsonl`：正常记录，日期和金额保存为字符串。
- `errors.jsonl`：异常记录及原因。
- `run.log`：追加记录运行编号 `run_id`、开始与结束、处理行数及错误类型；日志同时显示在终端。
- 每次运行会覆盖同名 JSONL 文件，日志则追加写入。

坏日期、空金额等记录级问题进入 `errors.jsonl`，其他有效记录继续处理。缺文件、缺少必需列等程序级问题会使本次运行失败，终端显示错误。

## 检查环境与退出状态

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip --version
```

运行程序后，紧接着执行以下命令查看退出码：`0` 表示成功，非零表示失败。

```powershell
$LASTEXITCODE
```

## 已有验证记录

- 学员已记录默认运行和指定 `outputs_check` 的运行成功，输出正常记录、异常记录和日志文件。
- 辅导验收在隔离副本中验证了默认运行、切换输入、切换输出、缺文件报错及 `--help`，5项全部通过；三个成功运行均输出2条正常记录、3条异常记录。
- 上述验收未改动项目原始输入和练习代码；未重新联网安装依赖或重建虚拟环境。

## 常见问题

- 缺少第三方库：确认使用的是 `.venv` 中的 Python，并执行安装依赖命令。
- 找不到输入文件：确认终端位于项目根目录，检查 `--input` 的路径和文件名。
- CSV 无法读取：确认文件不是仅修改扩展名的 Excel 工作簿。
- 预期目录中没有结果：检查是否使用了 `--output`，并查看指定目录的文件更新时间及 `run.log`。
