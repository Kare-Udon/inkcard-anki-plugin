"""从原生卡库到 HTTP 和同步面板，全程仅使用合成牌组与临时目录。"""

import errno
import json
from types import SimpleNamespace
from unittest.mock import Mock, PropertyMock, patch

import pytest
from inkcards_anki_bridge.anki.adapter_260801 import DEFAULT_MAX_SCOPE_CARD_IDS
from inkcards_anki_bridge.anki.operations import (
    OperationContext,
    OperationState,
    QueryOpAdapter,
)
from inkcards_anki_bridge.anki.preparation import source_signature
from inkcards_anki_bridge.anki.snapshot_jobs import (
    SnapshotJobError,
    SnapshotJobManager,
    SnapshotJobState,
)
from inkcards_anki_bridge.device.codec import error_envelope
from inkcards_anki_bridge.error_catalog import describe, lookup
from inkcards_anki_bridge.logging_control import AddonLogger
from inkcards_anki_bridge.plugin import register_in_anki, start_in_anki
from inkcards_anki_bridge.services.snapshot_files import ArtifactError
from inkcards_anki_bridge.services.snapshots import SnapshotError
from inkcards_anki_bridge.ui.presenter import (
    DeviceItem,
    InkCardsPresenter,
    build_sync_overview,
)
from tests.test_audio_policy import add_card
from tests.test_lifecycle import FakeGuiHooks
from tests.test_plugin_snapshot_jobs import FakeQueryOp, fake_aqt
from tests.test_preparation import args
from tests.test_pull_refresh_runtime import FakeServer
from tests.test_snapshot_jobs import FakeHost

from tests import test_audio_policy, test_preparation

native = test_audio_policy.native
scene = test_preparation.scene

PAIRED = [DeviceItem("s", "阅读器", "bound", "已配对", "", "")]


def export(col, adapter, excluded=()):
    host = FakeHost()

    def context():
        return OperationContext("audio-lab", 1, "audio-epoch")

    published = []
    manager = SnapshotJobManager(
        operation_adapter=QueryOpAdapter(host, context),
        exporter=adapter,
        context_provider=context,
        publish=lambda snapshot, **kw: published.append(snapshot),
    )
    job = manager.request_snapshot(excluded_deck_ids=excluded)
    host.pending.pop(0)(col)
    return job, published


def test_fsrs_off_empty_and_one_card_then_recover(native):
    col, adapter, model = native
    col.set_config("fsrs", False)
    assert source_signature(col, ()).fsrs_issue == "fsrs_disabled"
    # 沿用空范围的同步语义，即使没有卡也要主动提醒。
    job, published = export(col, adapter)
    assert job.state is SnapshotJobState.PUBLISHED and not published[0].cards
    add_card(col, model, "secret-front", "secret-back")
    with patch.object(
        adapter,
        "_card_snapshot",
        side_effect=AssertionError("未通过检查时不应渲染卡面"),
    ):
        job, published = export(col, adapter)
    assert job.state is SnapshotJobState.FAILED and not published
    assert job.error.code == "snapshot_content_unsupported"
    assert job.error.reason == "fsrs_disabled"
    assert "secret" not in str(job.error)
    empty, published = export(col, adapter, excluded=["1"])
    assert empty.state is SnapshotJobState.PUBLISHED and not published[0].cards
    col.set_config("fsrs", True)
    assert source_signature(col, ()).fsrs_issue is None
    job, published = export(col, adapter)
    assert job.state is SnapshotJobState.PUBLISHED and len(published[0].cards) == 1


@pytest.mark.parametrize("unreadable", [None, 1, "false"])
def test_cannot_read_fsrs_is_not_off(native, unreadable):
    col, adapter, model = native
    add_card(col, model, "Q", "A")
    with patch.object(
        col.decks, "get_deck_configs_for_update", return_value={"fsrs": unreadable}
    ):
        assert source_signature(col, ()).fsrs_issue == "fsrs_status_unavailable"
        job, _ = export(col, adapter)
        assert job.error.reason == "fsrs_status_unavailable"


