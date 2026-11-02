from uuid import uuid4


# 教学用内存存储；重启服务后会清空
_batches = {}


def save_batch(result: dict, client_id: str) -> str:
    batch_id = uuid4().hex

    _batches[batch_id] = {
        **result,
        "client_id": client_id,
    }

    return batch_id


def get_batch(batch_id: str) -> dict | None:
    """按批次ID查找；不存在时返回None。"""
    return _batches.get(batch_id)