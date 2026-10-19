import pandas as pd
import json
from datetime import date
from decimal import Decimal

def serialize_value(value):
    if isinstance(value, date):
        return value.isoformat()  # 日期转成 "2026-07-01"

    if isinstance(value, Decimal):
        return str(value)  # 金额存为字符串，保留十进制精度

    raise TypeError(f"无法转换的数据类型：{type(value).__name__}")

def write_jsonl(records, output_path):
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        for record in records:
            line = json.dumps(
                record,
                ensure_ascii=False,
                allow_nan=False,
                default=serialize_value,
            )
            file.write(line + "\n")

def read_records(input_path):
    # 1. 检查文件是否存在
    if not input_path.is_file():
        raise FileNotFoundError(
            f"找不到输入文件：{input_path}"
        )

    # 2. 读取 CSV
    records_df = pd.read_csv(
        input_path,
        dtype=str,
        keep_default_na=False,
    )

    # 3. 检查必需列
    required_columns = {
        "client_id",
        "account_id",
        "date",
        "amount",
    }

    missing_columns = (
        required_columns - set(records_df.columns)
    )

    if missing_columns:
        missing_text = ", ".join(sorted(missing_columns))

        raise ValueError(
            f"CSV 缺少必需列：{missing_text}"
        )

    # 4. 转为记录列表，交给清洗函数
    return records_df.to_dict(orient="records")