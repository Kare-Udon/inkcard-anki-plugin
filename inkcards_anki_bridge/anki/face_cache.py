"""按卡面输入复用最近一次导出的内容，调度与评分上下文始终重新读取。"""

import hashlib
import json

from ..sync_cache import SyncCache


class FaceCache:
    def __init__(self, collection, previous):
        self.entries = {}
        self.used = 0
        self.hits = 0
        self.previous = previous
        self.db = getattr(collection, "db", None)
        self.schema = None
        if not callable(getattr(self.db, "all", None)):
            return
        try:
            # 模板、字段定义和牌组名会影响特殊字段的渲染。
            rows = [
                self.db.all("select * from notetypes order by id"),
                self.db.all("select * from templates order by ntid, ord"),
                self.db.all("select * from fields order by ntid, ord"),
                self.db.all("select id, name from decks order by id"),
            ]
            self.schema = hashlib.sha256(repr(rows).encode())
        except Exception:
            # 旧库或不支持的数据库接口仍可使用原渲染路径。
            self.schema = None

    def keys(self, ids):
        if self.schema is None or not ids:
            return {}
        try:
            rows = self.db.all(
                "select c.id,c.did,c.odid,c.ord,c.flags,n.* from cards c "
                "join notes n on n.id=c.nid where c.id in (" + ",".join("?" for _ in ids) + ")",
                *map(int, ids),
            )
        except Exception:
            self.schema = None
            return {}
        keys = {}
        for row in rows:
            digest = self.schema.copy()
            digest.update(repr(row).encode())
            keys[str(row[0])] = digest.digest()
        return keys

    def get(self, card_id, key):
        entry = self.previous.get(card_id)
        if not entry or entry[0] != key:
            return None
        try:
            question, answer, front, back = json.loads(entry[1])
        except (ValueError, TypeError, RecursionError):
            return None
        if not isinstance(question, str) or not isinstance(answer, str):
            return None
        self._keep(card_id, entry)
        self.hits += 1
        return question, answer, front, back, ()

    def _keep(self, card_id, entry):
        size = len(entry[1])
        if self.used + size <= SyncCache.MAX_BYTES and len(self.entries) < SyncCache.MAX_ROWS:
            self.entries[card_id] = entry
            self.used += size

    def put(self, card_id, key, raw, face):
        # 外部图片即使没有修改笔记也可能被替换或补齐。
        if key is None or face[-1] or any("<img" in side.lower() for side in raw):
            return
        payload = json.dumps(face[:4], ensure_ascii=False, separators=(",", ":")).encode()
        self._keep(card_id, (key, payload))
