"""将 Anki 已渲染的 HTML 转成安全、可分页的原生绘制数据。"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from itertools import groupby

from .card_style import TooComplex, compute, rules

AUDIO_TOKEN_RE = re.compile(r"\[sound:[^\]]+\]|\[anki:play:[qa]:\d+\]", re.IGNORECASE)
_VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}
_IGNORE = {"script", "style", "template", "noscript", "rp", "iframe", "svg"}
_BLOCK = {
    "div",
    "p",
    "section",
    "article",
    "header",
    "footer",
    "aside",
    "main",
    "blockquote",
    "li",
    "ul",
    "ol",
    "pre",
    "center",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "td",
    "th",
    "tr",
    "table",
}
_FEATURE = re.compile(
    r"<(?:table|ruby|b|strong|em|i|u|ins|del|s|strike|h[1-6]|center|small|big)\b"
    r"""|<[a-z][^<>]*\s(?:hidden\b|style\s*=|align\s*=|class\s*=\s*["']?[^<>"']*\bhint\b)"""
    r"|(?:display\s*:\s*(?:flex|grid|none)|visibility\s*:\s*(?:hidden|collapse))",
    re.IGNORECASE,
)
_SPACE = re.compile(r"[\t\n\r\f ]+")
_FLAGS = ("bold", "italic", "underline", "strike", "inverse")


def wants_rich(html):
    if _FEATURE.search(html):
        return True
    # 仅携带 Anki 默认 .card 字体的普通文本继续使用原路径。
    return bool(
        re.search(r"<style\b", html, re.IGNORECASE)
        and (
            re.search(r"<[a-z][^<>]*\sclass\s*=", html, re.IGNORECASE)
            or re.search(
                r"(?:#[\w-]+|\b(?:div|p|span|section))\s*\{", html, re.IGNORECASE
            )
        )
    )


class Element:
    def __init__(self, tag, attrs):
        self.tag = tag
        self.attrs = attrs
        self.children = []
        self.tokens = {tag, "#" + attrs.get("id", "")}
        self.tokens.update("." + c for c in attrs.get("class", "").split())


class Document(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = Element("body", {"class": "card"})
        self.stack = [self.root]
        self.styles = []
        self.count = 0
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.count += 1
        if self.count > 1024 or len(self.stack) > 40:
            raise TooComplex()
        node = Element(
            tag,
            {
                k: v or ""
                for k, v in attrs
                if k in ("class", "id", "style", "align", "hidden", "src", "width")
            },
        )
        self.stack[-1].children.append(node)
        if tag not in _VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if self.stack[-1].tag == "style":
            self.styles.append(data)
        elif self.stack[-1].tag not in _IGNORE:
            self.stack[-1].children.append(data)


def run(text, style):
    item = {"text": text}
    if style.get("size", 100) != 100:
        item["size"] = style["size"]
    for key in _FLAGS:
        if style.get(key):
            item[key] = True
    return item


def plain(row):
    if "image" in row:
        return "[图片]"
    label = row["label"]["text"] + " " if "label" in row else ""
    return label + "".join(
        (" " if r.get("gap") else "") + r["text"] for r in row["runs"]
    )


def merge_runs(pending):
    # 编辑器常给每个字单独包一层 span。同一行内相同样式可以一次测量和绘制。
    def key(item):
        if item.get("ruby") or item.get("inverse"):
            return id(item)
        return tuple((k, v) for k, v in item.items() if k != "text")

    for _, group in groupby((r for r in pending if r["text"]), key):
        items = list(group)
        if len(items) > 1:
            items[0]["text"] = "".join(item["text"] for item in items)
        yield items[0]


class Composer:
    def __init__(self, document, collection):
        self.collection = collection
        self.sheet = rules("\n".join(document.styles))
        self.rows = []
        self.pending = []
        self.assets = {}
        self.hints = 0
        self.audio = False
        self.meaningful = False
        self.visit(document.root, {}, [])

    def inline_text(self, node, parent, ancestry):
        """标签和注音也要遵守正文可见性，忽略声音文件名和脚本。"""
        if isinstance(node, str):
            if AUDIO_TOKEN_RE.search(node):
                self.audio = True
            return AUDIO_TOKEN_RE.sub("[音频不可播放]", node)
        if node.tag in _IGNORE or node.tag in ("audio", "video", "object"):
            return ""
        path = ancestry + [node.tokens]
        style = compute(node.tag, node.attrs, parent, path, self.sheet)
        if style["hidden"] or style["display"] == "none":
            return ""
        return "".join(self.inline_text(child, style, path) for child in node.children)

    def flush(self, style, force=False):
        if self.pending and not style.get("pre"):
            self.pending[0]["text"] = self.pending[0]["text"].lstrip(" ")
            self.pending[-1]["text"] = self.pending[-1]["text"].rstrip(" ")
        runs = list(merge_runs(self.pending))
        self.pending = []
        if not runs and not force:
            return
        row = {"runs": runs or [{"text": ""}]}
        if style.get("align") in ("center", "right"):
            row["align"] = style["align"]
        self.rows.append(row)

    def add_text(self, text, style):
        if style.get("pre"):
            text = text.replace("\r\n", "\n").replace("\r", "\n")
        else:
            text = _SPACE.sub(" ", text)
        for i, part in enumerate(AUDIO_TOKEN_RE.split(text)):
            if i:
                self.audio = True
                self.pending.append(run("[音频不可播放]", style))
            for n, line in enumerate(part.split("\n")):
                if n:
                    self.flush(style, True)
                if line:
                    self.pending.append(run(line, style))
                    if line.strip():
                        self.meaningful = True

    def media(self, node, style):
        from .media_lab import Blocks

        if node.tag == "audio":
            self.audio = True
            self.pending.append(run("[音频不可播放]", style))
            return
        self.flush(style)
        parser = Blocks(self.collection)
        parser.handle_starttag(node.tag, list(node.attrs.items()))
        parser.flush()
        for block in parser.blocks:
            if block["type"] == "image":
                self.meaningful = True
                self.rows.append({"image": block})
            else:
                self.rows.append({"runs": [run(block["text"].strip(), style)]})
        self.assets.update(parser.assets)

    def children(self, node, style, path):
        # 原生 Anki 生成相邻入口与隐藏 div，编号只在这一个卡面有效。
        items = node.children
        i = 0
        while i < len(items):
            child = items[i]
            i += 1
            if isinstance(child, str):
                self.add_text(child, style)
                if "gap" in style:
                    self.flush(style)
                continue
            if child.tag == "a" and ".hint" in child.tokens:
                while (
                    i < len(items)
                    and isinstance(items[i], str)
                    and not items[i].strip()
                ):
                    i += 1
                body = items[i] if i < len(items) else None
                if (
                    isinstance(body, Element)
                    and body.tag == "div"
                    and ".hint" in body.tokens
                ):
                    i += 1
                    child_style = compute(
                        child.tag, child.attrs, style, path + [child.tokens], self.sheet
                    )
                    if child_style["hidden"] or child_style["display"] == "none":
                        continue
                    self.flush(style)
                    start = len(self.rows)
                    self.hints += 1
                    number = self.hints
                    self.visit(body, style, path, reveal=True)
                    # 编辑器可能为清空的字段保留换行、空格或零宽占位符。
                    rows = self.rows[start:]
                    if not any(
                        plain(row).replace("\u200b", "").strip() for row in rows
                    ):
                        del self.rows[start:]
                        continue
                    for row in rows:
                        row.setdefault("when", number)
                    label = (
                        _SPACE.sub(" ", self.inline_text(child, style, path)).strip()
                        or "提示"
                    )
                    self.rows.insert(
                        start,
                        {"hint": number, "runs": [{"text": label, "bold": True}]},
                    )
                    continue
            self.visit(child, style, path)
            if "gap" in style:
                self.flush(style)

    def flex(self, start, style):
        # 仅合并由文字组成的横排。不把独立提示、图片或条件行合入可见行。
        rows = self.rows[start:]
        if not 2 <= len(rows) <= 16 or any(
            row.keys() - {"runs", "align", "before", "after"} for row in rows
        ):
            return
        combined = {"runs": []}
        for row in rows:
            if combined["runs"]:
                row["runs"][0]["gap"] = style["gap"]
            combined["runs"].extend(row["runs"])
        if style.get("align") in ("center", "right"):
            combined["align"] = style["align"]
        self.rows[start:] = [combined]

    def visit(self, node, parent, ancestry, reveal=False):
        tag = node.tag
        if tag in _IGNORE:
            return
        path = ancestry + [node.tokens]
        style = compute(tag, node.attrs, parent, path, self.sheet)
        if style["hidden"] or (style["display"] == "none" and not reveal):
            return
        if tag == "br":
            self.flush(parent, True)
            return
        if tag in ("img", "audio", "video", "object", "embed", "source"):
            self.media(node, style)
            return
        if tag == "ruby":
            base = ""
            for part in node.children:
                value = self.inline_text(part, style, path)
                if isinstance(part, Element) and part.tag == "rt":
                    if base.strip():
                        item = run(base.strip(), style)
                        if value.strip():
                            item["ruby"] = _SPACE.sub(" ", value).strip()
                        self.pending.append(item)
                        self.meaningful = True
                    base = ""
                else:
                    base += value
            if base:
                self.add_text(base, style)
            return
        block = (
            tag in _BLOCK
            or tag == "body"
            or style["display"] in ("block", "grid", "flex")
        )
        if block:
            self.flush(parent)
        start = len(self.rows)
        self.children(node, style, path)
        if not block:
            return
        self.flush(style)
        if tag == "hr":
            self.rows.append({"runs": [{"text": ""}]})
        if start == len(self.rows):
            return
        if "gap" in style:
            self.flex(start, style)
        # 两个单行单元格沿用例句的标签列。复杂表格保留单元格边界和阅读顺序。
        if tag == "tr" and len(self.rows) == start + 2:
            cells = [c for c in node.children if isinstance(c, Element)]
            if len(cells) == 2 and all(c.tag in ("th", "td") for c in cells):
                style.setdefault("indent", 420)
        if style.get("indent") and len(self.rows) > start + 1:
            label = self.rows[start].get("runs", [])
            if (
                len(label) == 1
                and 0 < len(label[0]["text"]) <= 8
                and "ruby" not in label[0]
                and all(
                    "hint" not in row and "when" not in row and "runs" in row
                    for row in self.rows[start : start + 2]
                )
            ):
                self.rows.pop(start)
                self.rows[start]["label"] = label[0]
                for row in self.rows[start:]:
                    row["indent"] = style["indent"]
        first = self.rows[start]
        if style["rule"]:
            first["rule"] = True
        if style["top"]:
            first["before"] = first.get("before", 0) + style["top"]
        if style["bottom"]:
            last = self.rows[-1]
            last["after"] = last.get("after", 0) + style["bottom"]


def decorative(rows):
    return not any("image" in row or "hint" in row or "when" in row for row in rows)


def fit_record(question, answer, front, back):
    """先去掉重复的样式数据。保留图文、可揭示内容和完整正文。"""

    def fits(*parts):
        # 32 KiB 文本记录还需容纳字段名和卡片身份。
        return (
            len(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode())
            <= 32000
        )

    if fits(question, answer, front, back):
        return front, back

    def lighter(blocks):
        if len(blocks) == 1 and "rich" in blocks[0] and decorative(blocks[0]["rich"]):
            return [{"type": "text", "text": blocks[0]["text"]}]
        return blocks

    front, back = lighter(front), lighter(back)
    if all(
        len(b) == 1 and set(b[0]) == {"type", "text"} for b in (front, back)
    ) and fits(question, answer):
        return None, None
    if fits(question, answer, front, back):
        return front, back
    raise TooComplex()


def extract_rich(html, collection):
    if len(html) > 131072:
        raise TooComplex()
    composer = Composer(Document(html), collection)
    rows = composer.rows
    visible = "\n".join(
        plain(row)
        for row in rows
        if "when" not in row and not (row.get("rule") and not plain(row))
    ).strip("\n")
    # 旧版设备仍看得懂 text 块，但不会误把隐藏段落展示为正文。
    blocks = [{"type": "text", "text": visible, "rich": rows}] if visible else []
    if len(rows) > 128 or sum(len(r.get("runs", [])) for r in rows) > 256:
        if not decorative(rows):
            raise TooComplex()
        if blocks:
            del blocks[0]["rich"]
    return blocks, list(composer.assets.values()), composer.audio, composer.meaningful
