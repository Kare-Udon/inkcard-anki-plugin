"""原生卡面渲染后的结构、隐藏范围与旧设备回退。"""

import dataclasses
import json
from types import SimpleNamespace

import pytest

from inkcards_anki_bridge.anki.adapter_260801 import Anki260801Adapter
from tests.test_anki_adapter_v2 import FakeCard


@pytest.fixture
def export(tmp_path):
    col = SimpleNamespace(media=SimpleNamespace(dir=lambda: str(tmp_path)))
    adapter = Anki260801Adapter(
        collection_provider=lambda: col,
        profile_provider=lambda: "rich-test",
        profile_identity="rich-test",
        anki_version="26.9.4",
        anki_build="c06370ff",
    )

    def snapshot(answer, question="Q"):
        value, reasons = adapter._card_snapshot(
            FakeCard(11, 10, 2, 12, question=question, answer=answer), col
        )
        assert value and not reasons
        return value.to_dict()

    return snapshot


def hint(name, text, key="j97"):
    return (
        f'<a class="other hint" onclick="return {key}()" href="#">{name}</a>\n'
        f'<div id="{key}" class=hint style="display: none">{text}</div>'
    )


def test_hide_before_fallback_and_omit_unsafe_data(export):
    card = export(
        "<style>.gone{display:none}</style><div class=gone>秘密</div>"
        "<span hidden>隐藏</span>正文<script>alert(9)</script>"
        + hint("例句", "<b>答案</b>")
        + hint("更多", "其他", "x12")
    )
    block = card["answer_blocks"][0]
    for plain in (card["answer"], block["text"]):
        assert "正文" in plain and "例句" in plain
        assert "答案" not in plain and "其他" not in plain
    rows = block["rich"]
    assert [r["hint"] for r in rows if "hint" in r] == [1, 2]
    assert [r["when"] for r in rows if "when" in r] == [1, 2]
    raw = json.dumps(card, ensure_ascii=False)
    assert all(s not in raw for s in ("onclick", "秘密", "隐藏", "j97", "x12", "alert"))


def test_structural_css_ruby_and_draw_styles(export):
    html = """<style>
    .sample .head {display:flex;gap:.8em}
    .sample strong {background:#000;color:white}
    .sample .word {text-align:center;font:bold 2.3em/1.6 serif}
    .sample .eg {display:grid;grid-template-columns:3.6em 1fr;gap:.6em;border-top:1px solid}
    </style><div class=sample>
    <div class=head><strong>分类</strong>场景</div>
    <div class=word>目标</div>
    <div class=eg><div>例句</div><div><div><ruby>辺<rp>(</rp><rt>へん</rt><rp>)</rp></ruby>に</div>
    <div><em><u><del>译文</del></u></em></div></div></div></div>"""
    card = export("答", html)
    rows = card["question_blocks"][0]["rich"]
    assert rows[0]["runs"][0]["inverse"]
    assert rows[1]["align"] == "center"
    assert rows[1]["runs"][0]["size"] == 230 and rows[1]["runs"][0]["bold"]
    assert rows[2]["label"]["text"] == "例句" and rows[2]["rule"]
    assert rows[2]["runs"][0]["ruby"] == "へん"
    assert rows[2]["indent"] == rows[3]["indent"] == 420
    assert all(rows[3]["runs"][0][k] for k in ("italic", "underline", "strike"))
    assert "へん" not in card["question"]


def test_native_hints_do_not_depend_on_generated_ids(export):
    assert export(hint("查看", "展开", "a")) == export(hint("查看", "展开", "b"))


def test_mixed_media_does_not_bypass_visibility(export, tmp_path):
    from PIL import Image

    Image.new("1", (12, 12), 1).save(tmp_path / "visible.png")
    card = export("<img src=visible.png>" + hint("更多", "隐藏文字[sound:name.mp3]"))
    assert "隐藏文字" not in card["answer"]
    rows = card["answer_blocks"][0]["rich"]
    assert rows[0]["image"]["type"] == "image" and card["media_assets"]
    assert "name.mp3" not in str(rows)
    assert all(r.get("when") == 1 for r in rows[2:])


