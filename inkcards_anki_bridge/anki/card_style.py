"""墨水屏卡面用的 CSS 子集。只解析排版属性，长度统一为百分之一正文 em。"""

from __future__ import annotations

import re
from functools import lru_cache

_SIMPLE = re.compile(r"(?:[\w-]+|[.#][\w-]+)(?:[.#][\w-]+)*")
_LENGTH = re.compile(r"(\d{1,5}(?:\.\d{1,5})?|\.\d{1,5})(rem|em|px|%)?")
_WEIGHT = {"bold", "bolder", "600", "700", "800", "900"}
_INHERIT = ("size", "bold", "italic", "underline", "strike", "align", "inverse", "pre")
_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_IMPORTANT = re.compile(r"!\s*important\s*$")


class TooComplex(ValueError):
    """模板超出结构预算时拒绝导出，防止隐藏内容退回可见正文。"""


def length(value, em, default=0):
    match = _LENGTH.fullmatch(value)
    if not match:
        return default
    number, unit = match.groups()
    scale = {"%": em / 100, "em": em, "rem": 100, "px": 100 / 16}.get(unit, 1)
    return min(800, round(float(number) * scale))


def declarations(raw):
    normal, important = {}, {}
    for item in _COMMENT.sub("", raw).lower().split(";"):
        key, colon, value = item.partition(":")
        value, priority = _IMPORTANT.subn("", value)
        result = important if priority else normal
        value = value.strip()
        key = key.strip()
        if not colon or not value:
            continue
        if key == "font":
            for word in value.split():
                if word in _WEIGHT:
                    result["font-weight"] = word
                elif word == "italic":
                    result["font-style"] = word
                elif _LENGTH.fullmatch(word.split("/")[0]):
                    result["font-size"] = word.split("/")[0]
                    break
        elif key in ("margin", "padding"):
            parts = value.split()
            result[key + "-top"] = parts[0]
            result[key + "-bottom"] = parts[2] if len(parts) > 2 else parts[0]
        else:
            result[key] = value
    return normal, important


def selector_path(selector):
    """从右往左匹配后代和直接子元素，忽略超出子集的整条选择器。"""
    parts = selector.replace(">", " > ").split()
    groups = []
    direct = False
    for part in reversed(parts):
        if part == ">" and groups and not direct:
            direct = True
        elif _SIMPLE.fullmatch(part) and len(groups) < 6:
            groups.append((tuple(re.findall(r"[.#]?[\w-]+", part)), direct))
            direct = False
        else:
            return None
    return groups if groups and not direct else None


@lru_cache(maxsize=16)
def rules(css):
    # 有界缓存只复用模板样式。媒体查询交给设备根据实际字宽决定是否换栏。
    css = _COMMENT.sub("", css)
    result = []
    depth = start = 0
    for pos, ch in enumerate(css):
        if ch == "{":
            if not depth:
                selectors = css[start:pos]
                start = pos + 1
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth:
                continue
            values = declarations(css[start:pos])
            start = pos + 1
            for selector in selectors.split(","):
                path = selector_path(selector)
                if not path:
                    continue
                tags = sum(group[0][0] not in ".#" for group, _ in path)
                specificity = (selector.count("#"), selector.count("."), tags)
                if len(result) >= 256:
                    raise TooComplex()
                result.append((specificity, path, values))
    return sorted(result, key=lambda row: row[0])


def matches(path, ancestry):
    if not all(token in ancestry[-1] for token in path[0][0]):
        return False
    i = len(ancestry) - 2
    for group, direct in path[1:]:
        while i >= 0 and not all(token in ancestry[i] for token in group):
            if direct:
                return False
            i -= 1
        if i < 0:
            return False
        i -= 1
    return True


def compute(tag, attrs, parent, ancestry, sheet):
    css, important = {}, {}
    for _, path, values in sheet:
        if matches(path, ancestry):
            css.update(values[0])
            important.update(values[1])
    if "style" in attrs:
        inline, priority = declarations(attrs["style"])
        css.update(inline)
        important.update(priority)
    css.update(important)
    style = {key: parent[key] for key in _INHERIT if key in parent}
    em = parent.get("size", 100)
    heading = tag in ("h1", "h2", "h3", "h4", "h5", "h6")
    if heading or tag in ("strong", "b", "th"):
        style["bold"] = True
    if tag in ("em", "i"):
        style["italic"] = True
    if tag in ("u", "ins"):
        style["underline"] = True
    if tag in ("del", "strike", "s"):
        style["strike"] = True
    if tag in ("pre", "textarea") or css.get("white-space") in ("pre", "pre-wrap"):
        style["pre"] = True
    if "font-weight" in css:
        style["bold"] = css["font-weight"] in _WEIGHT
    if "font-style" in css:
        style["italic"] = css["font-style"] in ("italic", "oblique")
    deco = css.get("text-decoration", css.get("text-decoration-line", ""))
    if deco:
        style["underline"] = "underline" in deco
        style["strike"] = "line-through" in deco
    default = {"h1": 200, "h2": 160, "h3": 130, "small": 82, "big": 120}.get(tag, em)
    size = max(60, min(300, length(css.get("font-size", ""), em, default)))
    style["size"] = size
    align = css.get(
        "text-align", attrs.get("align", "center" if tag == "center" else "")
    )
    if align in ("left", "center", "right"):
        style["align"] = align
    background = css.get("background-color", css.get("background", "")).replace(" ", "")
    if background in ("black", "#000", "#000000", "rgb(0,0,0)"):
        style["inverse"] = True
    elif background in ("white", "#fff", "#ffffff", "rgb(255,255,255)"):
        style["inverse"] = False
    display = css.get("display", "")
    style["hidden"] = "hidden" in attrs or css.get("visibility") in (
        "hidden",
        "collapse",
    )
    style["display"] = display
    if display == "flex" and css.get("flex-direction", "row") == "row":
        style["gap"] = length(css.get("column-gap", css.get("gap", "")), size)
        align = {"center": "center", "flex-end": "right", "end": "right"}.get(
            css.get("justify-content")
        )
        if align:
            style["align"] = align
    if display == "grid":
        column = css.get("grid-template-columns", "").split()
        if len(column) == 2:
            style["indent"] = length(column[0], size, 350) + length(
                css.get("gap", ""), size
            )
    border = css.get("border-top", css.get("border", ""))
    style["rule"] = tag == "hr" or bool(border and border not in ("0", "none", "0px"))
    for side in ("top", "bottom"):
        style[side] = sum(
            length(css.get(key + "-" + side, ""), size) for key in ("margin", "padding")
        )
    return style
