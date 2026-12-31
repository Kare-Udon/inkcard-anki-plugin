"""设备日志必须认证、持久化并严格排除任意正文或凭据字段。"""

import json
from unittest.mock import patch

from tests.test_device_routes import DeviceRouteTests


class DeviceFlightTests(DeviceRouteTests):
    def report(self):
        return {
            "schema": "inkcards-sync-flight-v1",
            "app_version": "0.2.70",
            "status": "running",
            "events": [
                {
                    "sequence": 1,
                    "stage": "descriptor_decode",
                    "ms": 1000,
                    "heap": 1900000,
                    "bytes": 32700,
                    "kind": "index",
                }
            ],
        }

    def send(self, report, headers=None, session="session-a"):
        return self.call(
            "POST",
            "/v2/diagnostics/report",
            {"device_id": "device-a", "session_id": session, "report": report},
            self.headers if headers is None else headers,
        )

    def test_only_known_causes_allowed_on_sync_failure(self):
        report = self.report()
        report["app_version"] = "0.4.0"
        event = report["events"][0]
        event.update(stage="sync_failure", code="fsrs_disabled", http=409)
        self.assertEqual(self.send(report)[0], 200)
        for update in ({"code": "secret_token"}, {"code": ["fsrs_disabled"]},
                       {"stage": "file_hash"}, {"http": 600}, {"message": "private"}):
            self.assertEqual(self.send(dict(report, events=[dict(event, **update)]))[0], 422)

    def test_authenticated_bounded_report_is_persisted(self):
        self.assertEqual(self.send(self.report())[0], 200)
        path = self.store.root / "diagnostics/device-flight.jsonl"
        self.assertEqual(json.loads(path.read_text().splitlines()[-1]), self.report())
        self.assertEqual(self.send(self.report(), headers={})[0], 401)
        self.assertEqual(self.send(self.report(), session="foreign-session")[0], 409)
        for _ in range(70):
            self.assertEqual(self.send(self.report())[0], 200)
        self.assertLessEqual(path.stat().st_size, 65536)
        self.assertLessEqual(len(path.read_text().splitlines()), 16)
        for changes in [
            {"card_text": "secret"},
            {"token": "secret"},
            {"stage": "secret"},
            {"heap": True},
        ]:
            value = self.report()
            value["events"][0].update(changes)
            self.assertEqual(self.send(value)[0], 422)
        self.assertNotIn("secret", path.read_text())

    def test_previous_diagnostic_version_and_file_phase_remain_supported(self):
        for version in (
            "0.2.68", "0.2.69", "0.2.101", "0.2.102", "0.3.0", "0.3.12345",
            "0.4.0", "0.4.1", "0.4.99999",
        ):
            old = self.report()
            old["app_version"] = version
            self.assertEqual(self.send(old)[0], 200)
        for invalid in (
            "0.3.", "0.3.000", "0.3.1-dev", "0.3.123456", "0.3.1\n", "0.3.秘密",
            "0.4.", "0.4.000", "0.4.1-dev", "0.4.123456", "0.4.1\n", "0.4.秘密", "0.5.0", None, [],
        ):
            self.assertEqual(self.send(dict(self.report(), app_version=invalid))[0], 422)
        current = self.report()
        current["events"][0]["stage"] = "file_existing"
        self.assertEqual(self.send(current)[0], 200)
        current["events"][0]["stage"] = "descriptor_existing"
        self.assertEqual(self.send(current)[0], 200)

    def test_batch_and_storage_evidence_is_bounded(self):
        report = self.report()
        report["app_version"] = "0.2.99"
        event = report["events"][0]
        event.update(stage="batch_response", code="batch_save_io", bytes=2066718,
                     elapsed=15300, received=15300, http=200, count=64, completed=0)
        self.assertEqual(self.send(report)[0], 200)
        event.update(stage="pack_append", code="io_error", bytes=97012, offset=12345678)
        self.assertEqual(self.send(report)[0], 200)
        for extra in [{"offset": -1}, {"bytes": 2097153}, {"http": True},
                      {"path": "secret"}, {"code": "secret"}, {"count": 257}]:
            self.assertEqual(self.send(dict(report, events=[dict(event, **extra)]))[0], 422)

    def test_disk_failure_has_no_success_ack(self):
        with patch(
            "inkcards_anki_bridge.device.routes.save_report",
            side_effect=OSError("disk full"),
        ):
            status, body = self.send(self.report())
        self.assertEqual(status, 503)
        self.assertNotIn("received", body)
        self.assertFalse((self.store.root / "diagnostics/device-flight.jsonl").exists())

    def test_current_bounded_scan_and_cleanup_stages_are_accepted(self):
        current = self.report()
        current["app_version"] = "0.2.71"
        for stage in ("admit_candidate", "missing_files", "prepare",
                      "collect_repository", "collect_repository_done"):
            current["events"][0]["stage"] = stage
            self.assertEqual(self.send(current)[0], 200)
