# 本地SQLite表结构

数据库文件：`outputs/investment.db`。由SQLAlchemy创建，只用于模拟数据练习。

```text
clients.client_id（主键）
       ↓ 一对多
accounts.client_id（外键） / account_id（主键）
       ↓ 一对多
documents.account_id（外键） / document_id（主键）
```

|表|字段|数据库类型|约束|
|---|---|---|---|
|clients|client_id|VARCHAR|主键、NOT NULL，唯一标识客户|
|clients|client_name|VARCHAR|NOT NULL|
|accounts|account_id|VARCHAR|主键、NOT NULL，唯一标识账户|
|accounts|client_id|VARCHAR|NOT NULL，外键引用clients.client_id|
|accounts|account_name|VARCHAR|NOT NULL|
|documents|document_id|VARCHAR|主键、NOT NULL|
|documents|account_id|VARCHAR|NOT NULL，外键引用accounts.account_id|
|documents|title|VARCHAR|NOT NULL|
|documents|content|TEXT|NOT NULL|

## 约束含义

- 账户主键已经保证唯一：不能再插入另一个A01，即使它的名称或客户不同。
- 外键保证客户关系存在：新增A99时，指定的客户C99必须先存在；不存在则拒绝。
- 一个客户允许有多个不同账户；不要把accounts.client_id设为唯一键。
- 文档通过account_id找到账户，再通过账户找到客户，无需重复保存client_id。
- 当前没有配置级联删除；仍被账户或文档引用的数据不能直接随意删除。
- NOT NULL不等于非空字符串；C01/A01格式、空格及业务权限不是这些数据库约束自动保证的。
- SQLite连接必须开启`PRAGMA foreign_keys=ON`；本项目已在连接事件中设置。DB Browser等其他连接也需要分别确认该选项。

## 初始化

在项目根目录激活虚拟环境后：

```bash
python -m src.init_db
```

复用src/repositories/database.py：创建尚不存在的表，按主键检查后插入2客户、2账户、3文档，再查询行数。重复运行不重复插入，不覆盖已有同主键记录。它不是清空重建脚本，create_all也不会自动迁移已有表结构。

## 查询核对

在DB Browser的Execute SQL中执行：

```sql
SELECT 'clients' AS table_name, COUNT(*) AS row_count FROM clients
UNION ALL
SELECT 'accounts', COUNT(*) FROM accounts
UNION ALL
SELECT 'documents', COUNT(*) FROM documents;

SELECT a.account_id, a.account_name, c.client_id, c.client_name
FROM accounts AS a
JOIN clients AS c ON a.client_id = c.client_id
ORDER BY a.account_id;

PRAGMA foreign_keys;
PRAGMA foreign_key_check;
```

模拟初始行数应为2、2、3；foreign_keys返回1才表示当前连接开启检查；foreign_key_check无记录表示没有发现失效的外键引用。

约束实测及回滚说明见[database_constraints.md](database_constraints.md)。数据库及outputs中的错误JSON保留本地；提交Python代码和本说明即可。
