"""中国时区时间工具：now_iso / from_unix。"""

from datetime import datetime, timezone, timedelta

TZ_CN = timezone(timedelta(hours=8))


def now_iso() -> str:
    return datetime.now(TZ_CN).isoformat(timespec="seconds")


def from_unix(ts: int) -> str:
    return datetime.fromtimestamp(ts, TZ_CN).isoformat(timespec="seconds")
