"""墨卡错误目录。短码按可采取的操作分组，原始业务码继续负责协议与恢复决策。

设备只打包短码、翻译键和原因白名单。插件也用这份目录核验用户主动发送的
设备记录。已分配的短码只能追加或保留，不能按列表位置重新编号。
"""

from __future__ import annotations

import errno
from typing import NamedTuple


class Issue(NamedTuple):
    ref: str
    key: str
    message: str


CATEGORIES = {
    "F": "FSRS 与学习步骤",
    "V": "程序版本与启动",
    "P": "配对、身份与会话",
    "N": "网络与发现",
    "W": "请求与响应格式",
    "D": "牌组、范围与容量",
    "C": "卡片内容与媒体",
    "S": "快照准备与发布",
    "T": "文件传输与校验",
    "R": "评分上传与收据",
    "A": "Anki 写回与恢复",
    "B": "电脑存储与配置",
    "L": "设备存储与评分日志",
    "K": "时钟与离线学习",
    "X": "未识别错误与诊断",
}
BY_CODE: dict[str, Issue] = {}


def _add(ref: str, key: str, message: str, codes: str) -> None:
    issue = Issue(ref, key, message)
    for code in codes.split():
        if code in BY_CODE:
            raise ValueError(f"重复错误码 {code}")
        BY_CODE[code] = issue


_add(
    "F01",
    "fsrs_disabled",
    "墨卡需要 FSRS。请在 Anki 的「牌组选项」中开启 FSRS，保存后回到牌组列表再同步。",
    "fsrs_disabled",
)
_add(
    "F02",
    "fsrs_status_unavailable",
    "无法确认 FSRS 状态。请回到牌组列表，检查 Anki 版本和 FSRS 设置后再试。",
    "fsrs_status_unavailable fsrs_disabled_or_unknown fsrs_config_unavailable "
    "fsrs_toggle_unavailable fsrs_toggle_api_unavailable fsrs_toggle_unknown",
)
_add(
    "F03",
    "fsrs_short_term",
    "墨卡不支持在已设间隔时启用 FSRS 短期排程。请保留 FSRS 主开关，核对短期排程配置。",
    "fsrs_short_term_with_steps_device_unsupported",
)
_add(
    "F04",
    "fsrs_learning_steps",
    "「初学间隔」为空。请在相关牌组的选项中设置至少一个学习步骤，再同步。",
    "fsrs_empty_learning_steps_device_unsupported",
)
_add(
    "F05",
    "fsrs_relearning_steps",
    "「重学间隔」为空。请在相关牌组的选项中设置至少一个重新学习步骤，再同步。",
    "fsrs_empty_relearning_steps_device_unsupported",
)
_add(
    "F06",
    "fsrs_parameters",
    "无法读取有效的 FSRS 参数。请检查相关预设的参数及 Anki 版本。",
    "fsrs_parameters_invalid fsrs_parameters_unavailable fsrs_params_invalid "
    "fsrs_version_mismatch fsrs_config_invalid parameters_must_have_17_19_or_21_finite_values "
    "parameters_must_be_finite",
)
_add(
    "F07",
    "fsrs_retention",
    "「期望的记忆保留率」不可用或与预设不符。请检查牌组设置和单独覆盖项。",
    "desired_retention_invalid desired_retention_unavailable "
    "deck_retention_override_unsupported desired_retention_must_be_between_0_and_1",
)
_add(
    "F08",
    "fsrs_steps",
    "请核对「初学间隔」和「重学间隔」。每一步需为 1 至 65,535 秒的整秒数。",
    "learning_steps_unavailable relearning_steps_unavailable "
    "scheduler_learning_steps_unsupported steps_missing learning_config_invalid "
    "learning_steps_must_be_nonnegative_seconds relearning_steps_must_be_nonnegative_seconds",
)
_add(
    "F09",
    "fsrs_interval",
    "最大复习间隔无效。请在牌组选项中检查「复习卡片的最大间隔（天）」。",
    "maximum_interval_invalid max_interval_days_must_be_positive_u32",
)
_add(
    "F10",
    "mixed_fsrs_params",
    "参与同步的牌组使用不同的 FSRS 参数。请在插件中选择参数相同的牌组。",
    "mixed_fsrs_params",
)
_add(
    "F11",
    "mixed_desired_retention",
    "参与同步的牌组设置了不同的「期望的记忆保留率」。请核对预设或缩小同步范围。",
    "mixed_desired_retention",
)
_add(
    "F12",
    "mixed_learning_steps",
    "参与同步的牌组「初学间隔」不同。请核对预设或缩小同步范围。",
    "mixed_learning_steps",
)
_add(
    "F13",
    "mixed_relearning_steps",
    "参与同步的牌组「重学间隔」不同。请核对预设或缩小同步范围。",
    "mixed_relearning_steps",
)
_add(
    "F14",
    "mixed_max_interval_days",
    "参与同步的牌组「复习卡片的最大间隔（天）」不同。请核对预设或缩小同步范围。",
    "mixed_max_interval_days",
)

_add(
    "V01",
    "unsupported_anki",
    "当前 Anki 版本或构建不受支持。请核对插件说明中的版本。",
    "unsupported_anki_build unsupported_anki_version invalid_anki_version "
    "anki_api_unavailable api_unavailable",
)
_add(
    "V02",
    "plugin_upgrade_required",
    "设备需要更新的电脑插件，请更新插件并重启 Anki。",
    "plugin_upgrade_required capability_unavailable",
)
_add(
    "V03",
    "unsupported_protocol",
    "协议不兼容，请核对设备墨卡和 Anki 插件版本并更新。",
    "unsupported_protocol unknown_or_incompatible_version",
)
_add(
    "V04",
    "service_unavailable",
    "InkCards 服务未运行。请打开 Anki 用户配置并检查插件是否启用。",
    "runtime_stopped profile_not_ready context_unavailable not_entered",
)
_add(
    "V05",
    "service_port",
    "插件端口暂时不可用。请完全退出 Anki，稍等后重开。若仍失败，检查端口占用或调整插件端口。",
    "bind_in_use",
)
_add(
    "V06",
    "service_start",
    "墨卡服务启动失败。请检查插件安装、监听地址和插件日志后重启 Anki。",
    "startup_failed bind_failed",
)
_add(
    "V07",
    "host_busy",
    "请退出复习页面，等 AnkiWeb 同步结束后回到牌组列表。",
    "reviewer_owns_collection host_busy collection_unavailable",
)

