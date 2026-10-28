"""纯本地异步I/O模拟：正常顺序、并发上限2、单任务超时，重复3次。"""
import asyncio
import csv
import json
import platform
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REQUEST_IDS = [1, 2, 3, 4, 5]
NORMAL_DELAY = 0.2
SLOW_DELAY = 2.0
TIMEOUT = 0.35
LIMIT = 2


async def mock_request(request_id, delay=NORMAL_DELAY):
    """只等待，不发送网络请求，不使用付费服务。"""
    await asyncio.sleep(delay)
    return {"request_id": request_id, "status": "ok"}


async def run_sequential(request_ids):
    results = []
    for request_id in request_ids:
        results.append(await mock_request(request_id))
    return results


async def run_concurrent(request_ids, limit=LIMIT, slow_id=None):
    semaphore = asyncio.Semaphore(limit)
    active = 0
    peak = 0

    async def limited_request(request_id):
        nonlocal active, peak
        async with semaphore:
            active += 1
            peak = max(peak, active)
            try:
                delay = SLOW_DELAY if request_id == slow_id else NORMAL_DELAY
                # 超时从取得并发名额后开始，不包含排队等待。
                return await asyncio.wait_for(
                    mock_request(request_id, delay),
                    timeout=TIMEOUT,
                )
            except TimeoutError:
                # 该任务失败转成结果，不把超时传播给其他任务。
                return {"request_id": request_id, "status": "timeout"}
            finally:
                # 超时也会释放并发名额；async with会释放信号量。
                active -= 1

    results = await asyncio.gather(
        *(limited_request(request_id) for request_id in request_ids)
    )
    assert active == 0
    assert peak <= limit
    return results, peak


async def main():
    rows = []
    details = []
    for trial in range(1, 4):
        start = perf_counter()
        sequential = await run_sequential(REQUEST_IDS)
        sequential_time = perf_counter() - start

        start = perf_counter()
        concurrent, peak = await run_concurrent(REQUEST_IDS)
        concurrent_time = perf_counter() - start
        assert concurrent == sequential

        start = perf_counter()
        with_timeout, timeout_peak = await run_concurrent(REQUEST_IDS, slow_id=3)
        timeout_time = perf_counter() - start
        assert len(with_timeout) == 5
        assert {r["request_id"] for r in with_timeout if r["status"] == "ok"} == {1, 2, 4, 5}
        assert [r["request_id"] for r in with_timeout if r["status"] == "timeout"] == [3]

        for scenario, seconds, results, measured_peak in [
            ("sequential", sequential_time, sequential, 1),
            ("concurrent_2", concurrent_time, concurrent, peak),
            ("concurrent_2_timeout", timeout_time, with_timeout, timeout_peak),
        ]:
            row = {
                "trial": trial,
                "scenario": scenario,
                "seconds": round(seconds, 6),
                "success_count": sum(r["status"] == "ok" for r in results),
                "timeout_count": sum(r["status"] == "timeout" for r in results),
                "peak_active": measured_peak,
            }
            rows.append(row)
            details.append({**row, "results": results})
            print(row)

    output = PROJECT_ROOT / "outputs"
    output.mkdir(parents=True, exist_ok=True)
    with (output / "async_timings.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    environment = {
        "recorded_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
        "python": sys.version,
        "python_executable": sys.executable,
        "os": platform.platform(),
        "dependencies": "Python标准库，不发送网络请求",
        "normal_delay_seconds": NORMAL_DELAY,
        "slow_delay_seconds": SLOW_DELAY,
        "execution_timeout_seconds": TIMEOUT,
        "concurrency_limit": LIMIT,
        "request_ids": REQUEST_IDS,
        "trials": 3,
    }
    (output / "async_environment.json").write_text(
        json.dumps(environment, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (output / "async_results.json").write_text(
        json.dumps(details, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    report = "# 异步、受控并发与超时练习\n\n"
    report += f"测量时间：{environment['recorded_at']}。Python {platform.python_version()}，系统：{environment['os']}。无网络请求或付费调用；代码由辅导方协助完成。\n\n"
    report += "## 实验设置\n\n每轮使用同样5个请求编号；正常请求均等待0.2秒。先测正常顺序，再测正常并发（上限2）。第三个场景单独把任务3延长为2秒，用0.35秒执行超时验证故障隔离。正常顺序与并发输出一致；故障场景是额外实验，不用它计算同输入加速比。\n\n"
    report += "## 实测耗时\n\n|轮次|场景|秒|成功|超时|最大同时执行数|\n|---|---|---|---|---|---|\n"
    for row in rows:
        report += f"|{row['trial']}|{row['scenario']}|{row['seconds']:.3f}|{row['success_count']}|{row['timeout_count']}|{row['peak_active']}|\n"
    report += "\n## 结果与边界\n\n- 正常顺序通常约1秒；并发上限2需约3轮等待，通常约0.6秒。实际存在调度开销，不用精确耗时断言判断正确性。\n- 三次故障实验均确认任务3超时，其他1、2、4、5全部完成；同时执行数不超过2。失败没有中断整组。gather仍需等待其余任务完成，这不是所有任务瞬间返回。\n- wait_for放在信号量内部，因此超时不包含排队时间。asyncio.sleep可被取消；超时会取消该等待，然后finally及async with释放名额。真实工具若阻塞、吞掉取消或有外部副作用，不保证同样立即停止，也不能假定写入自动撤销。\n- 异步适合大量网络、文件或数据库等I/O等待，让等待时间重叠；它不自动提供CPU并行，CPU密集计算放在事件循环里仍会阻塞其他任务，不保证更快。需要时再评估进程池等方案。\n\n## 重复运行\n\n```bash\npython -m src.practice_async\n```\n\n会覆盖outputs/async_timings.csv、async_environment.json、async_results.json及本说明中的当前测量结果。CSV可用Excel查看；outputs文件保留本地，不提交。代码与本说明可提交。\n"
    (PROJECT_ROOT / "docs" / "async_check.md").write_text(report, encoding="utf-8")
    print("三轮检查通过，环境、耗时表及说明已保存。")


if __name__ == "__main__":
    asyncio.run(main())
