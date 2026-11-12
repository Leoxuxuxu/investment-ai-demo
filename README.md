# 投资资料处理与规则校验助手

`investment-ai-demo` 是一个使用模拟投资数据的个人学习项目。项目计划将资料导入、数据清洗、账户查询、业务规则检索和异常报告串联起来，帮助投资数据处理人员减少重复操作，并追查数据问题。

当前已实现 FastAPI 接口、客户权限、CSV上传清洗、批次持久化与去重、账户查询及异常CSV报告。账户和权限使用模拟数据，批次按JSON存入数据库；保留命令行JSONL输出。向量检索、AI问答和独立业务前端尚未实现。

## 目标用户

- **投资数据分析人员**：整理客户和账户的现金流资料，检查数据后用于后续分析。
- **数据复核人员**：查看异常记录、原始值和错误原因，判断哪些数据需要修正。
- **业务规则维护人员**：后续维护客户及账户规则，帮助分析人员找到有来源依据的处理要求。

这些是项目设计面向的用户角色，不代表已经有真实用户使用本项目。

## 业务痛点

1. **重复整理耗时**：不同文件需要反复读取、检查和整理，容易出现遗漏。
2. **金额和日期格式不统一**：金额可能为空或不是数字，日期可能无效，直接用于分析会产生错误。
3. **重复记录难发现**：同一条现金流重复出现，可能造成后续汇总金额偏大。
4. **账户及规则查询分散**：客户、账户和业务要求分布在不同资料中，人工查找和核对不方便。
5. **异常难追查**：只提示“处理失败”不足以定位问题，需要保留记录编号、原始数据和具体原因。

## 五个业务场景

### 场景一：上传或导入资料

**用户需求**：将需要处理的投资资料交给程序，减少重复复制和整理。

- 输入：包含 `client_id`、`account_id`、`date`、`amount` 的 CSV UTF-8 文件。
- 当前做法：通过 `/docs` 调用 `POST /uploads`，提交目标客户ID和CSV；也可使用命令行读取本地CSV。
- 当前处理：检查文件类型、大小、必需列和客户账户归属，保存批次；同客户相同清洗结果重复提交返回409。
- 预期价值：统一资料入口，为清洗和追踪来源提供基础。

**当前状态：已实现上传API和批次管理，可通过Swagger UI操作；尚无独立业务前端。**

### 场景二：清洗现金流数据

**用户需求**：将原始记录转换为后续程序能够处理的数据，并区分正常和异常记录。

- 输入：从 CSV 读取的记录列表。
- 处理：去除字段首尾空格，将金额转换为 `Decimal`、日期转换为日期对象。
- 检查：空金额、非数字或非有限金额、无效日期，以及完整记录键重复。
- 输出：正常列表 `clean` 和异常列表 `errors`。
- 预期价值：减少不合格数据进入后续分析，保留需要人工复核的记录。

当前练习以“客户编号、账户编号、转换后的日期和金额”组成完整记录键，保留第一条，后续相同记录列为重复。真实业务中需另行确认是否应使用交易编号，以免误判两笔相同金额的交易。

**当前状态：清洗函数负责数据质量检查；上传API负责CSV必需列和模拟客户账户归属检查，正常行与异常行均检查权限。**

### 场景三：查询客户与账户

**用户需求**：根据客户或账户编号，查询对应资料并核对账户归属。

- 当前输入：已认证用户和账户编号。
- 当前处理：查询模拟账户清单，在服务端检查该用户是否拥有客户权限。
- 当前输出：账户信息，或格式错误422、不存在404、无权限403；尚不提供按月份查询现金流。
- 预期价值：减少手工查表，并为后续客户权限隔离提供依据。

**当前状态：已实现模拟客户、账户查询及服务端权限检查，不代表真实客户资料核验。**

### 场景四：检索业务规则

**用户需求**：查询某客户、账户或处理场景适用的业务规则，并知道规则来自哪里。

- 计划输入：客户及账户范围，以及自然语言问题，例如“该账户的现金流日期应该如何填写？”
- 当前处理：先按客户权限筛选模拟文档，再执行关键词匹配；向量检索和RAG为后续计划。
- 计划输出：相关规则、来源位置；证据不足时澄清或说明无法确认。
- 预期价值：减少查找资料的时间，让处理依据便于复核。