_add("P01", "not_paired", "请在墨卡插件中添加设备，使用新配对码连接。", "not_paired")
_add(
    "P02",
    "invalid_pairing_code",
    "请核对当前设备名额的 12 位配对码。",
    "invalid_pairing_code pairing_code pairing_code_invalid",
)
_add(
    "P03",
    "old_pairing_code",
    "旧版配对码已失效。请在电脑插件生成新版 12 位配对码。",
    "invalid_or_expired_pairing_code legacy_pairing_code pairing_code_upgrade_required "
    "pairing_code_expired",
)
_add(
    "P04",
    "invalid_pairing_address",
    "电脑地址无效。请按插件显示的电脑地址和端口填写。",
    "invalid_pairing_address invalid_address missing_url",
)
_add(
    "P05",
    "pairing_rate",
    "配对尝试过于频繁。请稍后核对配对码再试。",
    "pairing_rate_limited",
)
_add(
    "P06",
    "rebind_required",
    "此名额已绑定设备。请先在原设备名额上允许重新绑定。",
    "device_already_bound rebind_required",
)
_add(
    "P07",
    "device_identity_conflict",
    "此设备已有记录。请在电脑选择原设备并允许重新绑定。",
    "device_identity_conflict device_conflict device_mismatch",
)
_add("P08", "device_revoked", "此设备已移除，请在电脑重新添加。", "device_revoked")
_add(
    "P09",
    "pair_profile_conflict",
    "配对目标与当前资料库不符。请打开原用户配置，不要清除未交付评分。",
    "pair_profile_conflict profile_mismatch profile_id_mismatch collection_identity_mismatch",
)
_add(
    "P10",
    "pairing_in_progress",
    "此设备仍有待确认的配对，请先继续上次配对。",
    "pairing_in_progress",
)
_add(
    "P11",
    "pairing_transaction",
    "配对确认信息不一致。请检查名额与配对码，再继续配对。",
    "pairing_pending_invalid pairing_transaction_mismatch pairing_transaction_required "
    "invalid_pair_request invalid_pairing pairing_failed",
)
_add(
    "P12",
    "auth",
    "设备凭据未通过验证。请核对当前用户配置和设备绑定，保留未上传的评分。",
    "unauthorized invalid_token bearer_token_required authentication_failed invalid_secret "
    "auth_required",
)
_add(
    "P13",
    "session_mismatch",
    "当前会话与设备不匹配。请确认使用原资料库和应用，再同步。",
    "session_mismatch status_identity invalid_session session_unavailable session_id_mismatch "
    "session_closed session_not_found unknown_session event_session_mismatch",
)
_add(
    "P14",
    "device_identity",
    "设备身份不可用。请核对设备应用和当前用户配置。",
    "device_identity_unavailable pair_identity invalid_identity identity_mismatch "
    "device_id_mismatch",
)
_add(
    "P15",
    "address_input_unavailable",
    "无法打开系统键盘，请退出输入框后再试。",
    "address_input_unavailable",
)
_add(
    "P16",
    "pairing_unavailable",
    "无法生成配对码，请检查插件服务后重试。",
    "pairing_unavailable pairing_code_collision",
)
_add(
    "P17",
    "device_slot",
    "所选设备已不存在或名额无效，请刷新列表后重选。",
    "device_not_found unknown_device_slot invalid_device_slot unknown_device",
)
_add(
    "P18",
    "device_name",
    "设备名称无效，请使用 1 至 128 个可见字符。",
    "invalid_device_name",
)
_add(
    "P19",
    "device_management",
    "设备管理暂不可用，请刷新列表并检查插件服务。",
    "device_management_unavailable",
)

_add("N01", "no_network", "设备没有网络连接，请先连接 Wi-Fi。", "no_network offline")
_add(
    "N02",
    "network_api_unavailable",
    "设备网络接口不可用，请检查应用权限或固件。",
    "network_api_unavailable",
)
_add(
    "N03",
    "discovery_failed",
    "找不到电脑。请核对网络、插件地址及防火墙设置。",
    "discovery_failed invalid_discovery",
)
_add(
    "N04",
    "discovery_mismatch",
    "发现的电脑身份不符。请核对 Anki 用户配置和设备地址，原配对已保留。",
    "discovery_mismatch discovery_unknown_device",
)
_add(
    "N05",
    "timeout",
    "等待电脑响应超时。请核对当前步骤及插件面板的进度后重试。",
    "timeout request_timeout",
)
_add(
    "N06",
    "network_io",
    "网络通信中断。请确认两端在同一网络且电脑允许局域网连接，再重试。",
    "network_error network_io request_failed request_read_error connection_failed",
)
_add(
    "N07",
    "request_body_timeout",
    "电脑接收请求超时。请检查网络并重试，保留设备评分。",
    "request_body_timeout",
)
_add(
    "N08",
    "truncated",
    "传输中断，数据未收全。请保持两端联网并重新同步。",
    "response_truncated request_body_incomplete",
)
_add("N09", "server_busy", "电脑服务正忙。请等当前请求结束后再试。", "server_busy busy")

_add(
    "W01",
    "invalid_response",
    "电脑返回了无效响应。请检查地址、端口和插件版本。",
    "invalid_response response_json response_shape unknown_response response_consumed "
    "invalid_job_status",
)
_add(
    "W02",
    "invalid_request",
    "请求字段或编码无效。请核对两端版本后重新同步。",
    "invalid_request request_json invalid_json invalid_utf8 invalid_wire_bytes duplicate_key "
    "missing_field unknown_field non_finite_number top_level_object_required "
    "invalid_json_value unsupported_transfer_encoding invalid_content_length "
    "content_length_required invalid_argument invalid_input invalid_integer invalid_state "
    "invalid_transition",
)
_add(
    "W03",
    "request_too_large",
    "本次请求超过电脑的接收上限。请保留待交付记录并核对两端版本。",
    "request_too_large review_batch_too_large",
)
_add(
    "W04",
    "response_too_large",
    "电脑返回的数据超过设备上限。请检查同步范围，分批重试。",
    "response_too_large invalid_response_budget",
)
_add(
    "W05",
    "http",
    "电脑未返回可识别的错误。请检查端口和插件日志。",
    "http_error method_not_allowed unsupported_method request_handling_error",
)
_add(
    "W06",
    "request_identity",
    "请求中的会话、范围或传输标识无效。请核对两端版本后重新同步。",
    "device_id_required session_id_required snapshot_id_required invalid_profile_id "
    "invalid_scope_id invalid_snapshot_id invalid_transfer_id invalid_refresh_token "
    "invalid_identifier invalid_local_generation invalid_next_sequence invalid_check_pull "
    "invalid_after_sequence invalid_event_ids session_id_must_be_string",
)
_add(
    "W07",
    "route_missing",
    "请求的插件接口不存在。请核对电脑地址、端口及两端版本。",
    "not_found",
)

_add(
    "D01",
    "scope_too_large",
    "本次实际参与同步的卡片超过 100,000 张，请排除一些牌组后重试。",
    "scope_too_large snapshot_limit_exceeded",
)
_add(
    "D02",
    "source_scan_too_large",
    "源卡库超过 262,144 张的扫描上限，排除牌组无法缩小源库扫描范围。请使用较小的资料库。",
    "source_scan_too_large",
)
_add(
    "D03",
    "scope_empty",
    "同步范围为空，请检查排除设置。",
    "scope_empty scope_deck_ids_empty",
)
_add(
    "D04",
    "scope_unavailable",
    "请刷新牌组目录并选择至少一个可用牌组。",
    "scope_unavailable scope_invalid scope_required snapshot_refresh_scope_invalid "
    "snapshot_refresh_scope_unavailable scope_mismatch scope_deck_ids_invalid",
)
_add(
    "D05",
    "deck_hierarchy",
    "牌组层级异常，请检查名称、上级牌组和重复牌组。",
    "deck_parent_missing deck_parent_cycle deck_parent_invalid catalog_duplicate_id "
    "catalog_duplicate_name catalog_invalid deck_name_invalid duplicate_deck "
    "snapshot_deck_cycle",
)
_add(
    "D06",
    "deck_missing",
    "所选牌组已不存在，请刷新目录并检查排除范围。",
    "deck_not_found card_deck_missing snapshot_deck_missing snapshot_parent_deck_missing",
)
_add(
    "D07",
    "catalog",
    "无法读取牌组目录或卡片数量，请回到牌组列表后刷新。",
    "catalog_read_failed count_read_failed count_invalid catalog_unavailable",
)
_add("D08", "deck_limit", "牌组选择数量超过上限，请缩小选择范围。", "catalog_too_large")
_add(
    "D09",
    "snapshot_refresh_scope_changed",
    "同步期间范围发生变化，请确认排除设置再同步。",
    "snapshot_refresh_scope_changed",
)
_add(
    "D10",
    "package_count",
    "同步数据超过 8192 个分包，请减少所选牌组后重试。",
    "artifact_file_count_limit file_count_limit",
)
_add(
    "D11",
    "limit_exceeded",
    "数据超过设备可处理上限，请减少参与同步的牌组。",
    "limit_exceeded artifact_batch_too_large artifact_package_record_limit "
    "artifact_manifest_too_large manifest_too_large",
)
_add(
    "D12",
    "large_card",
    "单张卡片或媒体超出分包上限，请检查较大的卡片和图片。",
    "artifact_record_too_large artifact_package_too_large artifact_descriptor_too_large "
    "record_too_large package_too_large snapshot_unpageable",
)
_add(
    "D13",
    "scheduler_limits_unsupported",
    "无法读取牌组限额或今日计数，请检查牌组及其上级预设。",
    "scheduler_mixed_limits_unsupported new_limit_unavailable review_limit_unavailable "
    "learning_limit_invalid new_today_count_unavailable review_today_count_unavailable "
    "learning_today_count_unavailable parent_new_limit_unavailable "
    "parent_review_limit_unavailable parent_learning_limit_invalid",
)
_add(
    "D14",
    "scheduler_preset_unsupported",
    "牌组预设缺失或不受支持，请检查相关牌组的选项。",
    "scheduler_mixed_preset_unsupported deck_preset_config_unavailable "
    "preset_identity_unavailable scheduler_preset_missing scheduler_preset_unsupported "
    "scheduler_preset_invalid scheduler_duplicate_preset preset_invalid preset_unavailable "
    "preset_api_unavailable preset_id_invalid preset_id_missing",
)

