"""按用户配置发布一个稳定的 IPv4 主机名，地址变化时撤销旧记录。"""
from __future__ import annotations

import hashlib
import importlib
import ipaddress
import threading
import sys


def hostname(profile_id):
    return "inkcards-" + hashlib.sha256(profile_id.encode()).hexdigest()[:16] + ".local"


def addresses(adapters, bind):
    selected = []
    for adapter in adapters:
        if adapter.name.lower().startswith(("lo", "utun", "feth", "docker", "veth", "awdl", "llw", "tun", "tap")):
            continue
        for item in adapter.ips:
            if not item.is_IPv4 or bind not in ("0.0.0.0", item.ip):
                continue
            ip = ipaddress.IPv4Address(item.ip)
            if ip.is_loopback or ip.is_unspecified or ip.is_multicast or ip.is_link_local:
                continue
            pair = (item.ip, adapter.index)
            if pair not in selected:
                selected.append(pair)
    return tuple(selected)


class Publisher:
    def __init__(self, profile_id, bind, port, logger):
        self.name = hostname(profile_id)
        self.bind, self.port, self.logger = bind, port, logger
        self.closed = threading.Event()
        self.worker = threading.Thread(target=self._run, name="inkcards-mdns", daemon=True)
        self.published = ()

    def status(self):
        return {"name": self.name, "published": bool(self.published)}

    def start(self):
        try:
            self.worker.start()
        except RuntimeError as error:
            self.logger.log_exception("discovery", "start_failed", error, stage="mdns")

    def stop(self):
        self.closed.set()
        if self.worker.is_alive():
            self.worker.join(timeout=1.5)

    def _run(self):
        # 宿主把插件作为包导入，测试则直接从插件根目录导入。
        prefix = __package__.rpartition(".inkcards_anki_bridge.")[0]
        package = (prefix + "." if prefix else "") + "vendor.lan."
        registration = None
        previous = ()
        try:
            ifaddr = importlib.import_module(package + "ifaddr")
            while not self.closed.is_set():
                try:
                    interfaces = addresses(ifaddr.get_adapters(), self.bind)
                    ips = tuple(ip for ip, _ in interfaces)
                    if interfaces != previous:
                        self.published = ()
                        if registration:
                            registration.close()
                            registration = None
                        previous = interfaces
                        if ips and not self.closed.is_set():
                            if sys.platform == "darwin":
                                from .bonjour import Bonjour
                                registration = Bonjour(self.name, interfaces)
                            else:
                                mdns = importlib.import_module(package + "zeroconf")
                                registration = mdns.Zeroconf(interfaces=list(ips), ip_version=mdns.IPVersion.V4Only)
                                kind = "_inkcards._tcp.local."
                                service = mdns.ServiceInfo(
                                    kind, self.name.split(".")[0] + "." + kind,
                                    server=self.name + ".", port=self.port,
                                    parsed_addresses=list(ips), host_ttl=15, other_ttl=30,
                                )
                                registration.register_service(service)
                    if registration and (sys.platform != "darwin" or registration.ready()):
                        self.published = ips
                except Exception as error:
                    self.logger.log_exception("discovery", "publish_failed", error, stage="mdns")
                    self.published = previous = ()
                    if registration:
                        registration.close()
                        registration = None
                    self.closed.wait(10)
                self.closed.wait(1)
        except Exception as error:
            self.logger.log_exception("discovery", "unavailable", error, stage="mdns")
        finally:
            self.published = ()
            if registration:
                registration.close()