**当前状态：已实现模拟文档关键词检索与权限筛选；尚未接入向量检索或AI问答。**

### 场景五：输出异常报告

**用户需求**：看到哪些记录未通过检查、为什么失败，以便修正后重新处理。

- 输入：清洗函数返回的 `clean` 和 `errors`。
- 当前输出：命令行写入 `outputs/clean.jsonl`、`outputs/errors.jsonl`；API通过 `GET /reports/{batch_id}` 返回异常CSV。
- 异常内容：记录编号、原始记录及原因，例如“金额为空”“日期无效”“重复记录”。
- API行为：报告存在异常且用户有客户权限时返回CSV；批次不存在404、无权限403、无异常行409。
- 预期价值：让问题定位到具体记录，避免把错误金额静默替换为零。

**当前状态：已实现JSONL及批次异常CSV；尚未实现图形报表和修正闭环。**

## 当前API流程

登录并Authorize → 上传CSV → 清洗及全部记录权限检查 → 批次去重及事务入库 → 返回batch_id → 按权限导出异常CSV。

## 命令行清洗流程

```text
读取 cashflows.csv
    ↓
转换为 records（记录列表）
    ↓
clean_cashflows(records)
    ↓
分别得到 clean 和 errors
    ↓
写入 clean.jsonl 和 errors.jsonl
```

## 文件结构与职责

```text
investment-ai-demo/
├── README.md                    项目用途、场景与运行入口
├── requirements.txt             当前环境依赖清单
├── data/sample/cashflows.csv     模拟输入数据
├── docs/
│   ├── data_rules.md             字段含义与合法性规则
│   └── setup.md                  安装与运行说明
├── src/
│   ├── main.py                  定位文件并组织读取、清洗和输出
│   ├── app.py                   FastAPI入口
│   ├── api/routes.py            API路由
│   ├── repositories/data_io.py  CSV读取、JSONL写入与类型序列化
│   ├── repositories/upload_batches.py  批次持久化与去重
│   └── services/cleaning.py     数据转换、检查和重复识别
└── outputs/
    ├── clean.jsonl              正常记录
    └── errors.jsonl             异常记录与原因
```

## 干净环境启动API

执行环境：Windows + Git Bash，已安装Python 3.14及Git。在全新源码副本根目录执行。不要复制旧项目的`.venv`、`.env`、数据库或`outputs`。这是新目录、新虚拟环境、新SQLite数据库的复现，不是全新操作系统或PostgreSQL部署验证。

以下是当前API演示入口；后面的命令行说明用于独立的本地CSV清洗功能。每一步成功后再继续，失败时记录错误并停止。

### 创建环境并安装

```bash
if [ -n "$VIRTUAL_ENV" ]; then
  deactivate
fi
py -3.14 -m venv .venv
source .venv/Scripts/activate
python --version
python -c "import sys; print(sys.executable)"
mkdir -p outputs/m1
set -o pipefail
python -m pip install -r requirements.txt 2>&1 | tee outputs/m1/install.log
install_exit=$?
echo "安装退出码: $install_exit"
python -m pip check 2>&1 | tee outputs/m1/pip_check.log
```

Python路径应指向本副本的`.venv`。安装退出码应为0，pip check应无依赖冲突。

### 配置与首次建表

```bash
unset DATABASE_URL
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python -m src.init_db
python -c "from src.repositories.upload_batches import create_batch_table; create_batch_table(); print('upload_batches ready')"
```

清除继承的DATABASE_URL后使用本副本`outputs/investment.db`，避免连接其他数据库。JWT_SECRET仅供本次本地演示，不打印、不提交；启动服务须在同一终端中进行。重置密钥后需重新登录。

全新库预期基础数据为clients=2、accounts=2、documents=3，并显示`upload_batches ready`。批次模型需显式导入和建表；仅运行init_db不能保证创建它。建表不等于旧库迁移，create_all不会自动给已有表补fingerprint字段。此流程仅适用于全新库。

### 回归测试

