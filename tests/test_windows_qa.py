"""Windows 验收包的离线保护与结果判定，可在任意开发平台执行。"""

import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from tools.windows_qa import bundle, run, worker


class WindowsQaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "test.ankiaddon"

    def make(self, extra=(), version="0.4.0"):
        with zipfile.ZipFile(self.file, "w") as z:
            z.writestr(
                "manifest.json",
                json.dumps(
                    {"package": "inkcards_anki_bridge", "human_version": version}
                ),
            )
            for name in [
                "__init__.py",
                "inkcards_anki_bridge/plugin.py",
                "vendor/PIL/_imaging.cp313-win_amd64.pyd",
                *extra,
            ]:
                z.writestr(name, "mock")

    def test_windows_archive_paths(self):
        for bad in (
            "../x",
            "/x",
            "C:/x",
            "a\\..\\x",
            "a:b",
            "CON.txt",
            "AUX/x",
            "a./x",
            "MANIFEST.JSON",
            "a/../x",
            "x//y",
            "vendor/PIL/_imaging.so",
            "meta.json",
            "user_files/profile/data",
        ):
            self.make([bad])
            with self.subTest(name=bad), self.assertRaises(ValueError):
                run.inspect_package(self.file)

    def test_build_pins_package_and_cases(self):
        self.make()
        output = self.root / "qa.zip"
        bundle.build(self.file, output)
        with zipfile.ZipFile(output) as z:
            self.assertTrue(
                {
                    "quick.cmd",
                    "release.cmd",
                    "retry.cmd",
                    "run.py",
                    "cases/test_generation_compatibility.py",
                }
                <= set(z.namelist())
            )
            z.extractall(self.root / "kit")
        root = self.root / "kit"
        self.assertEqual(run.verify(root)["version"], "0.4.0")
        for path in [
            root / "candidate.ankiaddon",
            root / "cases/test_generation_compatibility.py",
        ]:
            data = path.read_bytes()
            path.write_bytes(data + b"changed")
            with self.assertRaises(ValueError):
                run.verify(root)
            path.write_bytes(data)

    def test_plans_and_exits(self):
        quick = run.plan("quick")
        full = run.plan("release")
        self.assertTrue(set(quick) <= set(full))
        self.assertIn(("26.11", "desktop"), quick)
        self.assertIn(("26.11", "a11"), quick)
        self.assertIn(("26.11", "scale"), full)
        self.assertIn(("26.11", "crash"), full)
        self.assertNotIn(("26.11", "scale"), quick)
        self.assertFalse(run.success([]))
        for bad in ("FAIL", "TIMEOUT", "SKIP", "ERROR"):
            self.assertFalse(run.success([{"status": "PASS"}, {"status": bad}]))
        self.assertTrue(run.success([{"status": "PASS"}]))

    def test_reject_foreign_retry(self):
        report = {
            "package_sha256": "old",
            "results": [{"version": "26.11", "stage": "desktop", "status": "FAIL"}],
        }
        with self.assertRaises(ValueError):
            run.retry_plan(report, "new")
        self.assertEqual(run.retry_plan(report, "old"), [("26.11", "desktop")])
        report["results"][0]["stage"] = "other"
        with self.assertRaises(ValueError):
            run.retry_plan(report, "old")

    def test_escape_report(self):
        page = run.html_report(
            {
                "mode": "quick",
                "version": "0.4.0",
                "package_sha256": "123",
                "results": [
                    {
                        "stage": "desktop",
                        "version": "26.11",
                        "status": "FAIL",
                        "seconds": 1,
                        "detail": "<script>",
                    }
                ],
            }
        )
        self.assertNotIn("<script>", page)
        self.assertIn("FAIL", page)

    def test_incomplete_manifest_and_untracked_cases_rejected(self):
        self.make()
        output = self.root / "qa.zip"
        bundle.build(self.file, output)
        root = self.root / "kit"
        with zipfile.ZipFile(output) as z:
            z.extractall(root)
        extra = root / "cases" / "anki.py"
        extra.write_text("untracked")
        with self.assertRaises(ValueError):
            run.verify(root)
        extra.unlink()
        path = root / "kit.json"
        meta = json.loads(path.read_text())
        del meta["files"]["worker.py"]
        path.write_text(json.dumps(meta))
        with self.assertRaises(ValueError):
            run.verify(root)

    def test_zero_exit_without_completion_is_not_success(self):
        self.make()
        self.file.rename(self.root / "candidate.ankiaddon")
        with (
            mock.patch.object(run, "ROOT", self.root),
            mock.patch.object(run, "environment", return_value="python"),
            mock.patch.object(subprocess, "Popen") as popen,
            mock.patch.object(subprocess, "run") as cleanup,
        ):
            process = popen.return_value.__enter__.return_value
            process.wait.return_value = 0
            process.pid = 1234
            self.assertEqual(
                run.execute("26.11", "desktop", self.root)["status"], "FAIL"
            )
            cleanup.assert_not_called()
            process.wait.side_effect = subprocess.TimeoutExpired("worker", 110)
            self.assertEqual(
                run.execute("26.11", "desktop", self.root)["status"], "TIMEOUT"
            )
            self.assertEqual(
                cleanup.call_args.args[0], ["taskkill", "/PID", "1234", "/T", "/F"]
            )

    def test_corrupted_batch_never_commits(self):
        calls = []

        def post(path, body):
            action = path.split("/")[-1]
            calls.append(action)
            return 200, {
                "open": {
                    "transfer_id": "test",
                    "manifest": {
                        "card_count": 1,
                        "snapshot_id": "one",
                        "descriptor_pages": [{"record_count": 1}],
                    },
                },
                "manifest": {"files": [{"id": run.digest(b"1"), "bytes": 1}]},
                "batch": b"2",
            }[action]

        with self.assertRaises(AssertionError):
            worker.transfer(post, {}, "scope", "one", 1)
        self.assertEqual(calls, ["open", "manifest", "batch"])