_add(
    "C01",
    "snapshot_content_unsupported",
    "快照无法导出。请在 Anki 的墨卡面板检查 FSRS、牌组选项和卡片内容。",
    "snapshot_content_unsupported snapshot_unsupported_content",
)
_add(
    "C02",
    "media_only",
    "卡面只有不支持的媒体。请添加可显示的文字或图片，或排除相关牌组。",
    "media_only",
)
_add(
    "C03",
    "media_reference",
    "卡面含不支持的媒体引用。请检查模板中的媒体或排除相关牌组。",
    "media_reference",
)
_add("C04", "empty_question", "卡片正面为空，请检查字段和正面模板。", "empty_question")
_add("C05", "empty_answer", "卡片背面为空，请检查字段和背面模板。", "empty_answer")
_add(
    "C06",
    "template",
    "无法渲染卡片模板，请在 Anki 中预览相关卡片。",
    "unknown_template snapshot_card_text_invalid",
)
_add(
    "C07",
    "card_missing",
    "卡片已移除或不属于当前范围。请确认牌组后重新同步。",
    "card_not_found deck_filtered",
)
_add(
    "C08",
    "queue",
    "卡片处于不支持的队列。请检查预览、筛选牌组及卡片状态。",
    "unknown_queue queue_missing paused_or_buried_original_queue_unknown "
    "preview_queue_unsupported filtered_card_unsupported scheduler_card_type_queue_mismatch "
    "scheduler_card_type_unsupported scheduler_day_learning_unsupported",
)
_add(
    "C09",
    "card_due",
    "无法读取卡片的到期信息，请在 Anki 核对卡片排程后重试。",
    "new_position_missing learning_timestamp_seconds_invalid review_day_invalid "
    "day_learning_day_invalid scheduler_due_missing scheduler_learning_due_invalid "
    "scheduler_learning_steps_left_invalid scheduler_new_due_invalid scheduler_review_invalid",
)
_add(
    "C10",
    "card_history",
    "卡片缺少可核验的复习时间，请检查 Anki 复习历史。",
    "scheduler_last_review_time_source_unavailable scheduler_last_review_time_missing "
    "snapshot_last_review_source_unavailable last_answered_at_ms_invalid "
    "last_answered_at_ms_missing last_answered_collection_day_index_invalid "
    "new_card_history_invalid",
)
_add(
    "C11",
    "card_memory",
    "已学卡片缺少有效记忆状态，请检查 FSRS 和复习历史。",
    "learned_memory_missing scheduler_learning_memory_invalid fsrs_memory_missing "
    "memory_state_missing card_memory_invalid",
)
_add(
    "C12",
    "media_read",
    "图片数据不完整或无法读取，请检查原图并重新同步。",
    "media_read_failed media_corrupt media_bounds media_magic media_index_invalid "
    "media_index_missing media_not_found media_png media_reference_invalid png_chunk_bounds "
    "png_filter png_format png_metadata png_scanline_length png_signature png_truncated "
    "png_layer_open png_detail_open png_scanline_failed legacy_media_missing",
)
_add(
    "C13",
    "card_layout",
    "卡面排版失败。请检查超长文字、表格或图片，并反馈卡片模板类型。",
    "media_block_type media_text_layout_no_progress rich_image_invalid rich_invalid_utf8 "
    "rich_layout_no_progress rich_line_too_high rich_rows_invalid rich_span_too_wide "
    "font_size_unavailable",
)

_add(
    "S01",
    "snapshot_not_prepared",
    "电脑正在后台准备同步数据，请保持牌组列表打开，稍后重试。",
    "snapshot_not_prepared",
)
_add(
    "S02",
    "prepare_busy",
    "已有准备任务运行中，请等待完成后再试。",
    "snapshot_refresh_busy duplicate_catalog duplicate_preflight duplicate_scope job_capacity "
    "sync_busy",
)
_add(
    "S03",
    "source_read",
    "无法扫描卡库或媒体目录，请检查 Anki 和媒体文件的读取权限。",
    "source_scan_failed",
)
_add(
    "S04",
    "export_failed",
    "导出快照失败，请回到牌组列表，查看插件日志后重试。",
    "snapshot_job_failed snapshot_refresh_failed snapshot_prepare_failed "
    "snapshot_refresh_unavailable",
)
_add(
    "S05",
    "snapshot_stale",
    "卡库或评分基线已变化，请等电脑重新准备后同步。",
    "snapshot_generation_stale snapshot_refresh_context_changed snapshot_context_changed "
    "snapshot_last_review_source_changed profile_changed snapshot_context_generation_mismatch "
    "snapshot_watermark_behind generation_mismatch context_stale_before_start "
    "stale_result_dropped",
)
_add(
    "S06",
    "refresh_expired",
    "准备请求已过期或被取消，请从设备重新发起同步。",
    "snapshot_refresh_token_invalid snapshot_refresh_canceled canceled_before_start",
)
_add(
    "S07",
    "snapshot_identity",
    "快照与当前设备或资料库不匹配，请确认原配对并重新同步。",
    "snapshot_identity refresh_identity snapshot_identity_conflict snapshot_mismatch "
    "snapshot_id_mismatch snapshot_identity_missing artifact_context_mismatch "
    "snapshot_context_mismatch snapshot_context_binding_mismatch",
)
_add(
    "S08",
    "snapshot_corrupt",
    "电脑快照不完整或校验失败，请重新准备并保留原设备数据。",
    "snapshot_corrupt snapshot_not_found snapshot_incomplete snapshot_invalid "
    "snapshot_context_invalid snapshot_context_corrupt snapshot_context_incomplete "
    "snapshot_context_missing snapshot_card_duplicate snapshot_card_identity_invalid "
    "snapshot_checksum_mismatch snapshot_immutable_conflict",
)
_add(
    "S09",
    "snapshot_refresh",
    "电脑返回的快照信息不完整，请检查插件版本并重新同步。",
    "refresh_response",
)
_add(
    "S10",
    "pack_failed",
    "电脑生成传输包失败，请检查电脑可用空间和插件日志。",
    "snapshot_pack_failed",
)
_add(
    "S11",
    "snapshot_publish",
    "电脑保存快照失败，请检查电脑存储空间和插件日志。",
    "snapshot_publish_failed publication_failed snapshot_entropy_unavailable",
)

