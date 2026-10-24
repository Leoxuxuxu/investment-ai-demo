from pathlib import Path
from collections import Counter
import logging
import uuid
import argparse

from src.services.cleaning import clean_cashflows
from src.repositories.data_io import read_records, write_jsonl

def parse_args():
    parser = argparse.ArgumentParser(
        description="清洗现金流数据"
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/sample/cashflows.csv"),
        help="输入 CSV 文件路径",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs"),
        help="输出目录",
    )

    return parser.parse_args()

def main():
    args = parse_args()

    input_path = args.input.resolve()
    output_dir = args.output.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    # 配置日志：追加写入文件，同时显示在终端
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(
                output_dir / "run.log",
                encoding="utf-8",
            ),
            logging.StreamHandler(),
        ],
    )

    # 每次运行生成一个新编号
    run_id = uuid.uuid4().hex

    logging.info("run_id=%s 开始处理", run_id)

    try:
        records = read_records(input_path)

        logging.info(
            "run_id=%s 读取完成，总行数=%s",
            run_id,
            len(records),
        )

        clean, errors = clean_cashflows(records)

        # 统计每类数据错误的数量
        error_counts = Counter(
            item["reason"] for item in errors
        )

        for reason, count in error_counts.items():
            logging.warning(
                "run_id=%s 数据错误类型=%s，行数=%s",
                run_id,
                reason,
                count,
            )

        write_jsonl(clean, output_dir / "clean.jsonl")
        write_jsonl(errors, output_dir / "errors.jsonl")

        logging.info(
            "run_id=%s 结束，状态=成功，正常行数=%s，异常行数=%s",
            run_id,
            len(clean),
            len(errors),
        )

    except Exception as exc:
        logging.error(
            "run_id=%s 结束，状态=失败，程序错误类型=%s",
            run_id,
            type(exc).__name__,
        )
        raise  # 继续抛出错误，让运行失败明确可见


if __name__ == "__main__":
    main()