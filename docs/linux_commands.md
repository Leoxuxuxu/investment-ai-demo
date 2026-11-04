# Linux 测试 API 操作

## 环境

- 系统：Ubuntu 26.04.1 LTS
- 系统 Python：3.14.4
- 项目路径：/mnt/c/Users/leoxu/Desktop/个人练习/investment-ai-demo
- Linux 虚拟环境：~/.venvs/investment-ai-demo
- 测试监听：127.0.0.1:8010
- 应用日志：outputs/api.log

## 启动

在 Ubuntu 终端 A 执行：

```bash
cd "/mnt/c/Users/leoxu/Desktop/个人练习/investment-ai-demo"
source ~/.venvs/investment-ai-demo/bin/activate
ss -ltnp 'sport = :8010'
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python -m uvicorn src.app:app --host 127.0.0.1 --port 8010 --no-access-log
```

确认端口未被占用后启动。

看到 Application startup complete 才算启动成功。

本次随机签名密钥不写入文档；重新生成后旧token失效。

## 查询端口、进程和日志

在 Ubuntu 终端 B 执行：

```bash
cd "/mnt/c/Users/leoxu/Desktop/个人练习/investment-ai-demo"
ss -ltnp 'sport = :8010'
curl -i http://127.0.0.1:8010/health
tail -n 10 outputs/api.log
```

找到实际PID后，运行：

```bash
ps -p 实际PID -o pid,ppid,user,args
```

持续看日志使用 tail -f。

在该终端按 Ctrl+C 只停止日志查看。

## 正常停止

在运行API的终端 A 按 Ctrl+C。

确认出现应用关闭完成的信息。

然后检查：

```bash
ss -ltnp 'sport = :8010'
curl --max-time 3 -i http://127.0.0.1:8010/health
```

预期：没有8010监听，HTTP连接失败。

## 实际验证记录

- 练习日期：2026-11-04
- 实际服务PID：1300
- /health状态码：200
- 本次请求的X-Request-ID：69bec4d0076947ac81b9b6dc79cb02bb
- 日志中是否找到相同request_id：是
- 停止后端口检查：ss只有表头，无8010监听记录（学员确认）
- 停止后curl结果：(7) Failed to connect to 127.0.0.1 port 8010 after 0 ms: Could not connect to server
- 脱离教程完成启动、查日志、停止：已练习

只操作本次启动的测试服务。