_add(
    "T01",
    "snapshot_transfer",
    "快照传输尚未完成，请继续同步。",
    "transfer_missing transfer_incomplete artifact_transfer_not_found pull_incomplete "
    "pull_progress_missing transfer_not_prepared pull_aborted",
)
_add(
    "T02",
    "transfer_recovery_required",
    "请先继续同步，恢复未完成的传输。",
    "transfer_recovery_required prepared_transfer_pending",
)
_add(
    "T03",
    "transfer_conflict",
    "传输版本不一致，请保留设备数据并重新同步。",
    "transfer_conflict artifact_transfer_conflict transfer_root_conflict transfer_status "
    "artifact_snapshot_conflict transfer_copy transfer_corrupt transfer_id transfer_patch "
    "transfer_patch_field",
)
_add(
    "T04",
    "manifest",
    "文件清单不完整或已损坏，请重新同步。",
    "artifact_manifest_corrupt artifact_manifest_page_corrupt "
    "artifact_manifest_page_not_found artifact_manifest_pages_incomplete manifest_copy "
    "manifest_pages manifest_shape manifest_watermark descriptor_count descriptor_duplicate "
    "descriptor_kind descriptor_length descriptor_identity descriptor_identity_conflict "
    "descriptor_name descriptor_unexpected descriptor_bytes descriptor_conflict "
    "artifact_descriptor_conflict active_descriptor_count descriptor_corrupt",
)
_add(
    "T05",
    "file_missing",
    "同步文件缺失或不在清单中，请保持 Anki 打开并重试。",
    "artifact_file_missing artifact_file_not_in_manifest delta_files_missing "
    "artifact_batch_missing pending_descriptors",
)
_add(
    "T06",
    "file_integrity",
    "文件长度或校验值不符，请检查网络与存储卡后重试。",
    "artifact_file_corrupt artifact_hash artifact_length artifact_file_collision "
    "artifact_name_collision descriptor_hash referenced_descriptor_hash "
    "referenced_descriptor_length active_descriptor_hash active_descriptor_length hash_error "
    "hash_unavailable page_checksum_invalid",
)
_add(
    "T07",
    "file_format",
    "同步包内容或格式异常。请核对两端版本并重新同步。",
    "artifact_json_invalid artifact_package_corrupt artifact_package_empty package_magic "
    "package_trailing_bytes package_truncated package_type record_count record_delimiter "
    "record_length record_number records_shape records_type artifact_step_invalid "
    "integer_invalid integer_precision integer_range integer_syntax integer_type "
    "integer_unsafe_float card_content_not_serializable value_not_serializable",
)
_add(
    "T08",
    "files_incomplete",
    "提交时仍有文件未收齐，请继续同步，保留原卡库。",
    "artifact_files_incomplete",
)
_add(
    "T09",
    "snapshot_commit",
    "提交结果未确认，请保留原文件，继续同步以核对结果。",
    "commit_status_unknown commit_unknown commit_sent commit_sent_regression remote_status",
)
_add(
    "T10",
    "commit_identity",
    "提交回执与本次传输不匹配，请保留数据并重新核对。",
    "commit_identity commit_receipt commit_key_conflict commit_binding_mismatch "
    "artifact_receipt_corrupt commit_sequence root_commit_conflict commit_key",
)
_add(
    "T11",
    "file_request",
    "请求的文件或页码无效，请从设备重新同步。",
    "invalid_file_id invalid_page_index file_ids_invalid present_file_ids_invalid "
    "present_page_ids_invalid invalid_commit_key page_out_of_order",
)
_add(
    "T12",
    "permit",
    "下载许可无效或过期，请保留原卡库并重新同步。",
    "permit_expired permit_invalid permit_already_used permit_already_issued "
    "permit_recovery_conflict permit_recovery_ambiguous permit_corrupt pull_progress_corrupt "
    "invalid_recovery_key",
)

_add(
    "R01",
    "receipt_mismatch",
    "收据与上传记录不匹配。请保留评分并重新同步核对。",
    "receipt_mismatch receipt_event_mismatch receipt_event_missing receipt_sequence_mismatch "
    "applied_receipt_mismatch receipt_invalid compact_receipt_invalid "
    "pull_gate_compact_receipt_invalid compact_application_receipt_invalid "
    "compact_application_receipt_mismatch receipt_missing receipt_unknown "
    "invalid_delivery_status invalid_receipt_limit event_receipt_id_invalid "
    "event_receipt_invalid pending_event_receipt_invalid receipt_event_id_invalid "
    "receipt_id_invalid receipt_must_be_object receipt_sequence_invalid "
    "receipt_status_invalid",
)
_add(
    "R02",
    "receipt_conflict",
    "记录或收据存在冲突，请保留两端记录，核对后再同步。",
    "receipt_conflict receipt_regression sequence_conflict event_hash_mismatch "
    "compact_conflict payload_conflict pull_gate_compact_hash_mismatch",
)
_add(
    "R03",
    "sequence_gap",
    "评分序号不连续，请保留未上传记录，回到原用户配置继续同步。",
    "sequence_gap sequence_order receipt_sequence_gap applied_sequence_gap "
    "pull_gate_sequence_gap pull_gate_compact_sequence_gap compact_sequence_gap "
    "compact_same_card_order compact_card_order apply_range_order invalid_base_sequence "
    "invalid_apply_range",
)
_add(
    "R04",
    "review_event",
    "评分记录格式或卡片索引无效。请保留设备数据，核对两端版本。",
    "invalid_event event_shape invalid_event_batch invalid_event_payload "
    "invalid_compact_event invalid_compact_events compact_event_invalid invalid_event_id "
    "invalid_sequence sequence_invalid invalid_rating rating_invalid invalid_timestamp "
    "invalid_duration_ms card_index_invalid invalid_card_id empty_event_batch "
    "pull_gate_compact_invalid event_binding_invalid event_range_invalid",
)
_add(
    "R05",
    "review_baseline",
    "评分对应的原始卡库不可用，请保留记录并检查电脑端。",
    "journal_snapshot_mismatch compact_snapshot_unavailable compact_snapshot_baseline_invalid "
    "compact_event_not_found event_not_found snapshot_card_incomplete snapshot_card_mismatch",
)
_add(
    "R06",
    "watermark",
    "两端已写回的评分位置不一致，请继续同步核对，不要清除数据。",
    "applied_watermark_mismatch applied_watermark_regressed invalid_applied_watermark "
    "application_watermark_unknown applied_not_received journal_watermarks apply_regression "
    "compact_apply_regression applied_receipt_coverage_incomplete applied_watermark_missing "
    "applied_watermark_regression",
)
_add(
    "R07",
    "mixed_session",
    "同一会话包含不同格式的评分，请保留两端记录并检查插件版本。",
    "pull_gate_mixed_protocol_session",
)
_add(
    "R08",
    "review_upload",
    "评分上传未确认。保留设备记录，重新连接后检查收据。",
    "upload_failed upload_partial upload_unknown upload_checksum_invalid "
    "upload_checksum_unknown",
)

