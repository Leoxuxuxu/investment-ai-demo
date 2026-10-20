# Git 练习命令与撤销提交

本文命令使用 Git Bash。前半部分整理已核验的提交历史及相关命令，后半部分为待自行执行的 revert 练习；命令清单不是逐条终端操作日志。

## 已核验的历史

当前分支：practice/conflict-a。

| 提交 | 内容 |
|---|---|
| e63ac62 | 完成现金流清洗基础功能及运行文档 |
| 48391a0 | 补充空金额处理说明 |
| a1d676d | 练习A：修改项目标题 |
| 1d87d5a | 练习B：修改项目标题 |
| a5740ed | 练习：解决README标题冲突（合并提交） |

已存在 master、feature/cleaning、practice/conflict-a、practice/conflict-b 分支。检查时工作区干净。

## 基础操作命令参考

```bash
cd "/c/Users/leoxu/Desktop/个人练习/investment-ai-demo"
git init
git status
git add .gitignore README.md requirements.txt src/ docs/ data/sample/
git add .env.example
git diff --cached --stat
git diff --cached
git commit -m "完成现金流清洗基础功能及运行文档"
git log --oneline -3
```

git init 和初始提交已经完成，不必重做。git add 将指定修改放入暂存区，git commit 保存本地版本，git push 上传至远程。

## 分支与冲突练习命令参考

```bash
git switch -c feature/cleaning
# 修改README并保存后：
git diff -- README.md
git add README.md
git commit -m "补充空金额处理说明"
```

下面是已完成冲突练习的操作顺序参考，不要在同名分支上重新执行创建命令：

```bash
git switch -c practice/conflict-a
# 修改README标题并保存：
git add README.md
git commit -m "练习A：修改项目标题"
git switch -c practice/conflict-b practice/conflict-a~1
# 将同一标题改成另一种内容并保存：
git add README.md
git commit -m "练习B：修改项目标题"
git switch practice/conflict-a
git merge practice/conflict-b
# 编辑README，选择最终内容并删除冲突标记：
git diff -- README.md
git diff --check
git add README.md
git diff --cached -- README.md
git commit -m "练习：解决README标题冲突"
git log --oneline --graph -10
```

分页界面按 q 退出；git --no-pager diff 可直接输出。合并未提交前可用 git merge --abort 取消合并。

## 远程与网络配置参考

```bash
git remote -v
git config --local http.version HTTP/1.1
git config --show-origin --get http.version
git ls-remote origin
git push -u origin master
```

首次成功推送master后，该分支后续通常直接 git push。其他新分支需另外配置上游；本次练习不要求上传。

## 待完成：revert 实操

当前HEAD为合并提交，不要直接对它执行 git revert HEAD：撤销合并涉及选择主线父提交，超出本次基础练习。先新增一个仅用于练习的普通提交，再撤销它。

### 1. 保存本文，保证工作区干净

```bash
git add docs/git_practice.md
git commit -m "记录Git分支冲突与撤销练习步骤"
git status
```

如还有其他修改，先确认其来源并妥善处理，看到工作区干净再继续。

### 2. 创建独立练习分支

```bash
git switch -c practice/revert
```

若该分支已经存在，不要重复创建；先查看历史确认此前练习状态。

### 3. 新增一个临时说明文件并提交

先确认 docs/revert_demo.txt 不存在；如果已存在，换一个文件名，避免覆盖已有内容。

```bash
echo "Temporary note for the revert exercise." > docs/revert_demo.txt
git diff --no-index -- /dev/null docs/revert_demo.txt
```

上面的 diff 因存在差异可能返回退出码1，这是正常现象。确认内容后继续：

```bash
git add docs/revert_demo.txt
git commit -m "练习：添加临时说明"
git show --stat HEAD
```

此时最新提交应只新增 docs/revert_demo.txt。记录其提交编号。

### 4. 撤销刚才这个普通提交

```bash
git revert --no-edit HEAD
```

HEAD 表示当前最新提交；这里必须是刚才的“添加临时说明”，两步之间不要再插入其他提交。--no-edit 使用自动生成的提交说明，不打开编辑器。也可用 git revert --no-edit 实际提交编号 指定目标。

该命令会新增一个撤销提交，删除刚才新增的临时文件。原提交仍留在历史中；不需要再 git add 或 git commit。

### 5. 验证结果

```bash
git status
git log --oneline --graph -6
git show --stat HEAD
git diff HEAD~1 HEAD -- docs/revert_demo.txt
git diff HEAD~2 HEAD -- docs/revert_demo.txt
```

预期：工作区干净；历史中同时存在“添加临时说明”与Revert提交；临时文件删除；倒数第二条diff显示删除，最后一条diff无输出，表示该文件回到练习前状态。

如果revert出现冲突：手工解决后执行 git add 对应文件，再 git revert --continue；或者用 git revert --abort 取消本次撤销。

## revert 与 reset 的区别

