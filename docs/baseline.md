\# 学习能力基线



\## 目前会做

\- 创建并使用 Python 虚拟环境。例如：python -m venv .venv

\- 从 CSV 读取记录，清洗后输出 JSONL。例如：pd.read\_csv(), json.dumps()

\- 将金额转换为 Decimal，将日期转换为日期对象。例如：date.fromisoformat(), Decimal()

\- 理解空金额与零金额的区别。

\- 理解 try、except、raise 的基本作用。



\## 需要查资料或参考代码才能做

\- 使用 pathlib 定位文件。例如：Path(\_file\_).resolve()

\- 配置 logging 并生成 run\_id。例如：logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=\[logging.FileHandler(output\_dir / "run.log", encoding="utf-8",), logging.StreamHandler(),])

\- 使用集合和完整记录键识别重复。例如：key = (client\_id, account\_id, cashflow\_date, amount), if key in seen: 

\- 拆分 main、文件读写和清洗模块。



\## 尚未掌握

\- 使用 Git 管理代码版本。

\- 使用 pytest 编写自动化测试。

\- 通过配置切换输入文件和输出目录。



\## 本阶段目标

独立完成一个现金流数据清洗程序：

读取 CSV，检查字段，清洗数据，识别重复，

将正常记录和异常记录分别输出，并记录运行日志。



\## 当前主要困难

\- 根据实际情况填写，例如：

&#x20; 看示例能够理解，但独立编写异常处理时还需要参考。