_add(
    "A01",
    "application_pending",
    "Anki 仍在写回评分，请回到牌组列表，稍后重试。",
    "application_pending pending_apply pull_gate_pending_apply pull_gate_applying "
    "pull_gate_compact_applying pull_gate_compact_not_applied card_apply_busy",
)
_add(
    "A02",
    "application_blocked",
    "Anki 已暂停写回。请保留评分，检查插件面板和日志。",
    "application_blocked compact_application_blocked pull_gate_blocked",
)
_add(
    "A03",
    "application_conflict",
    "Anki 检测到评分冲突。请保留两端数据，核对复习历史。",
    "application_conflict pull_gate_conflict pull_gate_compact_conflict "
    "compact_after_conflict compact_evidence_conflict compact_cross_scope_ambiguous "
    "apply_conflict event_identity_changed",
)
_add(
    "A04",
    "application_unknown",
    "写回结果未确认。请先核对 Anki 复习历史，避免重复评分。",
    "application_unknown unknown_apply unknown_compact_apply pull_gate_compact_unknown "
    "apply_unknown concurrent_apply_unknown partial_apply "
    "collection_operation_failed_after_start operation_failed_after_start",
)
_add(
    "A05",
    "application_reconcile",
    "需要核对 Anki 评分记录，请保留原卡库及收据。",
    "application_reconcile_application compact_recovery_classification_required",
)
_add(
    "A06",
    "application_recover",
    "上次写回中断。请回到原用户配置检查恢复状态，不要重复评分。",
    "application_recover_application compact_recovery_required compact_not_recoverable "
    "recovery_not_proven recovery_plan_missing recovery_readback_missing "
    "recovery_score_readback_missing recovery_conflict recovery_evidence_conflict "
    "compact_recovery_invalid compact_reconcile_invalid",
)
_add(
    "A07",
    "application_status",
    "电脑返回的写回状态不完整。请保留记录并核对插件版本。",
    "application_status_contract compact_application_missing pull_gate_application_missing "
    "pull_gate_compact_application_missing compact_application_not_found "
    "invalid_adapter_result invalid_apply_result compact_stage_invalid "
    "operation_result_inconsistent",
)
_add(
    "A08",
    "application_refresh",
    "恢复需要完整快照。请检查电脑插件版本和同步范围。",
    "application_refresh_unsupported application_refresh_not_full_snapshot "
    "recovery_full_refresh_unsupported recovery_refresh_not_full_snapshot",
)
_add(
    "A09",
    "recovery_context",
    "尚未导入可核验的恢复来源或缺少复习历史。请保留原数据并检查恢复来源。",
    "snapshot_application_context_missing legacy_source_required adopted_source_missing "
    "snapshot_application_context_invalid snapshot_context_unsupported "
    "snapshot_application_context_binding_invalid "
    "snapshot_application_context_binding_mismatch",
)
_add(
    "A10",
    "recovery_source",
    "恢复来源与原记录不一致。请核对原快照及卡库，避免重复评分。",
    "legacy_source_invalid legacy_source_binding_mismatch legacy_source_changed "
    "adopted_prestate_conflict adopted_source_ambiguous legacy_source_hash_invalid "
    "legacy_source_id_invalid unexpected_legacy_source",
)
_add(
    "A11",
    "snapshot_conflict",
    "评分依据已变化。请在 Anki 检查卡片及复习历史，保留原评分。",
    "compatibility_history_unproven snapshot_last_review_source_conflict "
    "snapshot_counter_receipt_path_invalid snapshot_counter_baseline_conflict "
    "card_snapshot_conflict snapshot_context_conflict card_changed_during_preflight "
    "card_state_changed card_identity_changed snapshot_counter_generation_conflict "
    "snapshot_counter_receipt_path_missing memory_state_conflict "
    "native_state_changed_before_score card_revision_missing collection_identity_missing "
    "durable_native_state_invalid snapshot_creation_time_missing",
)
_add(
    "A12",
    "preset_conflict",
    "评分后预设或牌组发生变化。请核对原牌组、FSRS 和学习步骤。",
    "preset_snapshot_conflict preset_changed_before_score preset_changed_during_recovery "
    "snapshot_preset_binding_mismatch snapshot_short_term_fsrs_conflict "
    "snapshot_parameter_identity_mismatch snapshot_deck_mismatch snapshot_deck_name_conflict "
    "snapshot_parent_deck_conflict snapshot_preset_context_missing preset_id_mismatch "
    "snapshot_preset_missing snapshot_presets_invalid snapshot_decks_invalid",
)
_add(
    "A13",
    "clock_conflict",
    "评分时间与卡库日界不一致。请核对时区、换日时间和设备时间。",
    "snapshot_timezone_conflict snapshot_clock_config_conflict snapshot_day_mapping_conflict "
    "snapshot_event_day_conflict snapshot_creation_time_conflict future_event_unsupported "
    "event_precedes_last_review event_precedes_collection_creation "
    "recovery_rollover_unsupported event_cutoff_transfer_unsupported "
    "projection_clock_mismatch",
)
_add(
    "A14",
    "worker",
    "写回任务无法运行。请回到牌组列表，检查 Anki 版本与插件日志。",
    "compact_worker_unavailable compact_job_unavailable compact_job_status_unavailable "
    "collection_operation_failed operation_failed operation_submit_failed "
    "invalid_operation_result invalid_operation_status "
    "runtime_context_changed runtime_context_changed_after_collection "
    "collection_get_card_unavailable scheduling_states_unavailable",
)
_add(
    "A15",
    "native_score",
    "Anki 未能完成或核实评分。请检查复习历史，避免手动重复评分。",
    "answer_card_failed answer_card_unavailable scheduler_answer_card_unavailable "
    "native_commit_readback_mismatch native_final_state_differs_from_persisted_plan "
    "native_score_differs_from_persisted_plan compact_after_mismatch score_evidence_conflict "
    "expected_after_mismatch schedule_revision_not_advanced after_due_missing "
    "after_duration_mismatch after_lapses_regressed after_last_review_mismatch "
    "after_memory_missing after_rating_mismatch after_reps_mismatch after_timestamp_mismatch "
    "card_answer_state_invalid native_value_invalid opchanges_invalid",
)
_add(
    "A16",
    "projection",
    "设备评分无法按原状态写回。请保留数据并核对卡片排程。",
    "synthetic_projection_failed isolated_projection_failed "
    "learning_queue_transfer_unsupported leech_transfer_unsupported "
    "scheduler_state_unsupported answer_state_unsupported review_state_unsupported "
    "snapshot_due_unsupported snapshot_due_kind_unsupported answer_state_not_review "
    "answer_time_cap_invalid card_field_missing json_value_invalid snapshot_due_missing "
    "projection_card_creation_failed projection_notetype_missing",
)
_add(
    "A17",
    "predecessor",
    "上一笔评分的依据不完整或冲突，请在 Anki 检查这张卡的复习历史。",
    "compact_predecessor_ambiguous compact_predecessor_evidence_invalid "
    "compact_predecessor_native_receipt_missing compact_predecessor_receipt_invalid "
    "compact_predecessor_receipt_missing predecessor_incomplete predecessor_invalid "
    "predecessor_native_state_conflict predecessor_state_conflict predecessor_marker_unproven "
    "compact_card_chain_mismatch predecessor_baseline_invalid predecessor_card_mismatch",
)
_add(
    "A18",
    "generation",
    "写回时卡库版本发生变化。请核对当前用户配置和评分记录。",
    "generation_before_mismatch generation_transition_invalid "
    "runtime_generation_changed_after_collection runtime_generation_sync_failed "
    "runtime_context_refresh_mismatch snapshot_anki_build_mismatch "
    "collection_generation_unavailable collection_generation_invalid generation_step_invalid "
    "snapshot_generation_invalid invalid_operation_generation generation_not_advanced",
)
_add(
    "A19",
    "review_log",
    "复习记录缺失、重复或无法读取。请核对这张卡的历史及 Anki 版本，保留设备记录。",
    "review_logs_unavailable review_log_fields_invalid review_log_fields_missing "
    "review_log_invalid review_log_kind_unsupported review_logs_invalid revlog_id_collision "
    "projection_revlog_invalid after_revlog_ambiguous",
)
_add(
    "A20",
    "apply_marker",
    "卡片自定义数据或评分标记冲突。请保留原卡，检查近期改动和其他插件。",
    "compact_marker_owner_mismatch compact_marker_unowned marker_value_invalid "
    "marker_plan_binding_invalid custom_data_invalid custom_data_key_too_long "
    "custom_data_too_large",
)
_add(
    "A21",
    "apply_plan",
    "写回计划与已保存的记录不一致。请保留两端数据和插件日志，避免重复评分。",
    "intent_binding_mismatch intent_identity_missing plan_event_mismatch plan_hash_mismatch "
    "plan_payload_conflict score_evidence_hash_invalid raw_before_binding_invalid "
    "compact_evidence_invalid compact_evidence_after_terminal compact_evidence_missing "
    "compact_evidence_corrupt compact_plan_invalid compact_plan_corrupt "
    "compact_application_corrupt intent_corrupt compact_intent_not_found intent_not_found",
)
_add(
    "A22",
    "deck_counter",
    "无法核实牌组今日学习计数，请检查 Anki 版本及牌组学习历史。",
    "deck_counter_api_unavailable deck_counter_fields_missing "
    "native_counter_overflow_unsupported",
)
_add(
    "A23",
    "apply_authorization",
    "写回任务已失效或未获准继续。返回原用户配置，核对写回状态后再同步。",
    "authorization_invalid authorization_mode_invalid authorization_stale "
    "compact_apply_not_pending compact_apply_not_active apply_not_pending "
    "compact_claim_missing compact_no_pending_event history_application_disabled",
)

