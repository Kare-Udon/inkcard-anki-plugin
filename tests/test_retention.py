"""仅用临时库验证清理、引用和断电回滚。"""

import pytest

from inkcards_anki_bridge.services.snapshot_files import SnapshotFilesService
from inkcards_anki_bridge.services.snapshots import SnapshotService
from inkcards_anki_bridge.storage import ProfileStore, StorageError
from tests.test_snapshot_files import make_snapshot


def test_prune_shared_packages_and_rollback(tmp_path):
    store = ProfileStore(tmp_path, profile_id="profile-a")
    service = SnapshotService(store)
    files = SnapshotFilesService(store)
    ids = []
    for i in range(4):
        snap = make_snapshot(
            [dict(card_id="101", note_id="201", ordinal=0, question=str(i), answer="A")]
        )
        sid = service.publish(snap, scope_id="all", generation=0).snapshot_id
        files._prepare_snapshot(store.get_snapshot(sid))
        ids.append(sid)

    def live():
        return store._read(
            lambda db: {r[0] for r in db.execute("SELECT snapshot_id FROM snapshots")}
        )

    with store._transaction() as db:
        db.execute(
            "CREATE TRIGGER fail_gc BEFORE DELETE ON artifact_files BEGIN SELECT RAISE(ABORT,'stop'); END"
        )
    with pytest.raises(StorageError):
        store.prune_snapshots(ids[-1])
    assert live() == set(ids)
    with store._transaction() as db:
        db.execute("DROP TRIGGER fail_gc")
    assert store.prune_snapshots(ids[-1]) == 2
    assert live() == set(ids[-2:])
    assert store.prune_snapshots(ids[-1]) == 0
    with store._transaction() as db:
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert (
            db.execute(
                "SELECT count(*) FROM artifact_files WHERE kind='schedule'"
            ).fetchone()[0]
            == 1
        )
        assert (
            db.execute(
                "SELECT count(*) FROM artifact_files WHERE kind='text'"
            ).fetchone()[0]
            == 2
        )
    store.close()


def test_active_base_and_pending_transfer_survive_until_commit(tmp_path):
    store = ProfileStore(tmp_path, profile_id="profile-a")
    store.register_device("device-a", "token-a")
    store.open_session("device-a", "session-a")
    service = SnapshotService(store)
    ids = []
    for i in range(4):
        snap = make_snapshot(
            [dict(card_id="101", note_id="201", ordinal=0, question=str(i), answer="A")]
        )
        ids.append(service.publish(snap, scope_id="all", generation=0).snapshot_id)
    with store._transaction() as db:
        for i, status in enumerate(("committed", "prepared", "prepared")):
            db.execute(
                "INSERT INTO artifact_transfers(profile_id,device_id,session_id,transfer_id,snapshot_id,"
                "scope_id,generation,known_watermark,snapshot_checksum,context_json,manifest_hash,status,"
                "created_at_ms,updated_at_ms) VALUES('profile-a','device-a','session-a',?,?,'all',0,0,?,'{}',?,?,?,?)",
                (str(i), ids[i], "a" * 64, "b" * 64, status, i, i),
            )
    assert store.prune_snapshots(ids[-1]) == 0
    with store._transaction() as db:
        db.execute(
            "UPDATE artifact_transfers SET status='committed', updated_at_ms=10 WHERE transfer_id='2'"
        )
    assert store.prune_snapshots(ids[0]) == 0
    assert store.prune_snapshots(ids[-1]) == 2
    assert store.active_artifact_bases() == {ids[2]}
    store.close()


def test_compact_large_free_space_only_with_disk_headroom(tmp_path, monkeypatch):
    import shutil
    from types import SimpleNamespace

    store = ProfileStore(tmp_path, profile_id="profile-a")
    with store._transaction() as db:
        db.execute("CREATE TABLE scratch AS SELECT zeroblob(1048576)")
        db.execute("DROP TABLE scratch")
    size = store.db_path.stat().st_size
    assert not store.compact_if_needed()
    with monkeypatch.context() as patch:
        patch.setattr(shutil, "disk_usage", lambda _: SimpleNamespace(free=0))
        assert not store.compact_if_needed(min_free_bytes=0)
    assert store.compact_if_needed(min_free_bytes=0)
    assert store.db_path.stat().st_size < size
    store.close()