def test_specific_content_reason_and_priority(native):
    col, adapter, model = native
    add_card(col, model, '<video src="private.mp4"></video>', "A")
    job, _ = export(col, adapter)
    assert job.error.reason in {"media_only", "media_reference"}
    col.set_config("fsrs", False)
    add_card(col, model, "Q", "A")
    job, _ = export(col, adapter)
    assert job.error.reason == "fsrs_disabled"


def test_fsrs_notification_before_pairing_not_repeated_or_stale(tmp_path):
    host = fake_aqt(tmp_path / "profile")
    host.mw.state = "deckBrowser"
    timer = Mock()
    FakeQueryOp.created.clear()
    with (
        patch("inkcards_anki_bridge.runtime.DeviceServer", FakeServer),
        patch("aqt.qt.QObject", SimpleNamespace),
        patch("aqt.qt.QTimer", return_value=timer),
        patch("aqt.utils.tooltip") as tooltip,
    ):
        runtime = start_in_anki(
            aqt_module=host, user_files_root=tmp_path / "user_files"
        )
        try:
            tick = timer.timeout.connect.call_args.args[0]
            with (
                patch.object(runtime._preparation, "tick"),
                patch.object(
                    type(runtime._preparation), "fsrs_issue", new_callable=PropertyMock
                ) as issue,
            ):
                issue.return_value = "fsrs_disabled"
                tick()
                tick()
                tooltip.assert_called_once()
                assert (
                    "F01" in tooltip.call_args.args[0]
                    and "FSRS" in tooltip.call_args.args[0]
                )
                issue.return_value = None
                tick()
                issue.return_value = "fsrs_disabled"
                tick()
                assert tooltip.call_count == 2
        finally:
            runtime.stop()


def test_detail_survives_background_refresh_and_legacy_route(scene, native):
    runtime, scanner, prepare, jobs = scene
    col, _, _ = native
    col.set_config("fsrs", False)
    prepare.tick()
    scanner.finish(source_signature(col, ()))
    overview = build_sync_overview(runtime.status(), [], devices_loaded=True)
    assert "F01" in overview.detail and "开启 FSRS" in overview.detail
    jobs[-1].state = SnapshotJobState.FAILED
    jobs[-1].error = SnapshotJobError(
        "snapshot_content_unsupported", "secret-token", reason="fsrs_disabled"
    )
    prepare.tick()
    auth = {"Authorization": "Bearer token-a"}
    handshake = runtime.router.dispatch(
        "POST",
        "/v2/handshake",
        auth,
        b'{"device_id":"device-a","session_id":"session-a","protocol":"x4-2"}',
    )
    assert json.loads(handshake.body)["capabilities"]["error_details_v1"]
    for headers in (auth, {**auth, "X-InkCards-Error-Details": "1"}):
        response = runtime.router.dispatch(
            "POST", "/v2/pull/refresh", headers, json.dumps(args(runtime)).encode()
        )
        assert response.status == 409
        expected = error_envelope("snapshot_content_unsupported")
        if headers != auth:
            expected["error"]["reason"] = "fsrs_disabled"
        assert json.loads(response.body) == expected
        view = build_sync_overview(runtime.status(), PAIRED, devices_loaded=True)
        assert "F01" in view.detail and "secret" not in view.detail
        assert "F01" in view.recent_detail and "409" in view.recent_detail
        assert "snapshot_content_unsupported / fsrs_disabled" in view.support_text
        assert "FSRS" not in view.recent_detail  # 窄侧栏只留简短的记录，长建议放主栏。
    col.set_config("fsrs", True)
    prepare.invalidate()
    prepare.tick()
    scanner.finish(source_signature(col, ()))
    assert prepare.fsrs_issue is None
    assert (
        "F01"
        not in build_sync_overview(runtime.status(), PAIRED, devices_loaded=True).detail
    )
    # 设备重新开始拉取后，不再复制上次失败，也不能把领取快照当作提交完成。
    assert runtime.refresh_pull(**args(runtime))[0] == 202
    current = build_sync_overview(runtime.status(), PAIRED, devices_loaded=True)
    assert not current.support_text and not current.recent_detail
    assert runtime.status()["sync"]["state"] == "active"


