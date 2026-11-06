import logging
import time

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from src.repositories.database import DATABASE_URL


logger = logging.getLogger(__name__)


def check_database(max_attempts=4, delay_seconds=2):
    # 此脚本专用于本次PostgreSQL练习。
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )

    try:
        for attempt in range(1, max_attempts + 1):
            try:
                with engine.connect() as connection:
                    result = connection.scalar(text("SELECT 1"))

                logger.info(
                    "database_ready attempt=%s result=%s",
                    attempt,
                    result,
                )
                return True

            except OperationalError as exc:
                # 只记录错误类型，不打印连接串或密码。
                logger.warning(
                    "database_unavailable attempt=%s/%s error_type=%s",
                    attempt,
                    max_attempts,
                    type(exc).__name__,
                )

                if attempt < max_attempts:
                    time.sleep(delay_seconds)

        logger.error("database_check_failed attempts=%s", max_attempts)
        return False

    finally:
        engine.dispose()


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    success = check_database()
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())