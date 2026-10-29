import asyncio
from collections import Counter

import httpx


# 分别统计每个模拟地址被请求了多少次
request_counts = Counter()


def mock_handler(request: httpx.Request) -> httpx.Response:
    """由本地代码返回模拟响应，不访问网络。"""
    path = request.url.path
    request_counts[path] += 1
    count = request_counts[path]

    if path == "/ok":
        return httpx.Response(200, json={"message": "成功"})

    if path == "/rate-limit":
        # 前两次返回429，第三次成功
        if count <= 2:
            return httpx.Response(
                429,
                json={"message": "请求过于频繁"},
            )
        return httpx.Response(200, json={"message": "重试后成功"})

    if path == "/bad-request":
        return httpx.Response(400, json={"message": "请求参数错误"})

    if path == "/server-error":
        # 持续失败，用于检查是否会停止重试
        return httpx.Response(500, json={"message": "服务内部错误"})

    if path == "/read-timeout":
        raise httpx.ReadTimeout(
            "模拟读取超时",
            request=request,
        )

    if path == "/connect-timeout":
        raise httpx.ConnectTimeout(
            "模拟连接超时",
            request=request,
        )

    return httpx.Response(404, json={"message": "资源不存在"})


async def get_with_retry(
    client: httpx.AsyncClient,
    path: str,
    max_retries: int = 3,
) -> httpx.Response:
    """首次请求加最多3次重试；最终失败时向调用者抛出异常。"""
    if max_retries < 0:
        raise ValueError("max_retries不能小于0")

    for attempt in range(max_retries + 1):
        try:
            response = await client.get(path)

        except (httpx.TimeoutException, httpx.ConnectError) as exc:
            # 处理没有正常拿到HTTP响应的情况
            print(f"{path} 第{attempt + 1}次：{type(exc).__name__}")

            if attempt == max_retries:
                raise

        else:
            # 正常收到响应后，检查HTTP状态码
            print(f"{path} 第{attempt + 1}次：HTTP {response.status_code}")

            if response.status_code not in {429, 500, 502, 503, 504}:
                response.raise_for_status()
                return response

            if attempt == max_retries:
                response.raise_for_status()

        # 只有还可以重试时，才会执行到这里
        delay = 0.2 * (2 ** attempt)
        print(f"等待 {delay:.1f} 秒后重试")
        await asyncio.sleep(delay)


async def main():
    request_counts.clear()

    # 默认各类超时为2秒，连接超时单独设为1秒
    timeout = httpx.Timeout(
        2.0,
        connect=1.0,
    )

    transport = httpx.MockTransport(mock_handler)

    async with httpx.AsyncClient(
        transport=transport,
        base_url="https://mock.example",
        timeout=timeout,
    ) as client:
        paths = [
            "/ok",
            "/rate-limit",
            "/server-error",
            "/bad-request",
            "/read-timeout",
            "/connect-timeout",
            "/not-found",
        ]

        for path in paths:
            print(f"\n开始测试：{path}")

            try:
                response = await get_with_retry(client, path)
                print("最终成功：", response.json())

            except httpx.HTTPError as exc:
                # 一个场景失败后，继续检查下一个场景
                status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
                print("最终失败：", type(exc).__name__, "状态码：", status)

            print("实际请求次数：", request_counts[path])


if __name__ == "__main__":
    asyncio.run(main())