def test_ready_does_not_hide_failed_transfer():
    status = {
        "running": True,
        "preparation": {"state": "ready"},
        "sync": {
            "state": "failed",
            "stage": "failed",
            "request_path": "/v2/artifacts/commit",
            "http_status": 409,
            "error": {"code": "artifact_files_incomplete", "message": "secret"},
        },
    }
    overview = build_sync_overview(status, PAIRED, devices_loaded=True)
    assert "未完成" in overview.headline
    assert "409" in overview.detail and "提交" in overview.detail
    assert "secret" not in overview.detail


def test_unknown_and_untrusted_detail_stays_private():
    for reason in ("private_file", "fsrs_disabled<script>", ["fsrs_disabled"]):
        status = {
            "running": True,
            "sync": {
                "state": "failed",
                "error": {
                    "code": "snapshot_content_unsupported",
                    "message": "secret",
                    "reason": reason,
                },
            },
        }
        detail = build_sync_overview(status, PAIRED, devices_loaded=True).detail
        assert all(
            word not in detail for word in ("secret", "private", "F01", "<script>")
        )
        assert "C01" in detail


def test_capacity_matches_current_build_and_actions_differ():
    text = describe("scope_too_large")
    assert f"{DEFAULT_MAX_SCOPE_CARD_IDS:,}" in text and "D01" in text
    assert "D02" in describe("source_scan_too_large")
    assert lookup("catalog_too_large").ref == "D08"


def test_preflight_and_export_share_fsrs_settings(native):
    col, adapter, model = native
    add_card(col, model, "Q", "A")
    col.set_config("fsrs", False)
    assert adapter.device_preset_restrictions(col, ["1"])[0] == "fsrs_disabled"
    col.set_config("fsrs", True)
    col.fsrs_short_term_with_steps_enabled = True
    assert (
        source_signature(col, ()).fsrs_issue
        == "fsrs_short_term_with_steps_device_unsupported"
    )
    assert (
        lookup("snapshot_content_unsupported", export(col, adapter)[0].error.reason).ref
        == "F03"
    )
    col.fsrs_short_term_with_steps_enabled = False
    config = col.decks.get_config(1)
    for field, ref in (("new", "F04"), ("lapse", "F05")):
        original = config[field]["delays"]
        config[field]["delays"] = []
        col.decks.update_config(config)
        blocked = adapter.device_preset_restrictions(col, ["1"])
        assert lookup(blocked[0]).ref == ref
        job, published = export(col, adapter)
        assert not published and lookup(job.error.code, job.error.reason).ref == ref
        config[field]["delays"] = original
        col.decks.update_config(config)


def test_no_stale_hint_or_export_if_profile_edited_during_scan(scene, native):
    _, scanner, prepare, jobs = scene
    col, _, _ = native
    col.set_config("fsrs", False)
    prepare.tick()
    old = source_signature(col, ())
    col.set_config("fsrs", True)
    prepare.invalidate()
    scanner.finish(old)
    assert prepare.fsrs_issue is None and not jobs
    prepare.tick()
    scanner.finish(source_signature(col, ()))
    assert len(jobs) == 1 and prepare.fsrs_issue is None


def test_snapshot_details_are_bounded_and_do_not_leave_the_panel(scene):
    runtime, scanner, prepare, jobs = scene
    prepare.tick()
    scanner.finish("bad")
    jobs[-1].state = SnapshotJobState.FAILED
    jobs[-1].error = SnapshotJobError(
        "snapshot_content_unsupported",
        "secret card front",
        reason="empty_question",
        decks=("private deck",),
    )
    prepare.tick()
    overview = build_sync_overview(runtime.status(), PAIRED, devices_loaded=True)
    assert "private deck" in overview.detail and "C04" in overview.detail
    assert "C04" in overview.support_text and "准备卡片" in overview.support_text
    assert "secret" not in overview.detail and "private" not in overview.support_text
    response = runtime.router.dispatch(
        "POST",
        "/v2/pull/refresh",
        {"Authorization": "Bearer token-a", "x-inkcards-error-details": "1"},
        json.dumps(args(runtime)).encode(),
    )
    assert response.status == 409
    assert (
        "private" not in response.body.decode()
        and "secret" not in response.body.decode()
    )
    view = build_sync_overview(runtime.status(), PAIRED, devices_loaded=True)
    assert "409" in view.support_text and "C04" in view.support_text
    assert "private" not in view.support_text and "secret" not in view.support_text
    events = runtime.logging_core.path.read_text()
    assert "C04" in events and "empty_question" in events
    assert "secret" not in events and "private" not in events


