"""从 Windows 正式候选包和白名单测试文件组装独立验收包。"""

import json
import sys
import zipfile
from pathlib import Path

if __package__:
    from . import run
else:
    import run


def build(package, output):
    version = run.inspect_package(package)
    root = Path(__file__).resolve().parent
    files = {
        "candidate.ankiaddon": package.read_bytes(),
        "check_windows_package.py": (
            root.parent / "check_windows_package.py"
        ).read_bytes(),
    }
    for name in ("run.py", "worker.py", "desktop.py", "README.md"):
        files[name] = (root / name).read_bytes()
    for case in run.CASES:
        name = "test_" + case + ".py"
        files["cases/" + name] = (root.parents[1] / "tests" / name).read_bytes()
    for mode in ("quick", "release", "retry"):
        files[mode + ".cmd"] = (
            (
                f"""@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 2
where uv >nul 2>&1
if errorlevel 1 (
 echo Missing uv. See README.md
 set "rc=2"
 goto finish
)
uv run --no-project --isolated --python 3.13 python -I -B -X utf8 run.py {mode} %*
set "rc=%errorlevel%"
:finish
popd
for %%a in (%*) do if /i "%%~a"=="--no-pause" exit /b %rc%
pause
exit /b %rc%
"""
            )
            .replace("\n", "\r\n")
            .encode()
        )
    meta = {"version": version, "files": {k: run.digest(v) for k, v in files.items()}}
    output.parent.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
        z.writestr("kit.json", json.dumps(meta, indent=2))
    print(output, meta["files"]["candidate.ankiaddon"])


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
