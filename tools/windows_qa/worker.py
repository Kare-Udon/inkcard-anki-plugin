"""每个子进程只加载候选包里的插件。"""

import hashlib
import json
import sys
import time
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def transfer(post, session, scope, snapshot, count):
    def call(action, **body):
        status, value = post("/v2/artifacts/" + action, {**session, **body})
        assert status == 200, (action, status, str(value)[:300])
        return value

    opened = call(
        "open",
        scope_id=scope,
        local_generation=0,
        snapshot_id=snapshot,
        known_file_ids=[],
    )
    manifest = opened["manifest"]
    assert manifest["snapshot_id"] == snapshot and manifest["card_count"] == count
    tid = opened["transfer_id"]
    entries = []
    for i, page in enumerate(manifest["descriptor_pages"]):
        files = call("manifest", transfer_id=tid, page_index=i)["files"]
        assert len(files) == page["record_count"]
        entries.extend(files)
    assert entries
    while entries:
        group = []
        size = 0
        while entries and len(group) < 256 and size + entries[-1]["bytes"] <= 524288:
            group.append(entries.pop())
            size += group[-1]["bytes"]
        assert group
        data = call("batch", transfer_id=tid, file_ids=[e["id"] for e in group])
        assert len(data) == size
        start = 0
        for entry in group:
            end = start + entry["bytes"]
            assert hashlib.sha256(data[start:end]).hexdigest() == entry["id"]
            start = end
    key = str(uuid.uuid4())
    for _ in range(2):
        assert (
            call("commit", transfer_id=tid, commit_key=key, present_file_ids=[])[
                "status"
            ]
            == "committed"
        )


def scale():
    import requests
    from test_snapshot_files import SnapshotFilesHttpTests, make_snapshot

    from inkcards_anki_bridge.device.routes import RouteLimits

    results = []
    for n in (100, 10000, 100000):
        start = time.monotonic()
        case = SnapshotFilesHttpTests()
        case.setUp()
        try:
            assert case.server
            case.router.limits = RouteLimits()
            cards = [
                {
                    "card_id": str(100000 + i),
                    "note_id": str(300000 + i),
                    "ordinal": i,
                    "question": f"问题 {i}",
                    "answer": f"答案 {i}",
                }
                for i in range(n)
            ]
            snap = case.snapshots.publish(
                make_snapshot(cards),
                scope_id="deck:language",
                generation=0,
                applied_watermark=0,
            )
            with requests.Session() as client:
                client.trust_env = False

                def post(path, body, case=case):
                    r = client.post(
                        f"http://127.0.0.1:{case.server.port}" + path,
                        json=body,
                        headers=case.headers,
                        timeout=180,
                    )
                    return r.status_code, r.content if path.endswith(
                        "/batch"
                    ) else r.json()

                transfer(
                    post,
                    {"device_id": "device-a", "session_id": "session-a"},
                    "deck:language",
                    snap.snapshot_id,
                    n,
                )
            results.append(f"{n} 张 {time.monotonic() - start:.2f}s")
            print(results[-1])
        finally:
            case.tearDown()
    return " / ".join(results)


def tests(stage):
    names = {
        "a11": ["test_generation_compatibility"],
        "routes": [
            "test_device_routes",
            "test_compact_jobs",
            "test_compact_routes",
            "test_snapshot_files",
        ],
    }
    if stage in names:
        suite = unittest.defaultTestLoader.loadTestsFromNames(names[stage])
    else:
        from test_compact_service import CompactServiceTests

        suite = unittest.TestSuite(
            CompactServiceTests(name)
            for name in unittest.defaultTestLoader.getTestCaseNames(CompactServiceTests)
            if name.startswith("test_sigkill") == (stage == "crash")
        )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    assert (
        result.testsRun
        and result.wasSuccessful()
        and not result.skipped
        and not result.expectedFailures
    )
    return f"{result.testsRun} 项通过"


def main():
    version, stage, tmp = sys.argv[1:]
    base = Path(tmp)
    addon = base / "addons21/inkcards_anki_bridge"
    sys.path.insert(0, str(ROOT))
    from anki import buildinfo

    print("Anki", buildinfo.version, buildinfo.buildhash, sys.version)
    assert tuple(map(int, buildinfo.version.split("."))) in (
        tuple(map(int, version.split("."))),
        tuple(map(int, version.split("."))) + (0,),
    )
    assert (
        buildinfo.buildhash
        == {
            "26.11": "3bd44804",
            "26.9.4": "c06370ff",
            "26.9.3": "29bb700b",
            "26.8.1": "39e4b0b4",
        }[version]
    )
    expected = json.loads((addon / "manifest.json").read_text("utf8"))["human_version"]
    if stage == "desktop":
        import desktop

        detail = desktop.start(base, addon, version, transfer)
    elif stage == "package":
        import check_windows_package

        sys.argv = [sys.argv[0], str(addon)]
        check_windows_package.main()
        from inkcards_anki_bridge.inkcards_anki_bridge import __version__

        assert __version__ == expected
        detail = "Pillow、中文路径、SQLite"
    else:
        sys.path[:0] = [str(addon), str(ROOT / "cases"), str(addon / "vendor")]
        import inkcards_anki_bridge as plugin

        assert (
            Path(plugin.__file__).resolve().is_relative_to(addon)
            and plugin.__version__ == expected
        )
        detail = scale() if stage == "scale" else tests(stage)
    (base / "result.txt").write_text(detail, "utf8")


if __name__ == "__main__":
    main()
