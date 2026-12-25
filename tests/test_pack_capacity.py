from inkcards_anki_bridge.services.snapshot_files import SnapshotFilesService


def test_pack_commit_above_private_file_limit():
    identifiers = [f"{i:064x}" for i in range(642)]
    assert SnapshotFilesService._ids(identifiers, name="present_file_ids") == identifiers