```bash
pytest_tmp="$(mktemp -d "$PWD/outputs/pytest-m1-XXXXXXXX")"
python -m pytest -v --basetemp="$pytest_tmp" 2>&1 | tee outputs/m1/full_tests.log
test_exit=$?
echo "测试退出码: $test_exit"
```

上次记录为64 passed；本次以实际输出为准。测试使用独立临时SQLite和模拟认证，不能代替下面的真实登录及HTTP请求检查。

### 启动与登录

```bash
python -m uvicorn src.app:app --host 127.0.0.1 --port 8040 --no-access-log
```

打开 http://127.0.0.1:8040/docs 。此端口用于当前副本，与旧Docker演示的8030区分。

点击Authorize，使用user_a及此前设置的测试密码。仓库只包含测试用户密码哈希，不包含明文密码；已有哈希会随克隆复制，所以仍需知道对应测试密码。新读者若没有凭据，须先由维护者安排本地测试用户配置；当前尚无首次运行创建用户的工具。不要把密码或token写入README、日志或截图。

Authorize调用/login获取新的token，并用于后续请求。不要沿用旧环境的token。

### 最小业务复现

在新副本创建`data/sample/m1_acceptance.csv`，保存为UTF-8：

```csv
client_id,account_id,date,amount
C01,A01,2026-07-01,100.50
C01,A01,2026-07-02,-20.25
C01,A01,bad-date,30
C01,A01,2026-07-03,
```

最后一行末尾只有一个逗号，表示空金额，共四个字段。

| 操作 | 预期结果 |
|---|---|
| GET /health | 200 |
| POST /uploads：client_id填C01，上传上述文件 | 首次200，总数4、正常2、异常2，返回batch_id |
| GET /accounts/A01，user_a | 200 |
| GET /accounts/A02，user_a | 403 |
| GET /reports/{batch_id}，填本次返回的ID | 200，CSV含坏日期与空金额两条异常 |
| 重复上传相同内容 | 409，不新增批次 |

将实际报告下载到`outputs/m1/`，记录状态码、行数和批次ID。不要硬编码历史batch_id。重复导入返回409时，使用第一次保存的batch_id；不要为重试删除原库。

按Ctrl+C停止前台服务。将源码提交号、安装/测试输出、登录及接口结果记录到`docs/m1_acceptance.md`；预期结果不能替代实际执行证据。

新版批次持久化及指纹去重尚需单独验证Docker/PostgreSQL部署和迁移。旧v1/v2镜像验证结果不能直接代表当前源码。

## 命令行清洗：安装与运行

在 PowerShell 中进入项目根目录：

```powershell
cd "C:\Users\leoxu\Desktop\个人练习\investment-ai-demo"
```

已有 `.venv` 时，安装依赖并运行：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.main
```

尚未创建虚拟环境时，先运行：

```powershell
python -m venv .venv
```

程序当前默认读取 data/sample/cashflows.csv，支持通过 --input 和 --output 指定输入文件及输出目录，并覆盖两个同名 JSONL 输出文件。请确认输入文件真正保存为 CSV UTF-8，而不是只修改 Excel 文件的扩展名。无报错结束后，检查输出文件的更新时间和内容；程序在终端和 run.log 中记录运行状态、处理行数及错误类型。

详细说明见 [安装与运行](docs/setup.md)，数据约定见 [字段与合法性规则](docs/data_rules.md)。

## 输出约定与项目范围

- JSONL 每行是一个独立 JSON 对象，不在整个文件外加列表方括号。
- 正常记录中的日期保存为 ISO 日期字符串，例如 `"2026-07-01"`。
- `Decimal` 金额写入 JSONL 时保存为字符串，例如 `"1000.50"`，以保留十进制精度；重新计算时再转换。
- 当前异常 `row` 从第一条数据开始计为 1，是数据记录编号，不是包含表头的 CSV 实际行号。
- 当前程序按“金额、日期、重复”的顺序检查，一条记录暂时只报告首次发现的错误。
- 本项目使用模拟数据，当前成果为个人学习演示。尚未测量节约时间、准确率或真实用户规模，预期价值不作为已实现收益。
