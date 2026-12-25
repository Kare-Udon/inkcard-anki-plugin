"""缓存可丢弃，不能成为同步或卡库的依赖。"""

import sqlite3
from contextlib import closing

from inkcards_anki_bridge.sync_cache import SyncCache


def test_binding_pruning_and_corruption(tmp_path):
    cache = SyncCache(tmp_path, "face", ("profile", "build"))
    rows = {"1": (b"a"*32, b"first"), "2": (b"b"*32, b"second")}
    cache.save(rows)
    assert cache.load() == rows
    assert not SyncCache(tmp_path, "face", ("other", "build")).load()
    assert not SyncCache(tmp_path, "face", ("profile", "next")).load()
    assert not SyncCache(tmp_path, "schedule", ("profile", "build")).load()
    with closing(sqlite3.connect(cache.path)) as db:
        db.execute("UPDATE entries SET source=zeroblob(32) WHERE card_id='1'")
        db.commit()
    assert cache.load() == {"2": rows["2"]}
    cache.save({"1": rows["1"]})
    assert cache.load() == {"1": rows["1"]}


def test_unusable_cache_is_optional(tmp_path):
    cache = SyncCache(tmp_path, "face", "profile")
    cache.path.write_bytes(b"damaged cache")
    assert not cache.load()
    cache.save({"1": (b"x"*32, b"face")})
    assert not cache.load()
