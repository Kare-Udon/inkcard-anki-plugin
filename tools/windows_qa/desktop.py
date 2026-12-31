"""在独立的 Anki 桌面进程中配对，验证 HTTP 传输和实际复习记录。"""

import json
import os
import secrets
import sys
import threading
import time
import traceback
import uuid
from pathlib import Path


def start(base, addon, version, transfer):
    key = "inkcards-qa-" + uuid.uuid4().hex
    os.environ.update(
        ANKI_SINGLE_INSTANCE_KEY=key,
        QT_QPA_PLATFORM="offscreen",
        ANKI_SOFTWAREOPENGL="1",
        QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu",
    )
    settings = {
        "device_server": {"host": "127.0.0.1", "port": 0},
        "logging": {"level": "warn", "console": False},
    }
    (addon / "meta.json").write_text(json.dumps({"config": settings}), "utf8")
    import anki.lang
    import aqt
    import aqt.update
    import requests
    from aqt.operations import CollectionOp
    from aqt.profiles import ProfileManager
    from aqt.qt import QApplication, QTimer

    assert aqt.AnkiApp.KEY == key
    anki.lang.set_lang("en_US")
    pm = ProfileManager(base)
    pm.setupMeta()
    pm.create("InkCardsTest")
    pm.setLang("en_US")
    pm.load("InkCardsTest")
    pm.meta["updates"] = False
    pm.set_check_for_addon_updates(False)
    pm.save()
    pm.db.close()
    aqt.update.check_for_update = lambda *args: None
    sys.argv = [sys.argv[0], "-b", str(base), "-p", "InkCardsTest"]
    passed = []

    def ready():
        try:
            import inkcards_anki_bridge as plugin

            mw = aqt.mw
            rt = plugin._controller.runtime
            assert (
                mw.state == "deckBrowser"
                and Path(plugin.__file__).resolve().parent == addon.resolve()
            )
            assert Path(mw.pm.profileFolder()).resolve().parent == base.resolve()
            assert QApplication.platformName() == "offscreen"
            host, port = rt.server_address
            assert host == "127.0.0.1" and port not in (0, 8766)
            scope = rt.default_sync_scope_id()
            code = rt.issue_pairing_code()
            threading.Thread(
                target=work, args=(mw, port, scope, code), daemon=True
            ).start()
        except Exception:  # noqa: BLE001 - 记录回调错误并关闭临时桌面
            traceback.print_exc()
            aqt.mw.close()

    def work(mw, port, scope, code):
        try:
            client = requests.Session()
            client.trust_env = False
            client.headers.update(
                {"X-InkCards-Version": "0.4.0", "X-InkCards-Error-Details": "1"}
            )

            def post(path, body):
                r = client.post(
                    f"http://127.0.0.1:{port}" + path,
                    json=dict(device_id="synthetic-win", **body),
                    timeout=12,
                )
                value = r.content if path.endswith("/batch") else r.json()
                if r.status_code != 202:
                    print(
                        path,
                        r.status_code,
                        value.get("error") if isinstance(value, dict) else "",
                    )
                return r.status_code, value

            token = secrets.token_hex(32)
            pair = {"pairing_id": str(uuid.uuid4())}
            assert post("/v2/pair", dict(pair, code=code, token=token))[0] == 200
            client.headers.update(Authorization="Bearer " + token)
            assert post("/v2/pair/confirm", pair)[0] == 200
            for phase in ("empty", "basic", "enabled"):
                print(phase)
                done = threading.Event()

                def edit(col, phase=phase):
                    if phase == "basic":
                        note = col.new_note(col.models.by_name("Basic"))
                        note.fields = ["问题", "答案"]
                        return col.add_note(note, 1)
                    return col.set_config("fsrs", phase == "enabled")

                def change(done=done, edit=edit):
                    CollectionOp(parent=mw, op=edit).success(
                        lambda _: QTimer.singleShot(400, done.set)
                    ).run_in_background()

                mw.taskman.run_on_main(change)
                assert done.wait(12)
                session = {"session_id": str(uuid.uuid4())}
                assert post("/v2/handshake", dict(session, protocol="x4-2"))[0] == 200
                body = dict(session, scope_id=scope)
                for _ in range(100):
                    status, obj = post("/v2/pull/refresh", body)
                    if status != 202:
                        break
                    body.update(refresh_token=obj["refresh_token"])
                    time.sleep(0.2)
                if phase == "basic":
                    assert (
                        status == 409
                        and obj["error"]["code"] == "snapshot_content_unsupported"
                        and obj["error"]["reason"] == "fsrs_disabled"
                    )
                else:
                    assert status == 200 and obj["state"] == "ready"
            snapshot = obj["snapshot_id"]
            transfer(post, session, scope, snapshot, 1)
            if version == "26.8.1":
                passed.append("只读同步")
                return
            payload = dict(
                session,
                protocol="x4-3",
                snapshot_id=snapshot,
                base_sequence=1,
                events=[[1, 3, int(time.time() * 1000), 120]],
            )
            status, ack = post("/v3/reviews/compact", payload)
            assert status == 200 and ack["receipts"]
            for _ in range(60):
                time.sleep(0.25)
                status, value = post("/v2/sync/status", session)
                assert status == 200
                counts = value["compact_application"]["counts"]
                if counts.get("applied") == 1:
                    break
            assert counts.get("applied") == 1, counts
            status, again = post("/v3/reviews/compact", payload)
            assert status == 200 and again["receipts"] == ack["receipts"]
            time.sleep(0.6)
            recorded = []
            checked = threading.Event()

            def check():
                recorded.extend(mw.col.db.list("select ease from revlog"))
                checked.set()

            mw.taskman.run_on_main(check)
            assert checked.wait(8) and recorded == [3], recorded
            passed.append("配对、FSRS、下载、重复上传仅记一次")
        except Exception:  # noqa: BLE001 - 记录回调错误并关闭临时桌面
            traceback.print_exc()
        finally:
            mw.taskman.run_on_main(mw.close)

    aqt.gui_hooks.profile_did_open.append(lambda: QTimer.singleShot(2300, ready))
    aqt.run()
    assert passed, "桌面验收未完成"
    return passed[0]
