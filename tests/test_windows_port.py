"""Windows 分支的跨平台回归。真实 wheel 由构建环境提供。"""
import hashlib
import json
import os
import stat
import zipfile
from pathlib import Path

import pytest

from inkcards_anki_bridge import profile_identity as identity
from tools import package_ankiaddon as package


def test_windows_identity_reopens_without_unix_mode_bits(tmp_path, monkeypatch):
    monkeypatch.setattr(identity, "_WINDOWS", True, raising=False)
    monkeypatch.delattr(os, "fchmod", raising=False)
    root = tmp_path / "用户 配置"
    profile = tmp_path / "日本語"
    saved = identity.load_or_create_profile_identity(root, profile)
    saved.identity_path.chmod(0o666)
    assert identity.load_or_create_profile_identity(root, profile) == saved
    saved.identity_path.write_bytes(b"{}")
    with pytest.raises(identity.ProfileIdentityError):
        identity.load_or_create_profile_identity(root, profile)


@pytest.mark.skipif(os.name == "nt", reason="POSIX 文件权限")
def test_posix_permissions_still_required(tmp_path):
    saved = identity.load_or_create_profile_identity(tmp_path, tmp_path / "a")
    assert stat.S_IMODE(saved.identity_path.stat().st_mode) == 0o600
    saved.identity_path.chmod(0o644)
    with pytest.raises(identity.ProfileIdentityError):
        identity.load_or_create_profile_identity(tmp_path, tmp_path / "a")


def test_windows_rejects_wrong_wheel(tmp_path):
    wheel = tmp_path / "wrong.whl"
    wheel.write_bytes(b"invalid wheel")
    output = tmp_path / "windows.ankiaddon"
    with pytest.raises(package.PackageError, match="SHA-256"):
        package.write_package(package.source_root(), output, windows_wheel=wheel)
    assert not output.exists()


def test_windows_archive(tmp_path):
    if not os.environ.get("INKCARDS_WINDOWS_WHEEL"):
        pytest.skip("需要提供官方 Windows x64 Pillow wheel")
    wheel = Path(os.environ["INKCARDS_WINDOWS_WHEEL"])
    output = tmp_path / "windows.ankiaddon"
    package.write_package(package.source_root(), output, windows_wheel=wheel)
    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
        assert len(names) == len(set(n.casefold() for n in names))
        assert not any(n.endswith((".so", ".dylib")) for n in names)
        assert "vendor/lan/ifaddr/_win32.py" in names
        assert "vendor/lan/zeroconf/__init__.py" in names
        assert archive.read("vendor/PIL/_imaging.cp313-win_amd64.pyd")[:2] == b"MZ"
        manifest = json.loads(archive.read("vendor/manifest.json"))
        assert manifest["platform"] == "cp313-cp313-win_amd64"
        assert manifest["files"] == {
            n[7:]: hashlib.sha256(archive.read(n)).hexdigest()
            for n in names if n.startswith("vendor/") and n != "vendor/manifest.json"
        }
