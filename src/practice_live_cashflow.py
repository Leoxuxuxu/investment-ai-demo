import os
import sys
from pathlib import Path

import httpx
from dotenv import dotenv_values
from pydantic import ValidationError

from src.practice_cashflow_lookup import SOURCE, lookup_cashflow
from src.practice_prompt_contract import CONFIG_DIR, Clarification, response_contract


def main(question: str):
    env_path = Path(os.environ["WILSHIRE_ENV_FILE"])
    if not env_path.is_file():
        raise SystemExit("找不到共享配置，请检查 WILSHIRE_ENV_FILE。")

    settings = dotenv_values(env_path) 
    required = ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL")
    missing = [name for name in required if not settings.get(name)]
    if missing:
        raise SystemExit("配置缺失：" + ", ".join(missing))

    prompt = (CONFIG_DIR / "prompt_v1.txt").read_text(encoding="utf-8")
    base_url = settings["DEEPSEEK_BASE_URL"].rstrip("/")
    model = settings["DEEPSEEK_MODEL"]

    try:
        response = httpx.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {settings['DEEPSEEK_API_KEY']}"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": question},
                ],
                "response_format": {"type": "json_object"},
            },
            timeout=60.0,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise SystemExit(f"模型服务返回 HTTP {exc.response.status_code}") from None
    except httpx.RequestError:
        raise SystemExit("模型请求失败，请检查网络、代理和服务地址。") from None

    try:
        content = response.json()["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("模型返回空内容")
        parsed = response_contract.validate_json(content)
    except (KeyError, IndexError, TypeError, ValueError, ValidationError):
        raise SystemExit("模型响应未通过合同校验，已停止现金流查询。") from None

    print("模型：", model)
    print("解析结果：", parsed.model_dump())

    if isinstance(parsed, Clarification):
        print("请补充客户、账户和月份。")
        return

    result = lookup_cashflow(parsed, SOURCE)
    if result["status"] == "no_data":
        print("该范围没有现金流记录。")
        return

    print("来源：", [item["source_id"] for item in result["evidence"]])
    print("净现金流：", result["net_cashflow"], parsed.currency)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit('请在命令后用双引号传入一个完整问题。')
    main(sys.argv[1])