def test_no_change_to_plain_and_ordinary_media(export):
    card = export("<p>一<br>二</p>", "abc")
    assert "answer_blocks" not in card and card["answer"] == "一\n二"
    card = export("正文[sound:x.mp3]")
    assert not any("rich" in b for b in card["answer_blocks"])


def test_unpaired_hint_body_stays_hidden(export):
    data = export("保留<div class=hint style='display:none'>不可见</div>")
    assert "不可见" not in str(data)


def test_class_only_css_and_plain_other_side(export):
    data = export(
        "<style>.term{font-size:1.8em;text-align:center;font-weight:700}</style>"
        '<div class="term">猫</div>',
        "第一行<br><br>第三行",
    )
    assert data["question"] == data["question_blocks"][0]["text"] == "第一行\n\n第三行"
    row = data["answer_blocks"][0]["rich"][0]
    assert row["align"] == "center" and row["runs"][0] == {
        "text": "猫",
        "size": 180,
        "bold": True,
    }


def test_no_hidden_or_audio_fragments_in_ruby_or_label(export):
    card = export(
        "<style>.gone {display: none !important}</style>"
        "<ruby>読<span hidden>不可见</span><rt>よ<span class=gone>不可见</span></rt></ruby>"
        + hint("例句<span hidden>不可见</span>[sound:private.mp3]", "补充")
    )
    raw = str(card)
    assert "不可见" not in raw and "private.mp3" not in raw
    assert card["answer_blocks"][0]["rich"][0]["runs"][0] == {
        "text": "読",
        "ruby": "よ",
    }


def test_hidden_parent_and_embedded_css_rule(export):
    data = export(
        "<style>.parent > .omit{display: none !important} .omit{display:block}</style>"
        '<div class=parent>正文<div class=omit style="display:inline">不可见</div></div>'
        '<div style="display: /*样式*/ none">不可见</div>'
        "<div hidden>" + hint("不可见", "不可见") + "</div>"
        '<div class=hint style="display:none">不可见</div>'
    )
    assert "不可见" not in str(data)


def test_hidden_button_and_empty_hint_are_not_rendered(export):
    data = export(
        "正文"
        + hint("不可见", "不可见").replace("<a ", "<a hidden ")
        + hint("空入口", "<span hidden>不可见</span>")
    )
    assert "不可见" not in str(data) and "空入口" not in str(data)


@pytest.mark.parametrize(
    "body", ["<br>", "<div><br></div>", "&nbsp;　", "<span>\u200b</span><br>"]
)
def test_hint_with_only_editor_placeholders_is_omitted(export, body):
    data = export("正文" + hint("空入口", body) + hint("有内容", "后续", "next"))
    assert "空入口" not in str(data)
    assert data["answer"] == "正文\n有内容"
    rows = data["answer_blocks"][0]["rich"]
    assert len(rows) == 3 and rows[1]["hint"] == rows[2]["when"]


def test_table_cells_reuse_example_columns_and_keep_boundaries(export):
    data = export(
        "<table><tr><th>读音</th><td><ruby>辺<rt>へん</rt></ruby></td></tr>"
        "<tr><td>一</td><td>二</td><td>三</td></tr></table>"
    )
    rows = data["answer_blocks"][0]["rich"]
    assert rows[0]["label"] == {"text": "读音", "bold": True}
    assert rows[0]["indent"] > 0 and rows[0]["runs"][0]["ruby"] == "へん"
    assert data["answer"] == "读音 辺\n一\n二\n三"


def test_table_does_not_promote_hint_or_hidden_cell(export):
    data = export(
        "<table><tr><td>读音</td><td>"
        + hint("显示", "へん")
        + "</td></tr><tr hidden><td>错</td><td>误</td></tr></table>"
    )
    assert data["answer"] == "读音\n显示"
    assert "错" not in str(data)
    assert data["answer_blocks"][0]["rich"][-1]["when"] == 1


def test_nested_hint_remains_a_separate_action(export):
    data = export(hint("展开", "甲" + hint("第二层", "乙", "x")))
    rows = data["answer_blocks"][0]["rich"]
    assert [r.get("when") for r in rows] == [None, 1, 1, 2]
    assert [r.get("hint") for r in rows] == [1, None, 2, None]
    assert data["answer"] == "展开"


