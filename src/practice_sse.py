import asyncio


async def mock_fragments(mode="normal"):
    texts = ("开始读取模拟规则。", "找到一条模拟来源。", "整理完成。")

    for index, text in enumerate(texts):
        if index == 1 and mode == "timeout":
            await asyncio.sleep(5)

        if index == 1 and mode == "error":
            raise RuntimeError("模拟生成失败")

        await asyncio.sleep(0.5)
        yield text


async def main():
    async for text in mock_fragments():
        print(text, flush=True)


if __name__ == "__main__":
    asyncio.run(main())