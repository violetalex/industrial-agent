"""解析 CMG STARS 关键字字典文件（如 st202110.key）。

该文件是 STARS 最权威的关键字清单来源：每个关键字一行式定义，带
类型 / 默认值 / min / max / 选项 / 量纲 / 数组标记 / SHORT_NAME 人类标题。

本模块把它解析成统一的 keyword 记录（dict），供 StarsAdapter 与
手册 HTML（类别 + 说明）合并成 FunctionNode。
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional

# —— 关键字定义的「起始」指令：遇到这些才结束上一个、开始一个新的 ——
_KEYWORD_STARTERS = {
    "SIMPLEKW", "MULSIMPLEKW",
    "GRARRAY", "SPARRAY", "GEOGRARRAY", "GEOSPARRAY",
    "KEYWORD", "SUBKEY", "BEGIN-GROUP", "END-GROUP",
    "SUB_REAL", "SUB_INTEGER", "SUB_STRING", "SUB_KEYWORD",
}

# —— 允许的类型 ——
_SIMPLE_TYPES = {"REAL", "INTEGER", "STRING", "KEYWORD"}

# —— KEYWORD 起始行里这些 token 是修饰符/子指令，不是关键字名 ——
_KEYWORD_NONAME = {
    "OPTIONAL", "REQUIRED", "SIMPLE_OPTIONS", "SIMPLE_VALUES", "SIMPLE_DIMENSIONS",
    "SUBKEYWORD", "NO_VALUE", "VALUE_OPTIONAL", "MULTI_INSTANCE_ACCUMULATE",
}

# —— 修饰指令（挂在当前关键字上）——
_MODIFIERS = {
    "SIMPLE_VALUES", "SIMPLE_OPTIONS", "SIMPLE_DIMENSIONS",
    "REPLACEKW", "REC_OK", "NO_GUI", "NO_VALUE", "VALUE_OPTIONAL",
    "MULTI_INSTANCE_ACCUMULATE", "REQUIRED",
    "KWORVALUE", "SUB_KWORVALUE", "KWWITHVALUES", "SUBKW",
    "AIQUAL", "READOPTS", "EQUALSI", "PROPDIR", "INITVAL", "INTPROP",
    "PART_BLD", "PART_SIM", "REQ_PHASES", "IMEX_TO_STARS_SIFKEY",
    "ALL_SECTIONS", "FILLIN",
}

_SHORT_NAME_RE = re.compile(r'SHORT_NAME\s+"([^"]*)"', re.IGNORECASE)
_KW_RE = re.compile(r'REPLACEKW\s+(\S+)', re.IGNORECASE)


def _norm_kw(name: str) -> str:
    """归一化关键字名：去 *、大写、加回 *。"""
    name = name.strip().lstrip("*").upper()
    return f"*{name}" if name else name


def _parse_simple_values(tokens: List[str]) -> Dict:
    """SIMPLE_VALUES MIN x MAX y DEFAULT z FILLIN w —— 全部在一行。

    兼容三种写法：`MIN 1`、`MIN = 1`、`MIN=1`。
    """
    out: Dict[str, Optional[str]] = {"min": None, "max": None, "default": None, "fillin": None}
    # 归一化：丢弃独立的 '='，把 `KEY=VALUE` 拆成 KEY + VALUE
    flat: List[str] = []
    for tok in tokens:
        if tok == "=":
            continue
        if "=" in tok and not tok.startswith("="):
            k, _, v = tok.partition("=")
            flat.append(k)
            if v:
                flat.append(v)
        else:
            flat.append(tok)
    i = 0
    while i < len(flat):
        t = flat[i].upper()
        if t in ("MIN", "MAX", "DEFAULT", "FILLIN") and i + 1 < len(flat):
            out[t.lower()] = flat[i + 1]
            i += 2
        else:
            i += 1
    return out


def parse_key_file(path: str) -> List[Dict]:
    """解析 .key 文件，返回 keyword 记录列表。"""
    records: List[Dict] = []
    current: Optional[Dict] = None
    section = ""

    def _flush() -> None:
        nonlocal current
        if current is not None:
            if current.get("keyword"):
                records.append(current)
            current = None

    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            line = raw.rstrip("\n").rstrip("\r")
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("**"):
                # 章节标题：** xxx
                sec = stripped.lstrip("*").strip()
                if sec:
                    section = sec
                continue
            if stripped.startswith("??") or stripped.startswith("//"):
                continue

            tokens = stripped.split()
            head = tokens[0].upper()

            if head in _KEYWORD_STARTERS:
                _flush()
                current = {"keyword": None, "section": section, "raw": stripped}
                if head == "SIMPLEKW":
                    # SIMPLEKW <TYPE> <KW> [REQUIRED] [SHORT_NAME "..."]
                    if len(tokens) >= 3 and tokens[1].upper() in _SIMPLE_TYPES:
                        current["type"] = tokens[1].upper()
                        current["keyword"] = _norm_kw(tokens[2])
                    elif len(tokens) >= 2:
                        current["type"] = "UNKNOWN"
                        current["keyword"] = _norm_kw(tokens[1])
                    current["required"] = any(t.upper() == "REQUIRED" for t in tokens)
                    m = _SHORT_NAME_RE.search(stripped)
                    current["title"] = m.group(1) if m else ""
                elif head == "MULSIMPLEKW":
                    if len(tokens) >= 2:
                        current["type"] = "MULTI"
                        current["keyword"] = _norm_kw(tokens[1])
                    m = _SHORT_NAME_RE.search(stripped)
                    current["title"] = m.group(1) if m else ""
                elif head in ("GRARRAY", "SPARRAY", "GEOGRARRAY", "GEOSPARRAY"):
                    current["type"] = "ARRAY"
                    current["array_kind"] = head
                    if len(tokens) >= 2:
                        current["keyword"] = _norm_kw(tokens[1])
                elif head == "KEYWORD" and len(tokens) >= 2:
                    current["type"] = "GROUP"
                    n1 = tokens[1].upper()
                    if n1 == "SUBKEYWORD" and len(tokens) >= 3:
                        # KEYWORD SUBKEYWORD KH_TYPE OPTIONAL → 真实子关键字 KH_TYPE
                        current["keyword"] = _norm_kw(tokens[2])
                    elif n1 in _KEYWORD_NONAME:
                        # KEYWORD OPTIONAL SIMPLE_OPTIONS ... → 修饰符打头，非关键字定义
                        current["keyword"] = None
                        current["skip"] = True
                    else:
                        current["keyword"] = _norm_kw(tokens[1])
                elif head == "SUBKEY" and len(tokens) >= 2:
                    current["type"] = "SUBKEY"
                    current["keyword"] = _norm_kw(tokens[1])
                elif head in ("SUB_REAL", "SUB_INTEGER", "SUB_STRING", "SUB_KEYWORD"):
                    # 子关键字：SUB_REAL SUBKW STG  → 类型 REAL，关键字 *STG
                    current["type"] = head.split("_", 1)[1]
                    current["sub_keyword"] = True
                    up = [t.upper() for t in tokens]
                    if "SUBKW" in up:
                        idx = up.index("SUBKW") + 1
                        if idx < len(tokens):
                            current["keyword"] = _norm_kw(tokens[idx])
                elif head == "BEGIN-GROUP":
                    current["type"] = "BEGIN-GROUP"
                    if len(tokens) >= 2:
                        current["keyword"] = _norm_kw(tokens[1])
                elif head == "END-GROUP":
                    current["type"] = "END-GROUP"
                continue

            if current is None:
                # 不在任何关键字定义里（如文件头的默认限定词列表），跳过
                continue

            # —— 修饰指令 ——
            if head == "SIMPLE_VALUES":
                current.update(_parse_simple_values(tokens[1:]))
            elif head == "SIMPLE_OPTIONS":
                current.setdefault("options", []).extend(tokens[1:])
            elif head == "SIMPLE_DIMENSIONS":
                current.setdefault("dimensions", []).extend(tokens[1:])
            elif head == "REPLACEKW":
                m = _KW_RE.search(stripped)
                if m:
                    current["replaced_by"] = _norm_kw(m.group(1))
                else:
                    current["replaced_by"] = None
            elif head in ("NO_GUI", "NO_VALUE", "VALUE_OPTIONAL", "REC_OK",
                          "MULTI_INSTANCE_ACCUMULATE", "INTPROP", "PART_BLD",
                          "PART_SIM", "ALL_SECTIONS"):
                current.setdefault("flags", []).append(head)
            elif head in ("AIQUAL", "READOPTS", "REQ_PHASES", "EQUALSI",
                          "PROPDIR", "INITVAL", "IMEX_TO_STARS_SIFKEY"):
                # 数组限定词：AIQUAL [list] / INITVAL v / EQUALSI kw ...
                current.setdefault("array_mods", {})[head] = tokens[1:] if len(tokens) > 1 else []
            elif head in ("KWORVALUE", "SUB_KWORVALUE", "KWWITHVALUES", "SUBKW", "FILLIN"):
                current.setdefault("sub_defs", []).append(stripped)
            # 其余未知行忽略，不报错（文件里还有默认列表等自由文本）

    _flush()
    return records


def summarize(records: List[Dict]) -> Dict:
    """统计：类型分布、数组种类、有默认值/选项的关键字数量。"""
    from collections import Counter
    type_cnt = Counter(r.get("type", "?") for r in records)
    array_cnt = Counter(r.get("array_kind", "") for r in records if r.get("type") == "ARRAY")
    with_default = sum(1 for r in records if r.get("default") is not None)
    with_options = sum(1 for r in records if r.get("options"))
    return {
        "total": len(records),
        "by_type": dict(type_cnt),
        "by_array_kind": dict(array_cnt),
        "with_default": with_default,
        "with_options": with_options,
    }