@pytest.mark.parametrize(
    ("error", "ref"),
    [
        (OSError(errno.EADDRINUSE, "secret path"), "V05"),
        (OSError(errno.ENOSPC, "private deck"), "B09"),
        (PermissionError("private profile"), "B10"),
        (RuntimeError("secret token"), "V06"),
    ],
)
def test_startup_failure_visible_and_logged_without_raw_exception(tmp_path, error, ref):
    host = fake_aqt(tmp_path / "profile")
    hooks = host.gui_hooks = FakeGuiHooks()
    logger = AddonLogger(tmp_path / "logs")
    with (
        patch("inkcards_anki_bridge.plugin.start_in_anki", side_effect=error),
        patch("aqt.utils.tooltip") as tooltip,
        patch("inkcards_anki_bridge.ui.integration.register_tools_action") as register,
    ):
        controller = register_in_anki(
            aqt_module=host,
            user_files_root=tmp_path / "profiles",
            logging_core=logger,
        )
        try:
            hooks.profile_did_open.emit()
            assert controller.runtime is None
            tooltip.assert_called_once()
            text = tooltip.call_args.args[0]
            assert ref in text and "secret" not in text and "private" not in text
            providers = register.call_args.kwargs
            panel = InkCardsPresenter(
                providers["runtime_provider"],
                startup_error_provider=providers["startup_error_provider"],
            )
            overview = panel.refresh().sync_overview
            assert ref in overview.detail and ref in overview.support_text
            assert (
                "启动" in overview.support_text
                and "private" not in overview.support_text
            )
            assert "secret" not in overview.detail
            hooks.profile_will_close.emit()
            assert controller.startup_error is None
            assert ref not in panel.refresh_status().sync_overview.support_text
            report = logger.path.read_text()
            assert ref in report and "secret" not in report and "private" not in report
        finally:
            controller.shutdown()


def test_detail_only_for_matching_code_and_budget(scene):
    runtime, *_ = scene
    router = runtime.router
    original = "snapshot_content_unsupported"
    for code, reason in (
        (original, "timeout"),
        (original, ["fsrs_disabled"]),
        ("snapshot_prepare_failed", "fsrs_disabled"),
        ("invalid_request", "fsrs_disabled"),
    ):
        response = router._error(code, 409, reason=reason)
        assert json.loads(response.body) == error_envelope(code)
    before = router._error(original, 409)
    from dataclasses import replace

    router.limits = replace(router.limits, max_response_bytes=len(before.body))
    after = router._error(original, 409, reason="fsrs_disabled")
    assert after.status == 409 and after.body == before.body


def test_ready_does_not_hide_writeback_gate_or_pairing_error():
    for code in ("pull_gate_blocked", "session_mismatch"):
        raw = {
            "running": True,
            "preparation": {"state": "ready"},
            "sync": {
                "state": "failed",
                "stage": "failed",
                "request_path": "/v2/pull/refresh",
                "http_status": 409,
                "error": {"code": code},
            },
        }
        overview = build_sync_overview(raw, PAIRED, devices_loaded=True)
        assert lookup(code).ref in overview.detail and "409" in overview.detail


@pytest.mark.parametrize("stage", ["preparing", "prepared", "downloading", "committed"])
def test_empty_export_does_not_hide_the_missing_prerequisite(stage):
    raw = {
        "running": True,
        "preparation": {"state": "ready"},
        "fsrs_issue": "fsrs_disabled",
        "sync": {
            "state": "completed" if stage == "committed" else "active",
            "stage": stage,
        },
    }
    view = build_sync_overview(raw, PAIRED, devices_loaded=True)
    assert "F01" in view.detail and "F01" in view.support_text
    assert view.recent_text == ("同步完成" if stage == "committed" else "同步进行中")