| 操作 | 是否新增提交 | 分支与文件如何变化 | 常见用途 |
|---|---|---|---|
| git revert 提交编号 | 通常新增反向提交 | 保留原历史，反向应用目标提交的修改；不保证整个项目回到那个提交之前 | 撤销已分享的错误修改，保留审计历史 |
| git reset --soft 目标提交 | 不新增 | 移动分支到目标，暂存区和工作区保持原样 | 重整尚未分享的本地提交 |
| git reset --mixed 目标提交 | 不新增 | 移动分支并重置暂存区，工作区保留 | 退回提交，重新选择暂存内容 |
| git reset --hard 目标提交 | 不新增 | 分支、暂存区和已追踪文件工作区均匹配目标，可能丢失未提交修改 | 明确要丢弃相关内容时使用；本次不练习 |

以上reset对比指指定目标提交的形式。git reset -- 文件名 则主要用于取消暂存，不移动分支。reset也不意味着提交对象立即从磁盘消失，通常还能在reflog中找到，但不要把它当作备份。

示意：原历史 A → B → C；revert C 后是 A → B → C → D（D抵消C）；reset到B则让当前分支指向B，并按选项决定文件和暂存状态。

## 实际练习结果（完成后自行补充）

- 临时说明提交编号：
- Revert提交编号：
- 文件与工作区检查结果：
- 我的理解：revert为何保留原提交？reset的soft与mixed有什么差别？

参考：https://git-scm.com/docs/git-revert.html
参考：https://git-scm.com/docs/git-reset.html

## Git Bash 环境与测试常用命令

以下为本次Python与pytest练习补充的命令速查，不重复前文的Git初始化、暂存、提交、冲突及推送命令。先按“基础操作命令参考”进入项目根目录。这里只记录用法，不表示这些命令已在本次编辑中执行。

### 激活、确认和退出虚拟环境

```bash
source .venv/Scripts/activate
python -c "import sys; print(sys.executable)"
```

第一条激活环境；第二条确认当前Python路径，应指向项目中的 .venv/Scripts/python.exe。激活只对当前终端会话生效，新开终端通常需要重新激活。

```bash
deactivate
```

退出虚拟环境，不会删除环境或已安装的库。以下Python命令均假设已激活环境。

### 安装测试工具和保存依赖

```bash
python -m pip install pytest
python -m pip --version
python -m pytest --version
python -m pip freeze > requirements.txt
```

安装pytest只需在尚未安装时执行；两个version命令分别查看安装工具与测试工具版本。freeze将当前环境的库版本写入依赖清单，会覆盖原文件；应在确认使用项目环境后执行，并按前文方法检查修改再提交。

python -m 表示用当前Python运行指定模块；pip负责安装库，pytest负责运行测试。

### 运行全部测试、指定文件及筛选场景

```bash
python -m pytest -v
python -m pytest tests/test_cleaning.py -v
python -m pytest tests/test_cleaning.py -k negative_amount -v
```

这三条是不同使用方式，无需每次全部执行：第一条自动发现项目测试，第二条只运行清洗测试文件，第三条只运行名称匹配negative_amount的测试。-v显示每项测试的名称及结果。

故障练习顺序为：先确认通过；临时把负金额转正，观察负金额测试失败；删除故障代码后重新运行全部测试。不要为通过测试而修改正确的预期值。

### 在终端显示并保存测试输出

```bash
mkdir -p outputs
set -o pipefail
python -m pytest tests/test_cleaning.py -v 2>&1 | tee outputs/pytest_result.txt
echo $?
```

- mkdir -p：创建目录；已有目录则继续，不清空已有文件。
- set -o pipefail：使管道能反映pytest的失败状态，对当前Bash会话生效。
- 2>&1：将错误输出合并到普通输出中，一并记录。
- tee：同时显示和保存输出；这里会覆盖同名记录文件。
- echo $?：必须紧接上一条命令执行，查看其退出码。全部测试通过且保存成功时为0；非零需查看原因。

```bash
cat outputs/pytest_result.txt
```

查看已保存的结果。测试输出位于已忽略的outputs目录，不需要提交；测试代码和说明文档需要提交。输出记录应按实际结果填写，不凭预期写成通过。

### 查看目录、文件和当前分支

```bash
pwd
ls -a
git branch --show-current
git branch --list
```

pwd显示当前目录；ls -a列出包括 .git、.gitignore 在内的隐藏项目；后两条分别显示当前分支和本地分支清单，便于提交前确认位置。

### 查看本次练习代码修改

```bash
git diff -- src/cleaning.py tests/test_cleaning.py requirements.txt docs/test_practice.md
```

检查已追踪文件中尚未暂存的修改；新文件在加入暂存区之前不会显示在普通git diff中。暂存后的检查与提交继续使用前文命令。

Git Bash粘贴命令可用Shift + Insert或右键Paste；只复制命令，不复制提示符 $。在Git Bash中查看Python文件时不会执行它，运行程序需使用python命令。