_add(
    "B01",
    "computer_busy",
    "电脑端存储正忙，请稍后重试。",
    "sqlite_busy_timeout storage_busy",
)
_add(
    "B02",
    "computer_storage",
    "电脑端存储出错，请检查剩余空间、权限和插件日志。",
    "sqlite_error storage_error storage_closed invalid_busy_timeout",
)
_add(
    "B03",
    "database",
    "插件数据库无法打开或升级。请保留原文件，核对插件版本和日志。",
    "unsupported_database_format unsupported_schema_version schema_migration_failed "
    "unversioned_database orphaned_database_sidecar schema_columns_mismatch "
    "schema_table_allowlist_mismatch schema_media_constraint_invalid "
    "schema_media_foreign_key_invalid",
)
_add(
    "B04",
    "identity_file",
    "无法确认用户配置身份。请保留插件数据并检查用户目录权限。",
    "identity_directory_unavailable identity_invalid_json identity_missing "
    "identity_permissions identity_profile_id identity_schema identity_unreadable "
    "identity_write_failed invalid_profile_folder invalid_user_files_root "
    "invalid_profile_root",
)
_add(
    "B05",
    "sync_policy_corrupt",
    "排除设置损坏，已阻断同步。请检查插件的排除设置。",
    "sync_policy_corrupt",
)
_add(
    "B06",
    "sync_policy_invalid",
    "排除设置无效，请刷新牌组目录后重试。",
    "sync_policy_invalid",
)
_add(
    "B07",
    "sync_policy_unavailable",
    "排除设置暂不可用。请检查插件及用户目录权限。",
    "sync_policy_unavailable",
)
_add(
    "B08",
    "sync_policy_save_failed",
    "排除设置未保存，已保留原值。请检查电脑端存储后重试。",
    "sync_policy_save_failed",
)
_add(
    "B09",
    "disk_full",
    "电脑存储空间不足。请释放空间后回到牌组列表重试。",
    "computer_disk_full",
)
_add(
    "B10",
    "permission",
    "电脑拒绝读写文件，请检查卡库、媒体目录和插件目录权限。",
    "computer_permission_denied",
)
_add(
    "B11",
    "settings_write",
    "配置写入失败，当前运行服务未改变。请检查插件目录权限。",
    "config_write_failed",
)
_add(
    "B12",
    "backup",
    "插件备份无法写入或校验失败。请保留原库，检查目标目录和已有文件。",
    "backup_sidecar_exists invalid_backup_destination backup_integrity_failed",
)

_add(
    "L01",
    "io_error",
    "设备本地数据无法读取或写入，请检查存储卡。",
    "io_error storage_unavailable local_not_found",
)
_add(
    "L02",
    "storage_write_io",
    "设备写入失败，请检查存储卡并发送同步记录。",
    "storage_write_io transfer_write batch_save_io",
)
_add(
    "L03",
    "sync_memory",
    "设备内存不足，请重开墨卡后继续同步。",
    "out_of_memory memory_error memory_collect_failed state_memory_exhausted",
)
_add(
    "L04",
    "storage_full",
    "设备可用空间不足。请保留墨卡数据，释放其他空间后重试。",
    "capacity_reserve no_space storage_full capacity_budget_rejected "
    "serialized_capacity_exceeded",
)
_add(
    "L05",
    "pack_index",
    "卡片索引异常，请保留原文件并发送同步记录。",
    "pack_index_invalid index_count index_out_of_range index_record index_reference "
    "index_missing active_descriptor_corrupt active_descriptor_missing "
    "referenced_descriptor_corrupt referenced_descriptor_missing",
)
_add(
    "L06",
    "migration_append",
    "迁移写入失败，请检查存储卡后重新打开墨卡。",
    "migration_append_io",
)
_add(
    "L07",
    "migration_verify",
    "迁移回读失败，原包已保留，请重开墨卡。",
    "migration_verify_failed",
)
_add(
    "L08",
    "pack_io",
    "迁移中断，请检查存储卡后重新打开墨卡。",
    "pack_io_error pack_changed",
)
_add(
    "L09",
    "pack_append",
    "追加数据包失败，请检查存储卡和可用空间。",
    "pack_append pack_create",
)
_add("L10", "pack_readback", "数据包回读失败，请检查存储卡后重试。", "pack_readback")
_add("L11", "pack_read", "读取设备数据包失败，请检查存储卡后重试。", "pack_read")
_add("L12", "pack_size", "设备文件长度检查失败，请检查存储卡。", "pack_size")
_add("L13", "pack_directory", "设备保存私有索引失败，请检查存储卡。", "pack_directory")
_add(
    "L14",
    "pack_exception",
    "写入过程异常，请保留原数据并发送同步记录。",
    "pack_exception",
)
_add(
    "L15",
    "journal",
    "设备评分日志不连续或已损坏。请保留原数据，避免重置或重复评分。",
    "journal_meta_copy journal_operation_duplicate journal_segment_limit "
    "journal_segment_shape journal_segment_start journal_segment_too_large "
    "journal_sequence_gap journal_watermark_order operation_id_conflict segment_name_conflict "
    "event_encode applied_invalid journal_event_corrupt journal_meta_corrupt "
    "journal_segment_corrupt event_algorithm_version_invalid event_bury_list_invalid "
    "event_card_missing event_chain_gap event_checksum_mismatch event_day_mismatch "
    "event_delivery_invalid event_generation_chain_gap event_generation_invalid "
    "event_id_invalid event_identity_invalid event_invalid event_rating_invalid "
    "event_revision_invalid event_sequence_gap event_state_card_mismatch "
    "event_state_checksum_mismatch event_state_due_at_invalid "
    "event_state_due_collection_day_invalid event_state_due_value_invalid "
    "event_state_identity_invalid event_state_interval_invalid event_state_invalid "
    "event_state_last_answered_day_invalid event_state_last_answered_invalid "
    "event_state_last_answered_missing event_state_learning_invalid "
    "event_state_new_history_invalid event_state_new_schedule_invalid "
    "event_state_review_schedule_invalid event_state_revision_mismatch "
    "event_state_schedule_missing event_state_short_interval_invalid "
    "event_state_state_invalid event_state_step_invalid event_time_context_invalid "
    "event_time_invalid state_events_invalid card_revision_chain_gap",
)
_add(
    "L16",
    "checkpoint",
    "本地学习进度无法核验，请保留原文件并检查存储卡。",
    "checkpoint_ahead checkpoint_corrupt checkpoint_invalid checkpoint_required "
    "checkpoint_card_mismatch checkpoint_change checkpoint_change_limit checkpoint_copy "
    "checkpoint_regression checkpoint_schedule checkpoint_study root_checkpoint "
    "state_checksum_mismatch state_checksum_missing state_contains_cycle state_copy_error "
    "state_generation_invalid state_generation_tail_mismatch state_identity_mismatch "
    "state_sequence_invalid state_validation_error initial_generation_invalid "
    "current_card_revision_mismatch current_card_state_mismatch",
)
_add(
    "L17",
    "schedule_file",
    "本地排程文件异常，请保留评分并重新同步。",
    "schedule_page_count schedule_page_hash schedule_page_length schedule_page_record "
    "schedule_record schedule_invalid schedule_overlay_card_mismatch schedule_overlay_limit "
    "schedule_overlay_record schedule_overlay_too_large root_schedule_bucket "
    "root_schedule_count root_schedule_overlays root_schedule_page root_schedule_pages "
    "card_learning_state_invalid card_step_invalid due_at_ms_invalid "
    "due_collection_day_invalid due_value_invalid learning_schedule_invalid "
    "new_card_schedule_invalid review_schedule_invalid root_schedule_descriptor "
    "schedule_revision_invalid state_cards_invalid",
)
_add(
    "L18",
    "root_file",
    "本地卡库无法读取，请保留数据，检查应用版本和存储卡。",
    "root_missing root_copy root_shape root_schema root_unknown_schema text_record "
    "repository_invalid json_decode json_encode json_unavailable repository_required "
    "root_corrupt small_file_name snapshot_missing invalid_uuid",
)
_add(
    "L19",
    "pending_limit",
    "待上传评分达到上限，请先同步再学习。",
    "pending_limit pending_event_capacity_exceeded sequence_name_limit",
)
_add(
    "L20",
    "rating_recovery",
    "评分保存结果未确认。仅重试原评分或安全退出，避免重复评分。",
    "rating_recovery_required",
)
_add("L21", "rating_write", "评分未提交，请检查存储卡后重试。", "rating_write_failed")
_add(
    "L22",
    "cleanup",
    "设备整理存储时遇到冲突。请保留原文件并重开墨卡。",
    "cleanup_conflict cleanup_budget_unavailable",
)
_add(
    "L23",
    "setting_save",
    "设备设置未保存，请检查设备存储后重试。",
    "settings_save_failed",
)
_add(
    "L24",
    "desk_data",
    "设备无法读取桌面或锁屏卡片，请检查存储卡并重新同步。",
    "desk_data_failed",
)
_add(
    "L25",
    "desk_save",
    "桌面或锁屏配置未保存，请检查设备存储空间后重试。",
    "desk_save_failed",
)
_add(
    "L26",
    "desk_widget",
    "桌面组件更新失败，请检查系统组件设置并重试。",
    "desk_widget_failed",
)
_add(
    "L27",
    "desk_revoke",
    "旧卡片可能仍在桌面或锁屏可见，请重试关闭展示并确认清除。",
    "desk_revoke_failed",
)