def test_same_style_spans_compact_without_losing_the_hint(export):
    data = export("<b>字</b>" * 310 + hint("阅读", "よみ"))
    rows = data["answer_blocks"][0]["rich"]
    assert rows[0]["runs"] == [{"text": "字" * 310, "bold": True}]
    assert rows[1]["hint"] == rows[2]["when"] == 1


def test_large_style_only_side_preserves_plain_text_and_visible_lines(export):
    text = "题" * 4200
    data = export("<b>" + text + "</b><span hidden>不可见</span>", "第一行<br>第二行")
    assert data["answer"] == text and data["question"] == "第一行\n第二行"
    assert "question_blocks" not in data and "不可见" not in str(data)
    data = export("<div><b>内容</b></div>" * 145)
    assert data["answer"].splitlines() == ["内容"] * 145


def test_reduce_only_decorative_side_before_dropping_interactive_content(export):
    text = "问" * 3900
    value = export("答" + hint("更多", "补充内容"), "<b>" + text + "</b>")
    assert value["question"] == text and "rich" not in value["question_blocks"][0]
    assert "补充内容" not in value["answer"]
    assert value["answer_blocks"][0]["rich"][-1]["when"] == 1


def test_flex_label_spacing_and_centered_blocks(export):
    value = export(
        '<div style="display:flex;gap:.75em;justify-content:center">'
        '<div style="background-color:rgb(0,0,0)">分类</div><div>场景</div></div>'
    )
    rows = value["answer_blocks"][0]["rich"]
    assert len(rows) == 1 and rows[0]["align"] == "center"
    assert rows[0]["runs"][0]["inverse"] and rows[0]["runs"][1]["gap"] == 75
    assert value["answer"] == "分类 场景"


def test_invalid_or_overbudget_hints_never_take_the_plain_text_path():
    from inkcards_anki_bridge.anki.rich_cards import TooComplex, extract_rich

    with pytest.raises(TooComplex):
        extract_rich("正文" + hint("展开", "<div>不应作为可见正文</div>" * 135), None)
    with pytest.raises(TooComplex):
        extract_rich(
            "<style>"
            + ".a{margin:0}" * 256
            + ".off{display:none}</style><div class=off>隐藏</div>",
            None,
        )


def test_hidden_media_stays_in_snapshot_without_showing_in_fallback(export, tmp_path):
    from PIL import Image

    from inkcards_anki_bridge.services.snapshot_files import SnapshotFilesService
    from inkcards_anki_bridge.services.snapshots import SnapshotService
    from inkcards_anki_bridge.storage import ProfileStore
    from tests.test_media_index import records
    from tests.test_snapshot_files import make_snapshot

    Image.new("1", (120, 50), 1).save(tmp_path / "sample.png")
    value = export("正文" + hint("图例", '<img src="sample.png" width="60">'))
    snapshot = make_snapshot([value])
    card = dataclasses.replace(
        snapshot.cards[0],
        question_blocks=tuple(value["question_blocks"]),
        answer_blocks=tuple(value["answer_blocks"]),
        media_assets=tuple(value["media_assets"]),
    )
    store = ProfileStore(tmp_path / "bridge", profile_id="profile-a")
    frozen = SnapshotService(store).publish(
        dataclasses.replace(snapshot, cards=(card,)), scope_id="deck", generation=0
    )
    manifest = SnapshotFilesService(store)._prepare_snapshot(
        store.get_snapshot(frozen.snapshot_id)
    )
    assert manifest["format"] == 7 and manifest["metadata"]["media_indexes"]
    data = records(store, frozen.snapshot_id)[card.card_id]
    block = data["answer_blocks"][0]
    assert data["answer"] == block["text"] == "正文\n图例"
    row = block["rich"][-1]
    assert row["when"] == 1 and row["image"]["display_width"] == 60
    assert row["image"]["id"] and "file" not in row["image"]
    assert "sample.png" not in str(data) and "onclick" not in str(data)
