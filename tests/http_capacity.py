"""在本机测试服务上确定地占用一个工作线程和一个排队名额。"""

import socket
import threading
from contextlib import contextmanager
from unittest.mock import patch

from inkcards_anki_bridge.device.server import DeviceServer


@contextmanager
def two_pending_connections(server: DeviceServer):
    # 若首个请求尚未出队，第二个就会先收到 503，第三个反而可能成功入队。
    started = threading.Event()
    release = threading.Event()
    handle = server._httpd.finish_request

    def hold_first(request, address):
        if not started.is_set():
            started.set()
            release.wait(timeout=5)
        handle(request, address)

    address = ("127.0.0.1", server.port)
    partial = (
        b"POST /v2/pair HTTP/1.1\r\nHost: localhost\r\n"
        b"Content-Type: application/json\r\nContent-Length: 20\r\n\r\n"
        b'{"code":'
    )
    with (
        patch.object(server._httpd, "finish_request", hold_first),
        socket.create_connection(address, timeout=2) as first,
    ):
        first.sendall(partial)
        try:
            if not started.wait(timeout=2):
                raise AssertionError("第一个请求尚未开始处理")
            with socket.create_connection(address, timeout=2) as second:
                second.sendall(partial)
                yield address
        finally:
            release.set()
