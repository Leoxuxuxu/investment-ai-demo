# Git Bash 命令速查

在项目根目录执行；带中文占位内容的命令先替换再运行，各节按需使用，不必从头全部执行。

## 1. 进入项目与激活环境

```bash
cd "/c/Users/leoxu/Desktop/个人练习/investment-ai-demo"
source .venv/Scripts/activate
python -c "import sys; print(sys.executable)"  # 确认使用.venv中的Python
```

退出环境用 `deactivate`；查看目录用 `pwd`、`ls -a`。激活仅对当前终端生效。

## 2. 日常提交

```bash
git status                         # 查看当前分支和修改
git diff                           # 已追踪文件的未暂存修改
git add -A                         # 暂存整个仓库的新增、修改和删除
git diff --cached --stat           # 查看暂存文件与修改规模
git diff --cached                  # 检查准备提交的内容
git commit -m "说明本次修改"
git log --oneline --graph -8
```

整个仓库的修改都属于本次任务时，用 `git add -A` 最方便；只想提交部分内容时，改用 `git add -A src/ tests/ docs/architecture.md` 等指定路径。暂存后仍需commit才会生成版本。`.gitignore`不会自动排除已经被追踪的文件，提交前务必检查暂存内容。

新文件在暂存前不显示在普通diff中。仅暂存本次需要的文件，不提交密钥、真实客户资料、虚拟环境和运行输出。`git init`只在首次创建仓库时执行。分页查看按 `q` 退出。

## 3. 分支与合并

```bash
git branch --list
git switch -c feature/新功能名称   # 创建并切换；换成实际名称
git switch master                 # 切换已有分支前，先处理未提交修改
git merge 要合并的分支名
```

冲突时编辑文件，保留最终内容并删掉冲突标记，再执行：

```bash
git diff --check
git add README.md                 # 若冲突文件不同，替换为对应文件
git commit -m "解决合并冲突"
```

尚未完成的合并可用 `git merge --abort` 取消。只引入另一分支的一个普通提交，可用 `git cherry-pick 提交编号`。

## 4. 撤销提交：revert与reset

```bash
git show --stat 提交编号           # 先确认撤销对象
git revert --no-edit 提交编号      # 新增反向提交，保留原历史
```

`HEAD`代表最新提交，仅在确认目标正确时替代提交编号；撤销合并提交需另行指定主线，不能直接套用普通提交步骤。若revert冲突，解决并暂存后执行 `git revert --continue`，或用 `git revert --abort` 取消。

| 命令形式 | 作用 |
|---|---|
| `git reset --soft 目标提交` | 移动分支，保留暂存区与工作区 |
| `git reset --mixed 目标提交` | 移动分支并重置暂存区，保留工作区；默认模式 |
| `git reset --hard 目标提交` | 分支、暂存区和工作区匹配目标，可能丢失修改；不要随意执行 |

revert适合撤销已分享的修改；reset常用于整理尚未分享的本地提交，不等于必然删除文件修改。

已完成练习（据当时提供的终端记录）：`d5324c2` 添加临时说明，`aebc46f` 撤销该修改，二者同时保留在practice/revert历史中。

## 5. 远程与网络

```bash
git remote -v
git config --local http.version HTTP/1.1  # 本项目保存HTTP/1.1设置
git ls-remote origin                     # 检查远程连接
git push -u origin master                # 首次为master设置上游
```

已设置上游后用 `git push`；它上传当前分支，提交前用status确认位置。其他新分支需指定对应名称。commit保存在本地，push才上传到GitHub。

## 6. 安装依赖与运行程序

```bash
python -m pip install -r requirements.txt
python -m pip install pytest fastapi "uvicorn[standard]"  # 需要新增这些工具时使用
python -m pip freeze > requirements.txt                  # 更新依赖清单，会覆盖原文件
python src/main.py                                      # 运行清洗程序
python -m uvicorn src.api:app --reload                    # 启动本地API
```

`python -m`用当前Python运行模块；服务启动后访问 `http://127.0.0.1:8000/docs`，按Ctrl + C停止。安装、启动细节见setup.md和api_contract.md。

## 7. 测试与保存结果

```bash
python -m pytest -v                                      # 全部测试，详细显示
python -m pytest tests/test_cleaning.py -k negative_amount -v  # 筛选负金额测试
```

需要保存输出时，改用：

```bash
mkdir -p outputs
set -o pipefail
python -m pytest tests/test_cleaning.py -v 2>&1 | tee outputs/pytest_result.txt
echo $?
```

`tee`同时显示与保存，`2>&1`合并错误输出，`pipefail`让管道反映测试失败；紧接着查看的退出码为0表示成功。结果用 `cat outputs/pytest_result.txt` 查看，无需提交outputs目录。

故障练习：测试通过 → 临时引入错误 → 确认失败 → 修复 → 全部通过；不要修改正确断言来掩盖错误。

Git Bash粘贴使用Shift + Insert或右键Paste，不复制提示符 `$`。
