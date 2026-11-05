# Docker 构建与运行

## 镜像设计

- 基础镜像：python:3.14-slim
- 应用目录：/app
- 运行用户：appuser
- 容器端口：8000
- 本机测试端口：127.0.0.1:8020
- JWT_SECRET：运行时通过环境变量提供
- 不挂载本地代码、虚拟环境或数据库

## 构建

在项目根目录执行：

```bash
mkdir -p outputs
set -o pipefail
docker build --progress=plain -t investment-ai-demo:d22 . 2>&1 | tee outputs/docker_build.log
docker image ls investment-ai-demo:d22
```

## 启动

```bash
export JWT_SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"

docker run -d \
  --name investment-api-d22 \
  --env JWT_SECRET \
  -p 127.0.0.1:8020:8000 \
  investment-ai-demo:d22
```

名称已存在时先检查已有容器，不能重复使用相同名称创建容器。

## 检查

```bash
docker ps --filter name=investment-api-d22
docker logs --tail 30 investment-api-d22
curl --max-time 5 -i http://127.0.0.1:8020/health
docker exec investment-api-d22 tail -n 10 /app/outputs/api.log
```

docker logs读取标准输出和标准错误。
应用请求日志保存在容器内/app/outputs/api.log。

## 停止

```bash
docker stop investment-api-d22
```

## 干净容器复现

停止第一个容器后，在仍配置JWT_SECRET的终端执行：

```bash
docker run -d \
  --name investment-api-d22-repro \
  --env JWT_SECRET \
  -p 127.0.0.1:8020:8000 \
  investment-ai-demo:d22

docker logs --tail 20 investment-api-d22-repro
curl --max-time 5 -i http://127.0.0.1:8020/health
docker exec investment-api-d22-repro tail -n 5 /app/outputs/api.log
docker stop investment-api-d22-repro
```

本次验证范围是同一Docker环境中的新容器运行，不挂载本地目录。
尚未验证另一台电脑上的从零构建。

## 失败与修复

- 现象：获取python:3.14-slim元数据时出现授权请求超时。
- 阶段：尚未开始安装项目依赖。
- 处理：配置Docker Desktop代理后重新下载、构建。
- 结果：镜像构建成功。

## 实际验证记录

以下容器结果依据本次终端输出核对；登录结果单独注明来源。

- 日期：2026-11-05
- 镜像ID：8dc0fad4c3b1
- 镜像配置：User=appuser；Workdir=/app；Uvicorn监听0.0.0.0:8000。
- 首次容器ID：89c9c5f3e8aa90e32231b76fb57f99a5d4366097a1e265daea7ea2699a7a13e8
- 首次/health状态码：200
- 首次请求ID：25cb62f0240448f5908271b30f879a19，与应用日志一致；耗时11.53 ms。
- 运行容器JWT_SECRET检查：True。
- 不传变量的临时容器JWT_SECRET检查：False，未配置。
- 测试用户登录：Authorize成功（学员确认）。
- /auth/me结果：未提供，不能由Authorize成功推断。
- 新容器ID：6d5618f536cf875b849e5d39256280e9b4fae2d2bae12d85e86f2bdc8db859da
- 新容器/health状态码：200；响应体为{"status":"ok"}。
- 新容器请求ID：0385fbb6025d4f03b580c014629e301c，与应用日志一致；耗时10.65 ms。
- 首次容器停止：Exited (0)，日志包含Application shutdown complete。
- 新容器停止：docker stop成功返回容器名；本次未提供停止后的退出码。

## 本地证据

- outputs/docker_build.log
- outputs/docker_health_headers.txt
- outputs/docker_health_body.json
- outputs/docker_runtime.log
- outputs/docker_api.log
- outputs/docker_repro_runtime.log
- outputs/docker_repro_api.log

首次runtime日志在停止前保存，关闭过程见本次终端输出。
日志证据保存在outputs目录，不提交Git。不记录密码或token。
