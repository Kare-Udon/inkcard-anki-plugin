"""别名对既有 profile 稳定，发布范围遵守绑定地址。"""
from types import SimpleNamespace
from inkcards_anki_bridge.device.discovery import addresses, hostname


def test_legacy_profile_alias():
    assert hostname("profile-a") == "inkcards-104c4491498717b3.local"
    assert hostname("profile-b") != hostname("profile-a")


def test_address_change_and_filtering():
    def nic(name, index, ip):
        return SimpleNamespace(name=name, index=index, ips=[SimpleNamespace(ip=ip, is_IPv4=True)])

    wifi = nic("en0", 1, "192.168.1.2")
    lan = nic("eth0", 2, "192.168.1.3")
    interfaces = [wifi, lan, nic("lo", 3, "127.0.0.1"), nic("utun1", 4, "10.0.0.1")]
    assert addresses(interfaces, "0.0.0.0") == (("192.168.1.2", 1), ("192.168.1.3", 2))
    assert addresses(interfaces, "192.168.1.2") == addresses([wifi], "0.0.0.0")
    assert addresses([wifi], "192.168.1.3") == ()
