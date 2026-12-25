from __future__ import annotations

import http.client
import json
import socket
import tempfile
import time
import unittest
from dataclasses import replace
import uuid
import secrets
from pathlib import Path

from inkcards_anki_bridge.device.auth import DeviceAuthenticator
from inkcards_anki_bridge.device.routes import DeviceRouter, RouteLimits
from inkcards_anki_bridge.device.server import DeviceServer, ServerLimits
from inkcards_anki_bridge.services.inbox import InboxService
from inkcards_anki_bridge.storage import ProfileStore


class DeviceServerTests(unittest.TestCase):
    def test_body_progress_has_its_own_timeout_after_headers(self):
        self.server._httpd.limits = replace(self.server.limits, read_timeout=0.03,
                                            body_timeout=0.2, body_total_timeout=0.5)
        with socket.create_connection(("127.0.0.1", self.server.port), timeout=2) as sock:
            sock.sendall(b"POST /v2/pair HTTP/1.1\r\nHost: localhost\r\nContent-Length: 2\r\n\r\n{")
            time.sleep(0.08)
            sock.sendall(b"}")
            response = http.client.HTTPResponse(sock)
            response.begin()
            self.assertEqual(response.status, 400)
            self.assertEqual(json.loads(response.read())["error"]["code"], "missing_field")

    def test_body_total_budget_is_bounded_even_with_progress(self):
        self.server._httpd.limits = replace(self.server.limits, body_timeout=0.2, body_total_timeout=0.3)
        with socket.create_connection(("127.0.0.1", self.server.port), timeout=2) as sock:
            sock.sendall(b"POST /v2/pair HTTP/1.1\r\nHost: localhost\r\nContent-Length: 50\r\n\r\n{")
            for _ in range(4):
                time.sleep(0.08)
                sock.sendall(b" ")
            response = http.client.HTTPResponse(sock)
            response.begin()
            self.assertEqual(response.status, 408)

    def test_partial_body_timeout_returns_structured_408_and_service_recovers(self):
        with socket.create_connection(("127.0.0.1", self.server.port), timeout=2) as sock:
            sock.sendall(b"POST /v2/pair HTTP/1.1\r\nHost: localhost\r\n"
                         b"Content-Length: 20\r\n\r\n{")
            response = http.client.HTTPResponse(sock)
            response.begin()
            self.assertEqual(response.status, 408)
            self.assertEqual(json.loads(response.read())["error"]["code"], "request_body_timeout")
        status, _ = self.request("POST", "/v2/pair", {})
        self.assertEqual(status, 400)

    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.store = ProfileStore(Path(self.tempdir.name), profile_id="profile-a")
        self.auth = DeviceAuthenticator(self.store, clock=lambda: int(time.time() * 1000))
        self.router = DeviceRouter(
            self.auth,
            InboxService(self.store),
            limits=RouteLimits(max_request_bytes=1024, max_response_bytes=4096),
        )
        self.server = DeviceServer(
            self.router,
            host="127.0.0.1",
            port=0,
            limits=ServerLimits(
                max_workers=1,
                work_queue_size=1,
                max_connections=2,
                read_timeout=0.25,
                body_timeout=0.25,
                write_timeout=0.25,
                shutdown_timeout=1.0,
            ),
        )
        self.server.start()

    def tearDown(self) -> None:
        self.server.stop()
        self.store.close()
        self.tempdir.cleanup()

    def request(self, method: str, path: str, body: object, headers: dict | None = None):
        raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        connection = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=2)
        connection.request(method, path, raw, {"Content-Type": "application/json", **(headers or {})})
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response.status, json.loads(data.decode("utf-8"))

    def test_discovery_uses_socket_address_and_existing_pairing(self):
        import hashlib
        import hmac

        token = "ab" * 32
        self.store.register_device("device-a", token)
        request = {"device_id": "device-a", "nonce": "aa" * 16}
        url = "/v2/discover"
        status, data = self.request("POST", url, request, {"Host": "evil", "X-InkCards-Local": "evil"})
        self.assertEqual(status, 200)
        target = f"127.0.0.1:{self.server.port}"
        message = f"inkcards-discovery-v1|profile-a|device-a|{request['nonce']}|{target}"
        proof = hmac.digest(hashlib.sha256(token.encode()).digest(), message.encode(), "sha256").hex()
        self.assertEqual(data, {"proof": proof, "endpoint": target})
        self.assertEqual(self.request("POST", url, dict(request, nonce=""))[0], 400)
        self.store.revoke_device("device-a")
        self.assertEqual(self.request("POST", url, request)[0], 403)

    def test_real_loopback_pair_handshake_and_deferred_pull(self) -> None:
        code = self.auth.issue_pairing_code()
        token = secrets.token_hex(32)
        pairing_id = str(uuid.uuid4())
        status, body = self.request("POST", "/v2/pair", {"code": code, "device_id": "device-a", "pairing_id": pairing_id, "token": token})
        self.assertEqual(status, 200)
        self.assertNotIn("token", body)
        self.assertEqual(self.request("POST", "/v2/pair/confirm", {"device_id": "device-a", "pairing_id": pairing_id}, {"Authorization": "Bearer " + token})[0], 200)
        status, body = self.request(
            "POST",
            "/v2/handshake",
            {"protocol": "x4-2", "device_id": "device-a", "session_id": "session-a"},
            {"Authorization": "Bearer " + token},
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["protocol"], "x4-2")
        for version, outdated in [("0.2.9", True), ("0.2.98", False)]:
            status, hello = self.request(
                "POST", "/v2/handshake",
                {"protocol": "x4-2", "device_id": "device-a", "session_id": "session-a"},
                {"Authorization": "Bearer " + token, "X-InkCards-Version": version},
            )
            self.assertEqual(status, 200)
            self.assertEqual(hello["device_update_required"], outdated)
        status, body = self.request(
            "POST", "/v2/pull/open", {}, {"Authorization": "Bearer " + token}
        )
        self.assertEqual(status, 503)
        self.assertEqual(body["error"]["code"], "capability_unavailable")

    def test_body_limit_and_unknown_route_are_bounded(self) -> None:
        status, body = self.request("POST", "/v2/unknown", {"large": "x"})
        self.assertEqual(status, 404)
        self.assertEqual(body["error"]["code"], "not_found")
        connection = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=2)
        raw = b"{" + b"x" * 1100 + b"}"
        connection.request(
            "POST",
            "/v2/pair",
            raw,
            {"Content-Type": "application/json", "Content-Length": str(len(raw))},
        )
        response = connection.getresponse()
        self.assertEqual(response.status, 413)
        body = json.loads(response.read().decode("utf-8"))
        self.assertEqual(body["error"]["code"], "request_too_large")
        connection.close()

    def test_slow_body_times_out_and_stop_is_idempotent(self) -> None:
        sock = socket.create_connection(("127.0.0.1", self.server.port), timeout=2)
        sock.sendall(
            b"POST /v2/pair HTTP/1.1\r\n"
            b"Host: localhost\r\n"
            b"Content-Type: application/json\r\n"
            b"Content-Length: 20\r\n\r\n"
            b"{\"code\":"
        )
        started = time.monotonic()
        self.server.stop()
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 2.0)
        self.server.stop()
        sock.close()

    def test_slow_head_is_closed_by_read_timeout(self) -> None:
        sock = socket.create_connection(("127.0.0.1", self.server.port), timeout=2)
        sock.sendall(b"POST /v2/pair HTTP/1.1\r\nHost: localhost\r\n")
        sock.settimeout(1.5)
        started = time.monotonic()
        received = sock.recv(512)
        elapsed = time.monotonic() - started
        self.assertEqual(received, b"")
        self.assertLess(elapsed, 1.25)
        sock.close()

    def test_concurrent_connection_cap_rejects_excess_work(self) -> None:
        first = socket.create_connection(("127.0.0.1", self.server.port), timeout=2)
        second = None
        third = None
        try:
            first.sendall(
                b"POST /v2/pair HTTP/1.1\r\nHost: localhost\r\n"
                b"Content-Type: application/json\r\nContent-Length: 20\r\n\r\n"
                b"{\"code\":"
            )
            second = socket.create_connection(("127.0.0.1", self.server.port), timeout=2)
            second.sendall(
                b"POST /v2/pair HTTP/1.1\r\nHost: localhost\r\n"
                b"Content-Type: application/json\r\nContent-Length: 20\r\n\r\n"
                b"{\"code\":"
            )
            third = socket.create_connection(("127.0.0.1", self.server.port), timeout=2)
            third.sendall(b"GET /v2/sync/status HTTP/1.1\r\nHost: localhost\r\n\r\n")
            third.settimeout(2)
            rejected = third.recv(512)
            self.assertTrue(rejected.startswith(b"HTTP/1.1"))
            self.assertIn(b"503", rejected)
        finally:
            first.close()
            if second is not None:
                second.close()
            if third is not None:
                third.close()

    def test_port_occupation_is_reported(self) -> None:
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        occupied_port = listener.getsockname()[1]
        try:
            with self.assertRaises(OSError):
                DeviceServer(self.router, host="127.0.0.1", port=occupied_port)
        finally:
            listener.close()


if __name__ == "__main__":
    unittest.main()
