"""本地验证重试次数、退避和最终错误，不访问真实网站。"""
import asyncio

import httpx
import pytest

from src.practice_http_retry import get_with_retry, mock_handler, request_counts


@pytest.mark.parametrize(
    "path, expected_calls, expected_waits, error_type, status",
    [
        pytest.param("/ok", 1, [], None, 200, id="success-no-retry"),
        pytest.param("/rate-limit", 3, [0.2, 0.4], None, 200, id="429-recovers"),
        pytest.param("/server-error", 4, [0.2, 0.4, 0.8], httpx.HTTPStatusError, 500, id="permanent-500-stops"),
        pytest.param("/bad-request", 1, [], httpx.HTTPStatusError, 400, id="400-no-retry"),
        pytest.param("/not-found", 1, [], httpx.HTTPStatusError, 404, id="404-no-retry"),
        pytest.param("/read-timeout", 4, [0.2, 0.4, 0.8], httpx.ReadTimeout, None, id="read-timeout-stops"),
        pytest.param("/connect-timeout", 4, [0.2, 0.4, 0.8], httpx.ConnectTimeout, None, id="connect-timeout-stops"),
    ],
)
def test_retry_policy(monkeypatch, path, expected_calls, expected_waits, error_type, status):
    # 防止重复运行时继承上一个用例的次数。
    request_counts.clear()
    waits = []

    async def fake_sleep(seconds):
        # 记录等待时长，不让测试真的等待。
        waits.append(seconds)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)

    async def run_case():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(mock_handler),
            base_url="https://mock.example",
            timeout=httpx.Timeout(2.0, connect=1.0),
        ) as client:
            if error_type is None:
                response = await get_with_retry(client, path)
                assert response.status_code == status
                assert "message" in response.json()
            else:
                with pytest.raises(error_type) as caught:
                    await get_with_retry(client, path)
                if status is not None:
                    assert caught.value.response.status_code == status
                assert caught.value.request.url.path == path

    asyncio.run(run_case())
    assert request_counts[path] == expected_calls
    assert waits == expected_waits


def test_zero_retries():
    """重试次数设为0时，仍有首次请求，但不能再试。"""
    request_counts.clear()

    async def run_case():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(mock_handler),
            base_url="https://mock.example",
        ) as client:
            with pytest.raises(httpx.HTTPStatusError) as caught:
                await get_with_retry(client, "/server-error", max_retries=0)
            assert caught.value.response.status_code == 500

    asyncio.run(run_case())
    assert request_counts["/server-error"] == 1


def test_negative_retries_rejected():
    """错误配置不能导致函数静默返回None。"""
    request_counts.clear()

    async def run_case():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(mock_handler),
            base_url="https://mock.example",
        ) as client:
            with pytest.raises(ValueError, match="不能小于0"):
                await get_with_retry(client, "/ok", max_retries=-1)

    asyncio.run(run_case())
    assert not request_counts
