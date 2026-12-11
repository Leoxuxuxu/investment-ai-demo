# 从干净副本运行投资资料演示

环境为 Windows、Git Bash、Python 3.14。以下路径相对于检出的仓库。准备 Git、Windows Python 启动器和可用的软件包源；本演示使用本地 SQLite 与合成数据，无需模型 API、Docker 或公司凭据。

## 安装与配置

已有源码时从项目根目录开始。复现本地固定版本可在已有仓库执行下列命令（目标目录须尚不存在）。

```bash
git clone --branch demo-d58-v1 --no-local . ../investment-demo-clean
cd ../investment-demo-clean
py -3.14 -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pip check
mkdir -p outputs
unset DATABASE_URL
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python -m src.init_db
python -c "from src.repositories.upload_batches import create_batch_table; create_batch_table()"
python -m src.repositories.feedback
```

基础库应有 2 个客户、2 个账户、3 份文档。后两条命令建立上传批次表、检索记录与反馈表。上述流程面向新库。临时签名密钥只供当前服务进程使用。

## 启动与业务核验

在同一个 Git Bash 窗口启动服务。

```bash
python -m uvicorn src.app:app --host 127.0.0.1 --port 8040 --no-access-log
```

另开终端执行 `curl --noproxy '*' -i http://127.0.0.1:8040/health`，应返回 200。打开 [本地 Swagger](http://127.0.0.1:8040/docs)，点 Authorize，使用测试用户 user_a。仅本机演示使用的配套密码可在 [登录成功用例](../tests/test_auth.py) 的 test_login_success 中找到。用 Swagger 可直接执行下列受保护接口；如用[浏览器演示页](http://127.0.0.1:8040/demo)，先在 Swagger 执行 POST /login，再将返回的 access_token 填入页面的测试令牌栏。结束时在服务终端按 Ctrl+C。

| 操作 | 数据契约与预期 |
|---|---|
| POST /uploads | multipart 表单包含 client_id=C01 和 file。选用 [c01.csv](../src/static/c01.csv)，UTF-8 表头为 client_id,account_id,date,amount。日期为 YYYY-MM-DD，金额允许负数。首次返回 200、总数 4、正常 2、异常 2，并生成 batch_id。 |
| GET /reports/{batch_id} | 使用刚返回的 ID，下载 CSV；核对坏日期与空金额两条异常。重复上传原文件返回 409。 |
| GET /accounts/A01 与 /accounts/A02 | user_a 分别得到 200 和 403。 |
| GET /search | q 填“现金流”，应见 C01 的 D01。网页搜索使用模拟文档；下节评测使用独立的规则集。 |

## 离线评测与回归

在已激活的环境执行。开发集用于调试；保留集留到参数冻结后再运行。

```bash
python -X utf8 -m src.practice_offline_retrieval --split dev
cat outputs/offline_retrieval/dev/metrics.json
# 以下三步为回归用例生成本地输入
python -X utf8 -m src.practice_chunking
python -X utf8 -m src.practice_chunking_compare
python -X utf8 -m src.practice_hybrid_retrieval
pytest_tmp="$(mktemp -d "$PWD/outputs/pytest-demo-XXXXXXXX")"
python -X utf8 -m pytest -q --basetemp="$pytest_tmp"
```

输入为 data/rag_demo/eval_questions_v1.csv，40 题中开发集 28 题、保留集 12 题。逐题排名保存在 outputs/offline_retrieval/dev/results.csv。有标准证据的题才计入 Recall@3。需要独立验收时将命令参数改为 --split holdout。

## 排障

- 登录返回 503：在启动服务的终端执行 `test -n "$JWT_SECRET" && echo configured`。若无输出，重新执行密钥配置命令并重启。401 时重新登录并核对测试用户。
- 检索或上传出现缺表错误：停止服务，核对 DATABASE_URL，针对同一演示库执行上面三条初始化命令，再启动。已有数据库升级须另行迁移。
- 端口占用：改用 8041，并同步更换浏览器和 curl 的端口。
- pytest 临时目录报错：从仓库根目录重新执行 mkdir 和 mktemp，确保每次运行使用新的可写目录。

- pytest 提示缺 chunks_v2.json 或 hybrid_demo/results.json：依次运行上面的分块、分块对比、混合检索三个命令，无须复制旧 outputs。

## 本次复现记录（2026-12-11）

Windows 干净克隆、新 Python 3.14 虚拟环境与新 SQLite 库。pip check 通过。通过本机 HTTP 验证登录、健康检查、演示页、样例下载与上传（4/2/2）、异常报告、重复上传 409、账户 200/403 及关键词检索 D01。开发集 28 题，其中 14 题参与 Recall@3，均值 0.9286。初次回归因缺生成的测试输入出现 15 个错误，补齐后 123 项通过，1 条 TestClient 弃用警告。
