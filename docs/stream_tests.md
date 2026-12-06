# SSE 流式输出测试记录

2026-12-06 在本地 FastAPI 服务测试 `GET /demo/stream`。数据由异步模拟生成器逐段产生，全程无外部模型调用。客户端仅在收到 `done` 后把输出标为完整。

## 实测结果

| 场景 | 收到的 chunk 数 | 客户端最后事件 | 收到 done | 服务端 stream_id | 关闭日志 outcome | 结论 |
|---|---:|---|---|---|---|---|
| 正常完成 | 3 | done，data 为 3 | 是 | 41f3c5289b5f | done | 通过 |
| 等待第二段超时 | 1 | stream_error，TIMEOUT | 否 | 8531762281e8 | timeout | 通过 |
| 第二段生成异常 | 1 | stream_error，GENERATION_FAILED | 否 | 3491c8fa0ade | error | 通过 |
| 客户端主动断连 | 1 | chunk，随后连接断开 | 否 | e3f1d8ec7eae | interrupted | 通过 |

断连场景调用正常生成接口，curl 设置 `--max-time 0.8`。终端记录显示客户端在 813 毫秒后停止，已收到 60 字节，退出码为 28。服务端随后为同一连接记录 interrupted。四次请求的 stream_open 均能按 ID 找到 stream_closed，验证了模拟流进入清理路径。

## 页面观察

据操作者反馈，页面逐条显示文本，正常结束后显示完成标记；超时和生成异常时保留已有文本并提示结果不完整。再次开始时按钮可用，上一轮输出清空。

## 本地证据

- 客户端事件：`outputs/stream_demo/normal.sse`、`timeout.sse`、`error.sse`、`disconnect.sse`（均位于同一目录）。
- 服务端日志：`outputs/stream_demo/server.log`。
- 页面录屏：`outputs/stream_demo/stream_demo.mp4`。

复查时先核对各 SSE 文件中的 event 和 data，再用表内 ID 在日志中匹配开启与关闭记录。传输结束本身不足以认定生成完成。
