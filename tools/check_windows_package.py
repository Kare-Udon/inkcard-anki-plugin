"""用 Windows CPython 3.13 x64 对解包后的插件做隔离检查，不读用户卡库。"""
import io
import platform
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    if sys.platform != "win32" or sys.version_info[:2] != (3, 13) or platform.machine().upper() != "AMD64":
        raise RuntimeError("需要 Windows x64 CPython 3.13")
    root = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(root.parent))
    from inkcards_anki_bridge.inkcards_anki_bridge import __version__, plugin
    from inkcards_anki_bridge.inkcards_anki_bridge.anki.media_lab import Image, ImageOps
    from inkcards_anki_bridge.inkcards_anki_bridge.storage import ProfileStore
    from inkcards_anki_bridge.vendor.lan import ifaddr, zeroconf

    assert Path(plugin.__file__).resolve().is_relative_to(root)
    assert Path(Image.__file__).resolve().is_relative_to(root / "vendor")
    assert Image.__version__ == "12.3.0"
    for fmt in ("PNG", "JPEG", "WEBP"):
        stream = io.BytesIO()
        Image.new("RGB", (32, 16), "white").save(stream, fmt)
        with Image.open(stream) as source:
            assert ImageOps.exif_transpose(source).convert("L").getpixel((1, 1)) == 255
    print("Windows", sys.version, __version__, "Pillow", Image.__version__)
    with TemporaryDirectory() as folder:
        user = Path(folder) / "用户 文件"
        profile = Path(folder) / "墨卡 日本語"
        original = plugin.load_or_create_profile_identity(user, profile)
        for _ in range(2):
            current = plugin.load_or_create_profile_identity(user, profile)
            assert original == current
            store = ProfileStore(current.root, profile_id=current.profile_id)
            assert store.get_collection_generation() == 0
            store.close()
    print("profile identity and SQLite OK")
    print("adapter count", len(ifaddr.get_adapters()), zeroconf.IPVersion.V4Only)


if __name__ == "__main__":
    main()