@pytest.mark.parametrize(
    ("reason", "ref"),
    [
        ("mixed_fsrs_params", "F10"),
        ("mixed_desired_retention", "F11"),
        ("mixed_learning_steps", "F12"),
        ("mixed_relearning_steps", "F13"),
        ("mixed_max_interval_days", "F14"),
    ],
)
def test_mixed_preset_reasons_survive_pack_and_legacy_sync(scene, reason, ref):
    runtime, _, prepare, _ = scene
    code = "scheduler_mixed_preset_unsupported"
    prepare._failed(
        ArtifactError(
            code, status=409, reason=reason, decks=("private alpha", "private beta")
        ),
        "snapshot_pack_failed",
    )
    data = json.dumps(args(runtime)).encode()
    for wants_details in (True, False):
        headers = {"Authorization": "Bearer token-a"}
        if wants_details:
            headers["X-InkCards-Error-Details"] = "1"
        response = runtime.router.dispatch("POST", "/v2/pull/refresh", headers, data)
        body = json.loads(response.body)["error"]
        assert response.status == 409 and body["code"] == code
        assert body.get("reason") == (reason if wants_details else None)
        view = build_sync_overview(runtime.status(), PAIRED, devices_loaded=True)
        assert ref in view.detail and ref in view.support_text
        assert "private alpha" in view.detail and "private beta" in view.detail
        assert "private" not in view.support_text and b"private" not in response.body
    assert "private" not in runtime.logging_core.path.read_text(encoding="utf-8")


def test_current_problem_does_not_borrow_previous_request_status():
    sync = {
        "state": "failed",
        "request_path": "/v2/pull/refresh",
        "http_status": 409,
        "error": {
            "code": "scheduler_mixed_preset_unsupported",
            "reason": "mixed_learning_steps",
        },
    }
    data = {"running": True, "sync": sync, "preparation": {"state": "ready"}}
    fixed = build_sync_overview(data, PAIRED, devices_loaded=True)
    assert "已准备好" in fixed.headline and "F12" not in fixed.detail
    assert "409" in fixed.recent_detail and "F12" in fixed.recent_detail
    data["fsrs_issue"] = "fsrs_disabled"
    current = build_sync_overview(data, PAIRED, devices_loaded=True)
    assert "F01" in current.detail and "F12" in current.recent_detail
    assert "409" not in current.detail and "409" not in current.support_text
    data.pop("fsrs_issue")
    data["preparation"] = {
        "state": "failed",
        "error": {**sync["error"], "reason": "mixed_desired_retention"},
    }
    changed = build_sync_overview(data, PAIRED, devices_loaded=True)
    assert "F11" in changed.detail and "F11" in changed.support_text
    assert "409" not in changed.detail and "409" not in changed.support_text
    assert "409" in changed.recent_detail and "F12" in changed.recent_detail


def test_failed_source_scan_after_edit_cannot_replace_newer_state(scene):
    runtime, scanner, prepare, _ = scene
    prepare.tick()
    runtime.note_external_collection_change()
    scanner.complete(
        SimpleNamespace(
            state=OperationState.STALE_RESULT_DROPPED, error=OSError("private")
        )
    )
    assert prepare.status()["state"] != "failed"


@pytest.mark.parametrize(
    ("state", "reason", "ref"),
    [
        ("blocked", "private_deck_or_token", "A06"),
        ("blocked", "snapshot_clock_config_conflict", "A13"),
        ("unknown", "private_deck_or_token", "A04"),
    ],
)
def test_recovery_only_shows_registered_reasons(state, reason, ref):
    job = SimpleNamespace(
        job_id="recovery",
        state=state,
        to_dict=Mock(return_value={"reason": reason, "message": "private response"}),
    )
    runtime = SimpleNamespace(
        request_approved_adopted_recovery=Mock(return_value=job),
        status=lambda: {"state": "running", "running": True},
    )
    presenter = InkCardsPresenter(lambda: runtime)
    presenter.request_approved_recovery()
    message = presenter.poll().recovery_message
    assert ref in message and "private" not in message
    assert job.to_dict.call_count == 1


