"""生成带前缀的唯一 ID（uuid）。"""

import uuid


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"
