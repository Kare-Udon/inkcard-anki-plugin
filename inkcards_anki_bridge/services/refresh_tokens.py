"""同步轮询按最后一次有效请求续期。调用方在各自的请求锁内操作。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .snapshots import SnapshotError

IDLE_SECONDS = 600
MAX_REQUESTS = 64


@dataclass
class RefreshRequest:
    binding: tuple
    last_poll: float
    job: Any = None
    finished: bool = False


def bound_request(requests, token, binding, now):
    item = requests.get(token)
    if item is None or item.binding != binding or now - item.last_poll >= IDLE_SECONDS:
        raise SnapshotError("snapshot_refresh_token_invalid", status=409)
    return item


def reserve_slot(requests, now):
    for token, item in tuple(requests.items()):
        if now - item.last_poll >= IDLE_SECONDS:
            del requests[token]
    if len(requests) < MAX_REQUESTS:
        return
    # 完成后保留一段时间供重发。名额紧张时只回收完成项，保留所有活跃轮询。
    finished = (token for token, item in requests.items() if item.finished)
    oldest = min(finished, key=lambda token: requests[token].last_poll, default=None)
    if oldest is None:
        raise SnapshotError("snapshot_refresh_busy", status=503, retryable=True)
    del requests[oldest]