def test_device_and_policy_failures_show_operation_specific_help():
    runtime = SimpleNamespace(
        status=lambda: {"running": True},
        add_device=Mock(side_effect=RuntimeError("private")),
        get_sync_policy=Mock(return_value={"excluded_deck_ids": [123], "revision": 1}),
    )
    presenter = InkCardsPresenter(lambda: runtime)
    presenter.add_device("阅读器")
    assert "P16" in presenter.view().error_message
    assert "B06" in presenter.refresh_sync_policy().sync_policy_error


def test_explicit_recheck_after_edit_does_not_repeat_obsolete_error(scene):
    runtime, scanner, prepare, jobs = scene
    prepare.tick()
    scanner.finish("before")
    jobs[-1].state = SnapshotJobState.FAILED
    jobs[-1].error = SnapshotJobError(
        "snapshot_content_unsupported",
        "not for wire",
        reason="fsrs_empty_learning_steps_device_unsupported",
    )
    prepare.tick()
    assert (
        prepare.status()["error"]["reason"]
        == "fsrs_empty_learning_steps_device_unsupported"
    )
    runtime.recheck_collection_source()
    status, _ = runtime.refresh_pull(**args(runtime))
    assert status == 202
    prepare.tick()
    scanner.finish("after")
    assert len(jobs) == 2
    assert runtime.collection_generation == 1
    assert "error" not in prepare.status()


def test_copy_only_registered_failure_and_local_versions(monkeypatch):
    monkeypatch.setattr("sys.platform", "win32")
    error = {
        "code": "snapshot_content_unsupported",
        "reason": "empty_question",
        "message": "private",
        "decks": ["private Deck"],
        "device_id": "private id",
    }
    capabilities = {"native_version": "26.9.3", "native_build": "private build"}
    sync = {
        "state": "failed",
        "error": error,
        "request_path": "/v2/pull/refresh",
        "http_status": 409,
        "device_version": "private",
    }
    raw = {
        "running": True,
        "compact_application_capability": capabilities,
        "sync": sync,
    }
    feedback = build_sync_overview(raw, PAIRED, devices_loaded=True).support_text
    assert "Windows" in feedback and "Anki 26.9.3" in feedback
    assert "snapshot_content_unsupported / empty_question" in feedback
    assert "准备卡片" in feedback and "409" in feedback and "private" not in feedback
    capabilities["native_version"] = "26.9.3\\nprivate"
    sync["request_path"] = "private"
    error.update(code="snapshot_prepare_failed", reason="fsrs_disabled")
    feedback = build_sync_overview(raw, PAIRED, devices_loaded=True).support_text
    assert "snapshot_prepare_failed" in feedback and "fsrs_disabled" not in feedback
    assert "26.9.3" not in feedback and "private" not in feedback
    for unregistered in ("private", ["private"], None):
        error["code"] = unregistered
        feedback = build_sync_overview(raw, PAIRED, devices_loaded=True).support_text
        assert (
            "X00" in feedback
            and "private" not in feedback
            and "fsrs_disabled" not in feedback
        )


def test_error_details_header_only_on_refresh(scene, monkeypatch):
    runtime, *_ = scene
    router = runtime.router
    code = "snapshot_content_unsupported"

    def fail(headers, body):
        raise SnapshotError(code, status=409, reason="fsrs_disabled")

    monkeypatch.setitem(router.route_table, ("POST", "/v2/pull/open"), fail)
    response = router.dispatch(
        "POST", "/v2/pull/open", {"X-InkCards-Error-Details": "1"}, b"{}"
    )
    assert response.status == 409
    assert json.loads(response.body) == error_envelope(code)


def test_catalog_failure_survives_status_poll_and_retries():
    from tests.test_ui_presenter import FakeRuntime

    runtime = FakeRuntime()
    presenter = InkCardsPresenter(lambda: runtime)
    presenter.refresh()
    job = runtime.catalog_jobs[-1]
    job.state = "failed"
    job.error = RuntimeError("private")
    presenter.poll()
    presenter.refresh_status()
    view = presenter.refresh_devices()
    assert "D07" in view.catalog_error
    assert (
        "D07" in view.sync_overview.support_text
        and "private" not in view.sync_overview.support_text
    )
    assert "目录" in view.sync_overview.detail
    presenter.request_catalog()
    runtime.catalog_jobs[-1].state = "published"
    fixed = presenter.poll()
    assert (
        not fixed.catalog_error and not fixed.sync_overview.support_text and fixed.decks
    )
    runtime.raw_status["sync"] = {"stage": "prepared", "state": "active"}
    runtime.devices = [{"slot_id": "slot-a", "name": "X4", "status": "bound"}]
    presenter.refresh_status()
    presenter.refresh_devices()
    runtime.request_deck_catalog = Mock(side_effect=PermissionError("private"))
    presenter.request_catalog()
    assert "B10" in presenter.view().catalog_error
    assert "B10" in presenter.view().sync_overview.support_text
    assert "正在同步" in presenter.view().sync_overview.headline


