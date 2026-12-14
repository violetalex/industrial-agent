"""解析 STARS 手册 HTML（每个关键字一页）→ 类别 + 关键字 + 用途 + 定义。

手册页结构（MadCap Flare WebHelp）：
  <title>Project Main Title (Optional) *TITLE1, *TITLE2 ...</title>
  <h2>Project Main Title <span class="keyword">*TITLE1</span> ...</h2>
  <h3>PURPOSE:</h3>  <p>...</p>
  <h3>FORMAT:</h3>   <table>...<span class="keyword">*TITLE1</span>...</table>
  <h3>DEFINITIONS:</h3> <dl><dt>*TITLE1</dt><dd>...</dd>...</dl>
  <h3>其它节:</h3> ...

只用 stdlib 的 html.parser，不依赖第三方库。
"""
from __future__ import annotations

import html as html_mod
import os
import re
from html.parser import HTMLParser
from typing import Dict, List, Optional, Tuple

_KW_RE = re.compile(r"\*[A-Z0-9][A-Z0-9_\-]*")


class _ManualPageParser(HTMLParser):
    """抽取一页手册的结构化文本（栈式，块级标签互不嵌套）。"""

    _BLOCK_TAGS = {"p", "dd", "dt", "li", "td", "th", "pre"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.title_parts: List[str] = []
        self.in_h2 = False
        self.h2_parts: List[str] = []
        self.in_heading = False
        self.heading = ""                    # 当前 <h3>/<h4> 标题
        self.in_keyword_span = False
        self.keyword = ""                    # 当前正在收的关键字文本
        self.keywords: List[str] = []        # 页内所有 *XXX 关键字（按出现顺序）
        self.sections: Dict[str, List[Tuple[str, str]]] = {}
        self._stack: List[Tuple[str, List[str]]] = []  # (tag, text_parts)

    # —— 标签开始 ——
    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        a = dict(attrs)
        if tag == "title":
            self.in_title = True
        elif tag == "h2":
            self.in_h2 = True
        elif tag in ("h3", "h4"):
            self.in_heading = True
            self.heading = ""
        elif tag == "span" and "keyword" in (a.get("class") or ""):
            self.in_keyword_span = True
            self.keyword = ""
        elif tag in self._BLOCK_TAGS:
            self._stack.append((tag, []))

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_h2:
            self.h2_parts.append(data)
        if self.in_heading:
            self.heading += data
        if self.in_keyword_span:
            self.keyword += data
        if self._stack:
            self._stack[-1][1].append(data)

    # —— 标签结束 ——
    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        elif tag == "h2":
            self.in_h2 = False
        elif tag in ("h3", "h4"):
            self.in_heading = False
        elif tag == "span" and self.in_keyword_span:
            self._record_keyword(self.keyword)
            self.in_keyword_span = False
            self.keyword = ""
        elif tag in self._BLOCK_TAGS:
            # 块结束前若还有未闭合的 <span class="keyword">，先把关键字收进来
            if self.in_keyword_span:
                self._record_keyword(self.keyword)
                self.in_keyword_span = False
                self.keyword = ""
            # 弹栈到匹配的块标签（容忍偶发的不规范嵌套）
            while self._stack:
                t, parts = self._stack.pop()
                if t == tag:
                    text = re.sub(r"\s+", " ", "".join(parts)).strip()
                    if text:
                        h = self.heading.strip().rstrip(":").strip().upper()
                        self.sections.setdefault(h, []).append((t, text))
                    break

    def _record_keyword(self, kw: str) -> None:
        kw = kw.strip()
        for m in _KW_RE.findall(kw):
            if m.upper() not in self.keywords:
                self.keywords.append(m.upper())


def parse_manual_page(path: str) -> Optional[Dict]:
    """解析单个 .htm 文件。非关键字页返回 None。"""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            html_text = fh.read()
    except OSError:
        return None

    p = _ManualPageParser()
    try:
        p.feed(html_text)
    except Exception:
        return None

    keywords = p.keywords
    if not keywords:
        return None

    title = html_mod.unescape("".join(p.title_parts)).strip()
    h2 = html_mod.unescape("".join(p.h2_parts)).strip()
    h2 = re.sub(r"\s+", " ", h2).strip()

    purpose = ""
    purpose_chunks = [t for (tag, t) in p.sections.get("PURPOSE", []) if tag == "p"]
    if purpose_chunks:
        purpose = " ".join(purpose_chunks)

    # DEFINITIONS：dt=关键字定义项，dd=解释。配对收集。
    definitions: List[Tuple[str, str]] = []
    pending_dt: Optional[str] = None
    for tag, text in p.sections.get("DEFINITIONS", []):
        if tag == "dt":
            if pending_dt:
                definitions.append((pending_dt, ""))
            pending_dt = text
        elif tag == "dd" and pending_dt:
            definitions.append((pending_dt, text))
            pending_dt = None
        elif tag == "dd":
            definitions.append(("", text))
    if pending_dt:
        definitions.append((pending_dt, ""))

    # 其它节作为 notes
    notes: Dict[str, str] = {}
    for heading, chunks in p.sections.items():
        if heading in ("PURPOSE", "DEFINITIONS"):
            continue
        text = " ".join(t for (tag, t) in chunks)
        if text:
            notes[heading] = text

    category = os.path.basename(os.path.dirname(path))

    # 主关键字 = 出现在 <title> 里的 *KW；无则回退到文件名前缀（仅当前缀形似关键字）
    primary = [k.upper() for k in _KW_RE.findall(title)]
    if not primary:
        stem = os.path.splitext(os.path.basename(path))[0].split("_")[0]
        if stem and re.match(r"^[A-Z0-9][A-Z0-9\-]*$", stem):
            primary = [f"*{stem.upper()}"]

    return {
        "file": os.path.basename(path),
        "category": category,
        "title": title or h2,
        "h2": h2,
        "keywords": keywords,
        "primary": primary,
        "purpose": purpose,
        "definitions": definitions,
        "notes": notes,
    }


def parse_manual_dir(manual_root: str, skip_categories=("Appendix", "Tutorial", "Introduction", "References")) -> List[Dict]:
    """遍历手册目录，返回所有关键字页的结构化记录。

    manual_root 形如 .../Manuals/2021.10/STARS/Content
    """
    records: List[Dict] = []
    for dirpath, dirnames, filenames in os.walk(manual_root):
        # 跳过资源目录
        dirnames[:] = [d for d in dirnames if d not in ("Resources", "GeneratedImages", "ImagesExt")]
        for fn in filenames:
            if not fn.lower().endswith(".htm"):
                continue
            if fn.startswith("TOC_") or fn.startswith("_") or "TOC" in fn:
                continue
            full = os.path.join(dirpath, fn)
            rec = parse_manual_page(full)
            if rec is None:
                continue
            cat = rec.get("category", "")
            if any(skip in cat for skip in skip_categories):
                continue
            records.append(rec)
    return records
