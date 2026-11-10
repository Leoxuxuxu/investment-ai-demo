import json
from uuid import uuid4
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, Session, mapped_column

from src.repositories.database import Base, engine


class UploadBatch(Base):
    __tablename__ = "upload_batches"

    batch_id: Mapped[str] = mapped_column(
        String(32), primary_key=True
    )
    client_id: Mapped[str] = mapped_column(
        String, nullable=False, index=True
    )
    result_json: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    fingerprint: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
    )


class DuplicateBatchError(ValueError):
    pass


def create_batch_table():
    """显式初始化批次表，不在每次请求中建表。"""
    UploadBatch.__table__.create(engine, checkfirst=True)


def save_batch(result: dict, client_id: str) -> str:
    payload = json.dumps(
        result,
        ensure_ascii=False,
        default=str,
        allow_nan=False,
        sort_keys=True,
    )

    # 客户ID也参与指纹计算，避免不同客户共用去重范围。
    fingerprint = sha256(
        json.dumps(
            [client_id, payload],
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()

    batch_id = uuid4().hex

    try:
        with Session(engine) as session, session.begin():
            session.add(
                UploadBatch(
                    batch_id=batch_id,
                    client_id=client_id,
                    result_json=payload,
                    fingerprint=fingerprint,
                )
            )
    except IntegrityError as exc:
        # 原事务已经回滚，用新会话判断是否确实是重复批次。
        with Session(engine) as session:
            existing = session.scalar(
                select(UploadBatch.batch_id).where(
                    UploadBatch.fingerprint == fingerprint
                )
            )

        if existing is not None:
            raise DuplicateBatchError("该批次已导入") from exc

        # 其他数据库约束错误不能伪装成重复上传。
        raise

    return batch_id


def get_batch(batch_id: str) -> dict | None:
    with Session(engine) as session:
        batch = session.get(UploadBatch, batch_id)
        if batch is None:
            return None

        return {
            **json.loads(batch.result_json),
            "client_id": batch.client_id,
        }