_add(
    "L28",
    "journal_read",
    "无法读取本地评分日志。请检查存储卡并保留原文件，避免重复评分。",
    "journal_segment_read",
)

_add(
    "K01",
    "scheduler_context_required",
    "设备时间不可用，请校准系统时间再学习。",
    "scheduler_context_required time_untrusted day_boundary_untrusted wall_ms_invalid "
    "time_delta_inconsistent clock_id_invalid monotonic_ms_invalid previous_time_invalid "
    "time_policy_invalid time_policy_threshold_invalid time_sample_has_unknown_field "
    "time_sample_must_be_object elapsed_cutoff_subsecond elapsed_days_unsupported "
    "elapsed_ms_invalid elapsed_time_context_untrusted elapsed_time_invalid "
    "time_context_pair_invalid state_time_context_invalid",
)
_add(
    "K02",
    "rtc_rollback",
    "当前时间早于上次评分，请校准设备时间。",
    "rtc_rollback monotonic_rollback card_time_in_future",
)
_add(
    "K03",
    "scheduler_day_table_stale",
    "日期表已过期，请校准时间并重新同步日期表。",
    "scheduler_day_table_stale day_boundary_table_expired wall_before_day_start",
)
_add(
    "K04",
    "day_table",
    "无法确定学习日，请检查电脑时区和换日设置，再同步。",
    "review_day_unavailable day_learning_day_unavailable future_day_table_unavailable "
    "day_context_incompatible live_day_clock_invalid snapshot_day_context_missing "
    "boundary_wall_ms_invalid "
    "collection_day_index_invalid collection_day_invalid day_boundary_context_id_invalid "
    "day_boundary_expiry_invalid day_boundary_has_unknown_field day_boundary_must_be_object "
    "day_boundary_not_monotonic day_boundary_revision_invalid day_start_wall_ms_invalid "
    "next_boundary_wall_ms_invalid next_collection_day_invalid offset_minutes_invalid "
    "timezone_id_invalid state_day_context_mismatch",
)
_add(
    "K05",
    "scheduler_not_ready",
    "排程仍在准备中，请稍后重试。",
    "scheduler_not_ready rating_busy media_not_ready validating",
)
_add(
    "K06",
    "preview",
    "评分预览已失效，请重新打开卡片核对。",
    "preview_missing preview_binding_mismatch preview_expired preview_scheduler_mismatch "
    "preview_token_invalid day_boundary_crossed transient_preview_stale "
    "transient_rating_stale card_not_current card_not_queued wrong_side "
    "preview_expiry_overflow preview_rating_missing preview_time_before_issue "
    "preview_ttl_ms_invalid",
)
_add(
    "K07",
    "queue_invalid",
    "学习队列无法恢复，请保留原评分并同步。",
    "queue_index_invalid queue_card_missing queue_invalid queue_count_day_mismatch "
    "queue_scope_invalid transient_queue_stale card_state_invalid queue_overrides_invalid "
    "queue_window_invalid card_buried_invalid card_buried_until_day_invalid "
    "card_due_at_ms_invalid card_due_collection_day_invalid card_id_must_be_string "
    "card_must_be_object card_paused_invalid card_queue_order_invalid card_suspended_invalid "
    "cards_must_be_array count_collection_day_invalid duplicate_card_id new_count_invalid "
    "new_limit_must_be_safe_integer queue_collection_day_index_invalid "
    "queue_collection_day_invalid queue_context_has_unknown_field "
    "queue_context_must_be_object queue_counts_has_unknown_field queue_counts_must_be_object "
    "queue_limits_has_unknown_field queue_limits_must_be_object queue_wall_ms_invalid "
    "review_collection_day_due_missing review_count_invalid review_limit_must_be_safe_integer "
    "scheduled_card_due_missing card_flag_invalid buried_until_day_invalid "
    "card_identity_invalid deck_id_must_be_string note_id_must_be_string queue_job_stale "
    "queue_order_invalid queue_override_index_invalid queue_rebuild_failed "
    "queue_rebuild_mismatch queue_step_budget_invalid state_queue_invalid "
    "same_note_bury_data_missing transient_bury_unsupported",
)
_add(
    "K08",
    "scheduler",
    "排程参数无效，请检查原牌组选项并重新同步。",
    "scheduler_config_missing scheduler_error scheduler_rejected scheduler_due_invalid "
    "scheduler_due_kind_invalid invalid_step invalid_memory learning_step_out_of_range "
    "relearning_step_out_of_range difficulty_out_of_range stability_out_of_range "
    "elapsed_days_must_be_u32 input_has_unknown_field input_must_be_object "
    "memory_has_unknown_field memory_must_be_null_or_object oracle_returned_invalid_interval "
    "oracle_returned_invalid_memory answer_has_unknown_field answer_must_be_object "
    "config_has_unknown_field config_must_be_object invalid_answer_capped "
    "invalid_answer_interval invalid_answer_interval_days invalid_answer_memory "
    "invalid_answer_short_interval invalid_due invalid_interval_days invalid_short_interval "
    "nonzero_step_for_non_learning_state rating_must_be_again_hard_good_or_easy "
    "state_must_be_object steps_require_config unknown_state config_revision_invalid "
    "options_must_be_object scheduler_due_collection_day_overflow scheduler_due_overflow "
    "state_config_mismatch",
)
_add("K09", "time_budget", "设备处理超时，请重开墨卡并发送同步记录。", "time_budget")

