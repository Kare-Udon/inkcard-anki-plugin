"""每个用户配置一份可丢弃的同步缓存，不参与快照或评分的事务。"""

import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path


class SyncCache:
    # 渲染规则或包格式变更时更新版本，旧数据按未命中处理。
    VERSION = b"inkcards-sync-v1"
    MAX_BYTES = 64 * 1024 * 1024
    MAX_ROWS = 100_000

    def __init__(self, root, kind, identity):
        self.path = Path(root) / "sync-cache.sqlite3" if root else None
        self.kind = kind
        self.seed = hashlib.sha256(self.VERSION + repr((kind, identity)).encode())

    def _checksum(self, card_id, key, payload):
        digest = self.seed.copy()
        digest.update(card_id.encode())
        digest.update(key)
        digest.update(payload)
        return digest.digest()

    def load(self):
        if self.path is None or not self.path.is_file():
            return {}
        entries = {}
        remaining = self.MAX_BYTES
        try:
            with closing(sqlite3.connect(self.path, timeout=0.1)) as db:
                for cid, key, payload, checksum in db.execute(
                    "SELECT card_id,source,payload,checksum FROM entries "
                    "WHERE kind=? AND length(payload)<=? LIMIT ?",
                    (self.kind, self.MAX_BYTES, self.MAX_ROWS),
                ):
                    if not (isinstance(cid, str) and isinstance(key, bytes) and len(key) == 32
                            and isinstance(payload, bytes) and len(payload) <= remaining):
                        continue
                    if self._checksum(cid, key, payload) == checksum:
                        entries[cid] = (key, payload)
                        remaining -= len(payload)
        except (sqlite3.Error, OSError):
            return {}
        return entries

    def save(self, entries):
        if self.path is None:
            return
        try:
            with closing(sqlite3.connect(self.path, timeout=0.1)) as db, db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS entries (kind TEXT, card_id TEXT, "
                    "source BLOB, payload BLOB, checksum BLOB, PRIMARY KEY(kind,card_id))"
                )
                db.execute("BEGIN IMMEDIATE")
                # 对照库内的实际字节，只写变化项，同时修复损坏的缓存行。
                pending = dict(entries)
                stale = []
                for cid, key, raw, checksum in db.execute(
                    "SELECT card_id,source,payload,checksum FROM entries WHERE kind=?", (self.kind,)
                ):
                    if cid not in pending:
                        stale.append((self.kind, cid))
                    elif pending[cid] == (key, raw) and self._checksum(cid, key, raw) == checksum:
                        del pending[cid]
                db.executemany("DELETE FROM entries WHERE kind=? AND card_id=?", stale)
                db.executemany(
                    "INSERT OR REPLACE INTO entries(kind,card_id,source,payload,checksum) VALUES(?,?,?,?,?)",
                    ((self.kind, cid, key, raw, self._checksum(cid, key, raw))
                     for cid, (key, raw) in pending.items()),
                )
        except (sqlite3.Error, OSError):
            # 缓存被锁、只读或空间不足时，仍可按原流程完成本次导出。
            return