def test_device_query_failure_cannot_mean_unpaired():
    from tests.test_ui_presenter import FakeRuntime

    runtime = FakeRuntime()
    runtime.list_devices = Mock(side_effect=RuntimeError("private"))
    panel = InkCardsPresenter(lambda: runtime)
    view = panel.refresh()
    assert not view.devices_loaded and "P19" in view.sync_overview.detail
    assert (
        "P19" in view.sync_overview.support_text
        and "private" not in view.sync_overview.support_text
    )
    runtime.list_devices.side_effect = None
    runtime.list_devices.return_value = []
    after = panel.refresh_devices()
    assert after.devices_loaded and "尚未配对" in after.sync_overview.headline
    assert not after.sync_overview.support_text


@pytest.mark.parametrize(
    "qt_id,expected",
    [
        (b"Asia/Shanghai", "Asia/Shanghai"),
        (b"Asia/Singapore", "Asia/Singapore"),
        (b"", None),
    ],
)
def test_windows_timezone_from_qt_without_unix_files(qt_id, expected):
    from inkcards_anki_bridge.anki import application_context

    with (
        patch("sys.platform", "win32"),
        patch.dict("os.environ", {}, clear=True),
        patch("PyQt6.QtCore.QTimeZone.systemTimeZoneId", return_value=qt_id),
        patch.object(application_context.Path, "resolve", side_effect=AssertionError),
    ):
        zone, source = application_context._timezone_identity()
    assert zone == expected
    assert "Windows" in source


@pytest.mark.parametrize(
    "reason,ref",
    [
        ("snapshot_timezone_missing", "K13"),
        ("snapshot_timezone_unsupported", "K14"),
        ("collection_operation_failed_after_start", "A04"),
    ],
)
def test_saved_review_writeback_failure_is_visible_after_transfer(reason, ref):
    raw = {
        "running": True,
        "sync": {"state": "completed", "stage": "committed"},
        "preparation": {"state": "ready"},
        "writeback_issue": reason,
    }
    view = build_sync_overview(raw, PAIRED, devices_loaded=True)
    assert "写回" in view.headline and ref in view.detail
    assert reason in view.support_text and "写回" in view.support_text
    assert "HTTP" not in view.support_text
    raw.pop("writeback_issue")
    assert not build_sync_overview(raw, PAIRED, devices_loaded=True).support_text


def test_timezone_scan_prevents_reuse_and_warns_before_study(native):
    col, _, _ = native
    col.set_config("fsrs", True)
    with patch(
        "inkcards_anki_bridge.anki.application_context._timezone_identity"
    ) as read:
        read.return_value = (None, "unavailable")
        absent = source_signature(col, ())
        read.return_value = ("Asia/Singapore", "Qt")
        different = source_signature(col, ())
        read.return_value = ("Asia/Shanghai", "Qt")
        repaired = source_signature(col, ())
    assert len({absent.signature, different.signature, repaired.signature}) == 3
    assert repaired.timezone_issue is None
    for source, ref in ((absent, "K15"), (different, "K16")):
        raw = {
            "running": True,
            "sync": {"state": "completed"},
            "timezone_issue": source.timezone_issue,
        }
        view = build_sync_overview(raw, PAIRED, devices_loaded=True)
        assert ref in view.detail and "时区" in view.headline
        assert "HTTP" not in view.support_text and ref in view.support_text
        raw["fsrs_issue"] = "fsrs_disabled"
        assert "F01" in build_sync_overview(raw, PAIRED, devices_loaded=True).detail
