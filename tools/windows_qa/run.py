"""Windows 验收驱动。每个阶段使用独立解包目录和进程。"""

import argparse
import hashlib
import html
import json
import os
import platform
import re
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSIONS = ("26.11", "26.9.4", "26.9.3", "26.8.1")
CASES = (
    "generation_compatibility",
    "compact_service",
    "snapshot_files",
    "device_routes",
    "compact_routes",
    "compact_jobs",
)
TITLES = {
    "package": "安装包与图片",
    "desktop": "桌面配对与同步",
    "a11": "A11 与历史冲突",
    "routes": "协议与兼容",
    "native": "评分与恢复",
    "crash": "写回中断",
    "scale": "百张至十万张",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inspect_package(path):
    with zipfile.ZipFile(path) as z:
        seen = set()
        for item in z.infolist():
            name = item.filename
            key = name.casefold()
            for part in key.split("/"):
                if (
                    not part
                    or part.endswith((" ", "."))
                    or re.search(r'[\\:*?"<>|\x00-\x1f]', part)
                    or re.fullmatch(
                        r"con|prn|aux|nul|com[1-9]|lpt[1-9]", part.split(".")[0]
                    )
                ):
                    raise ValueError(name)
            if (
                key in seen
                or stat.S_ISLNK(item.external_attr >> 16)
                or key == "meta.json"
                or key.startswith("user_files/")
                and key != "user_files/readme.txt"
                or key.endswith((".so", ".dylib"))
                or key.endswith(".pyd")
                and not key.endswith(".cp313-win_amd64.pyd")
            ):
                raise ValueError(name)
            seen.add(key)
        required = {
            "manifest.json",
            "__init__.py",
            "inkcards_anki_bridge/plugin.py",
            "vendor/PIL/_imaging.cp313-win_amd64.pyd",
        }
        if not required.issubset(z.namelist()) or z.testzip():
            raise ValueError("Windows x64 安装包不完整")
        m = json.loads(z.read("manifest.json"))
        if m["package"] != "inkcards_anki_bridge" or not re.fullmatch(
            r"\d+\.\d+\.\d+", m["human_version"]
        ):
            raise ValueError("插件身份或版本错误")
        return m["human_version"]


def verify(root):
    meta = json.loads((root / "kit.json").read_text("utf8"))
    required = {
        "candidate.ankiaddon",
        "run.py",
        "desktop.py",
        "worker.py",
        "check_windows_package.py",
        "README.md",
        "quick.cmd",
        "release.cmd",
        "retry.cmd",
    }
    required.update(f"cases/test_{case}.py" for case in CASES)
    actual = {
        p.relative_to(root).as_posix()
        for folder in (root, root / "cases")
        for p in folder.glob("*.py")
    }
    if set(meta["files"]) != required or not actual <= required:
        raise ValueError("验收工具清单不匹配，请解压到独立目录")
    for name, sha in meta["files"].items():
        if digest((root / name).read_bytes()) != sha:
            raise ValueError("文件已改变，请重新解压或重新打包 " + name)
    if meta["version"] != inspect_package(root / "candidate.ankiaddon"):
        raise ValueError("版本不匹配")
    return meta


def plan(mode):
    jobs = [(VERSIONS[0], stage) for stage in ("package", "desktop", "a11")]
    if mode == "release":
        jobs.extend(
            [(VERSIONS[0], "routes"), (VERSIONS[0], "native"), (VERSIONS[0], "crash")]
        )
        for version in VERSIONS[1:]:
            jobs.append((version, "desktop"))
            if version != "26.8.1":
                jobs.extend((version, s) for s in ("a11", "native"))
        jobs.append((VERSIONS[0], "scale"))
    return jobs


def retry_plan(report, sha):
    jobs = [
        (r["version"], r["stage"]) for r in report["results"] if r["status"] != "PASS"
    ]
    if report["package_sha256"] != sha or not set(jobs) <= set(plan("release")):
        raise ValueError("旧报告与当前包或测试不匹配")
    return jobs


def success(rows):
    return bool(rows) and all(row["status"] == "PASS" for row in rows)


def html_report(report):
    esc = html.escape
    rows = report["results"]
    result = "PASS" if success(rows) else "FAIL"
    seconds = sum(r["seconds"] for r in rows)
    passed = sum(r["status"] == "PASS" for r in rows)
    page = f"""<!doctype html><meta charset=utf-8><title>墨卡 Windows 验收</title>
    <style>body{{font:16px/1.6 'Microsoft YaHei',sans-serif;max-width:980px;margin:5% auto;color:#20324a}}
    table{{border-collapse:collapse;width:100%}}th,td{{padding:10px;text-align:left;border-bottom:1px solid #ddd}}
    .PASS{{color:green}}b{{color:#aa2727}}small{{overflow-wrap:anywhere}}</style>
    <h1>墨卡 {esc(report["version"])} · {esc(report["mode"])} · <b class="{result}">{result}</b></h1>
    <p>{passed} / {len(rows)} 组通过 · {seconds:.1f} 秒 · {esc(report.get("run", ""))}</p>
    <small>SHA-256 {esc(report["package_sha256"])}</small>
    <table><tr><th>Anki</th><th>项目</th><th>结果</th><th>秒</th><th>详情</th></tr>"""
    for r in rows:
        stage = r["stage"]
        label = esc(TITLES.get(stage, stage))
        if "log" in r:
            label = f'<a href="{esc(r["log"])}">{label}</a>'
        page += f'<tr><td>{esc(r["version"])}</td><td>{label}</td><td><b class="{esc(r["status"])}">{esc(r["status"])}</b></td><td>{r["seconds"]}</td><td>{esc(r["detail"])}</td></tr>'
    return (
        page
        + "</table><p>点击项目查看日志。仅完整 release 全绿可作为 Windows 自动化验收记录。未覆盖实体设备、局域网和 AnkiWeb。</p>"
    )


def environment(version, log):
    env = (ROOT / ".envs") / ("env-" + version)
    exe = env / "Scripts/python.exe"
    deps = [
        "anki==" + version,
        "aqt==" + version,
        "PyQt6==6.12.2",
        "PyQt6-WebEngine==6.140.1",
    ]
    marker = env / "inkcards-ready.txt"
    fresh = not exe.exists()
    if fresh:
        subprocess.run(
            ["uv", "venv", "--python", "3.13", str(env)],
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=180,
        )
    if fresh or not marker.exists() or marker.read_text() != " ".join(deps):
        subprocess.run(
            ["uv", "pip", "install", "--python", str(exe), *deps],
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=600,
        )
        marker.write_text(" ".join(deps))
    return exe


def execute(version, stage, folder):
    name = f"{version}-{stage}.log"
    row = {
        "version": version,
        "stage": stage,
        "log": name,
        "status": "ERROR",
        "detail": "",
    }
    start = time.monotonic()
    try:
        with (
            (folder / name).open("w", encoding="utf8") as log,
            tempfile.TemporaryDirectory(prefix="InkQA-") as tmp,
        ):
            exe = environment(version, log)
            with zipfile.ZipFile(ROOT / "candidate.ankiaddon") as z:
                z.extractall(Path(tmp) / "addons21/inkcards_anki_bridge")
            args = [
                str(exe),
                "-I",
                "-B",
                "-u",
                "-X",
                "utf8",
                str(ROOT / "worker.py"),
                version,
                stage,
                tmp,
            ]
            with subprocess.Popen(
                args, cwd=tmp, stdout=log, stderr=subprocess.STDOUT
            ) as proc:
                try:
                    code = proc.wait(
                        timeout={"scale": 900, "crash": 420, "desktop": 110}.get(
                            stage, 240
                        )
                    )
                except BaseException:
                    subprocess.run(
                        ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                        check=True,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                    )
                    raise
            marker = Path(tmp) / "result.txt"
            if code or not marker.exists():
                row.update(status="FAIL", detail=f"进程退出 {code}，未完成验收")
            else:
                row.update(status="PASS", detail=marker.read_text("utf8"))
    except subprocess.TimeoutExpired:
        row.update(status="TIMEOUT", detail="超时，请检查日志")
    except Exception as exc:  # noqa: BLE001 - 将异常计入失败报告
        row["detail"] = str(exc)
    row["seconds"] = round(time.monotonic() - start, 2)
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["quick", "release", "retry"])
    parser.add_argument("--only", choices=TITLES)
    parser.add_argument("--anki", choices=VERSIONS)
    parser.add_argument("--no-pause", action="store_true")
    a = parser.parse_args()
    reports = ROOT / "reports"
    folder = reports / (time.strftime("%Y%m%d-%H%M%S") + "-" + str(os.getpid()))
    folder.mkdir(parents=True)
    latest = reports / "latest.json"
    mode = "targeted" if a.only or a.anki else a.mode
    results = []
    report = {
        "mode": mode,
        "version": "?",
        "package_sha256": "",
        "results": results,
        "system": platform.platform(),
        "run": folder.name,
    }
    try:
        if (
            sys.platform != "win32"
            or platform.machine().upper() != "AMD64"
            or sys.maxsize <= 2**32
        ):
            raise ValueError("需要 Windows x64")
        meta = verify(ROOT)
        sha = meta["files"]["candidate.ankiaddon"]
        report.update(
            version=meta["version"],
            package_sha256=sha,
            kit=digest((ROOT / "kit.json").read_bytes()),
        )
        if a.mode == "retry":
            if not latest.exists():
                print("尚无可复测的记录，请先执行 quick 或 release。")
                return 2
            previous = json.loads(latest.read_text("utf8"))
            if previous["kit"] != report["kit"]:
                raise ValueError("工具包已变更")
            jobs = retry_plan(previous, sha)
        else:
            jobs = plan(a.mode)
        jobs = [
            (v, s)
            for v, s in jobs
            if (not a.only or a.only == s) and (not a.anki or a.anki == v)
        ]
        if not jobs:
            print("没有匹配的测试或没有失败项目，保留原报告。")
            return 2
        for v, s in jobs:
            print(v, s, flush=True)
            row = execute(v, s, folder)
            results.append(row)
            print(row["status"], row["seconds"], row["detail"], flush=True)
    except Exception as exc:  # noqa: BLE001 - 将异常计入失败报告
        results.append(
            {
                "version": "-",
                "stage": "预检",
                "status": "ERROR",
                "detail": str(exc),
                "seconds": 0,
            }
        )
        print("ERROR", exc)
    data = json.dumps(report, ensure_ascii=False, indent=2)
    (folder / "report.json").write_text(data, "utf8")
    page = folder / "report.html"
    page.write_text(html_report(report), "utf8")
    if results[0]["stage"] != "预检":
        latest.write_text(data, "utf8")
    print(page)
    if not a.no_pause and sys.platform == "win32":
        os.startfile(page)
    return 0 if success(results) else 1


if __name__ == "__main__":
    sys.exit(main())