_add(
    "K10",
    "daily_progress",
    "本地学习计数不一致。请保留评分，校准时间后重新同步。",
    "daily_counter_day_invalid daily_counter_mismatch daily_counter_value_invalid "
    "daily_counters_invalid daily_day_without_context",
)

_add(
    "K11",
    "schedule_module",
    "离线排程组件未加载。请重开墨卡，若仍失败请核对设备端版本和安装包。",
    "day_boundary_dependency_missing fsrs_dependency_missing learning_dependency_missing "
    "queue_dependency_missing",
)

_add(
    "K12",
    "schedule_capacity",
    "设备无法确认离线评分容量。请保留评分，检查设备端版本并发送同步记录。",
    "capacity_budget_error capacity_budget_invalid capacity_policy_has_unknown_field "
    "capacity_policy_invalid capacity_policy_required max_pending_events_invalid "
    "max_serialized_bytes_invalid",
)

_add(
    "K13",
    "timezone_missing",
    "原快照缺少电脑时区，无法核对评分日期。请保留记录，核对插件版本并反馈，避免重复评分。",
    "snapshot_timezone_missing",
)
_add(
    "K14",
    "timezone_unsupported",
    "原快照的时区不支持写回。当前仅验证了 Asia/Shanghai，请保留评分并反馈，不要改时区补录。",
    "snapshot_timezone_unsupported",
)

_add(
    "K15",
    "system_timezone_missing",
    "无法识别电脑时区，离线评分将无法写回。请先核对系统时区并重启 Anki，再同步。",
    "system_timezone_missing",
)
_add(
    "K16",
    "system_timezone_unsupported",
    "当前电脑时区不支持写回离线评分。仅支持 Asia/Shanghai，请先暂停离线学习，不要改时区补录。",
    "system_timezone_unsupported",
)

_add(
    "X00",
    "generic",
    "未识别的错误。请记录失败步骤及版本，在高级诊断中查看最后错误。",
    "unknown",
)
_add(
    "X01",
    "internal",
    "电脑服务异常，请查看插件日志并反馈失败步骤。",
    "internal_error sync_failed",
)
_add(
    "X02",
    "flight_write",
    "无法保存诊断记录，请检查存储空间和权限。",
    "flight_write_failed flight_report_write_failed flight_record_failed flight_encode_failed",
)
_add(
    "X03",
    "flight_report",
    "诊断记录缺失或版本不受支持，请检查两端版本并重新采集。",
    "flight_report_invalid diagnostics_missing flight_stage_invalid flight_status_invalid "
    "invalid_record",
)
_add(
    "X04",
    "flight_upload",
    "诊断记录未发送，请检查电脑连接后重试。",
    "flight_upload_failed",
)
_add(
    "X05",
    "device_fault",
    "设备程序异常，请保留记录并反馈发生问题的操作。",
    "lua_error invalid_context runtime_job_state_invalid runtime_step_budget_invalid",
)

_add(
    "X06",
    "action_unavailable",
    "当前操作已失效。请返回上一页，确认当前状态后再操作。",
    "action_invalid inactive sync_not_active unknown_action",
)

# 本地排程、评分日志和存储校验会拼接子原因。仅展示下列外层枚举。
# 这些前缀不用于解释对端传入的协议字段。
LOCAL_DETAIL_PREFIXES = (
    "active_descriptor_corrupt",
    "active_descriptor_missing",
    "card_learning_state_invalid",
    "card_memory_invalid",
    "descriptor_corrupt",
    "event_state_learning_invalid",
    "fsrs_config_invalid",
    "journal_event_corrupt",
    "journal_meta_corrupt",
    "journal_segment_corrupt",
    "journal_segment_read",
    "learning_config_invalid",
    "pending_descriptors",
    "queue_rebuild_failed",
    "referenced_descriptor_corrupt",
    "referenced_descriptor_missing",
    "root_corrupt",
    "root_schedule_descriptor",
    "state_cards_invalid",
    "state_time_context_invalid",
    "transfer_corrupt",
)

# 只允许快照导出实际产生的枚举作为附加原因。多项并存时先提示全局阻断项。
SNAPSHOT_REASONS = (
    "fsrs_disabled",
    "fsrs_status_unavailable",
    "fsrs_short_term_with_steps_device_unsupported",
    "fsrs_empty_learning_steps_device_unsupported",
    "fsrs_empty_relearning_steps_device_unsupported",
    "fsrs_parameters_invalid",
    "fsrs_parameters_unavailable",
    "desired_retention_unavailable",
    "learning_steps_unavailable",
    "relearning_steps_unavailable",
    "maximum_interval_invalid",
    "deck_preset_config_unavailable",
    "preset_identity_unavailable",
    "review_day_unavailable",
    "day_learning_day_unavailable",
    "future_day_table_unavailable",
    "new_limit_unavailable",
    "review_limit_unavailable",
    "learning_limit_invalid",
    "new_today_count_unavailable",
    "review_today_count_unavailable",
    "learning_today_count_unavailable",
    "parent_new_limit_unavailable",
    "parent_review_limit_unavailable",
    "parent_learning_limit_invalid",
    "media_only",
    "media_reference",
    "empty_question",
    "empty_answer",
    "unknown_template",
    "card_not_found",
    "deck_filtered",
    "preview_queue_unsupported",
    "paused_or_buried_original_queue_unknown",
    "unknown_queue",
    "queue_missing",
    "new_position_missing",
    "learning_timestamp_seconds_invalid",
    "review_day_invalid",
    "day_learning_day_invalid",
    "scheduler_last_review_time_source_unavailable",
    "scheduler_last_review_time_missing",
    "learned_memory_missing",
)


DETAIL_REASONS = {
    "snapshot_content_unsupported": SNAPSHOT_REASONS,
    "snapshot_prepare_failed": ("source_scan_failed", "snapshot_pack_failed"),
    "scheduler_mixed_preset_unsupported": (
        "mixed_fsrs_params",
        "mixed_desired_retention",
        "mixed_learning_steps",
        "mixed_relearning_steps",
        "mixed_max_interval_days",
    ),
    "scheduler_preset_invalid": (
        "fsrs_parameters_invalid",
        "desired_retention_invalid",
        "learning_steps_unavailable",
        "relearning_steps_unavailable",
        "maximum_interval_invalid",
    ),
}


def snapshot_reason(code: str, reason: object) -> str | None:
    if isinstance(reason, str) and reason in DETAIL_REASONS.get(code, ()):
        return reason
    return None


def lookup(code: object, reason: object = None) -> Issue:
    if not isinstance(code, str):
        return BY_CODE["unknown"]
    return BY_CODE.get(snapshot_reason(code, reason) or code, BY_CODE["unknown"])


def describe(code: object, reason: object = None) -> str:
    issue = lookup(code, reason)
    return f"[{issue.ref}] {issue.message}"


def failure_code(error: BaseException | None, fallback: str) -> str:
    """只信任登记过的异常码，文件名、驱动报错等不得传播到用户界面。"""
    if isinstance(error, OSError):
        if error.errno == errno.ENOSPC or getattr(error, "winerror", None) == 112:
            return "computer_disk_full"
        if error.errno == errno.EADDRINUSE or getattr(error, "winerror", None) == 10048:
            return "bind_in_use"
        if isinstance(error, PermissionError):
            return "computer_permission_denied"
    code = getattr(error, "code", None)
    return code if isinstance(code, str) and code in BY_CODE else fallback
