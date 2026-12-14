"""知识库：SQLite 持久化 + 离线倒排索引检索（对应架构 L1）。

不依赖第三方库：SQLite 存 FunctionNode 全量 JSON，检索用内存倒排索引
（TF-IDF 风格），中英文通吃（中文按字符 bigram，英文按词）。离线可用。
"""
from __future__ import annotations

import json
import math
import os
import re
import sqlite3
from typing import Dict, List, Optional, Tuple

from .schema import FunctionNode

_WORD_RE = re.compile(r"[A-Za-z0-9_]+")
_CJK_RE = re.compile(r"[一-鿿]")


def tokenize(text: str) -> List[str]:
    """把文本切成检索词：英文按词，中文按字符 bigram + 单字。"""
    text = text.lower()
    toks: List[str] = []
    # 英文/数字词（含 * 前缀的关键字如 *stg）
    for m in re.finditer(r"\*?[a-z0-9_]+", text):
        w = m.group(0)
        toks.append(w)
        toks.append(w.lstrip("*"))
    # 中文字符 bigram
    cjk_chars = "".join(_CJK_RE.findall(text))
    if len(cjk_chars) >= 2:
        toks.extend(cjk_chars[i:i + 2] for i in range(len(cjk_chars) - 1))
    elif len(cjk_chars) == 1:
        toks.append(cjk_chars)
    return [t for t in toks if t and len(t) > 1]


# 字段权重：越能代表「这个功能」的字段权重越高
_FIELD_WEIGHTS = {
    "keyword": 12.0,
    "aliases": 10.0,
    "title": 6.0,
    "name_zh": 6.0,
    "category": 3.0,
    "purpose": 3.0,
    "param_names": 4.0,
    "description": 1.5,
    "pitfalls": 2.0,
}


def _node_doc(node: FunctionNode) -> Dict[str, str]:
    return {
        "keyword": node.keyword,
        "aliases": " ".join(node.aliases),
        "title": node.title,
        "name_zh": node.name_zh,
        "category": node.category,
        "purpose": node.purpose,
        "param_names": " ".join(p.name for p in node.parameters),
        "description": node.description,
        "pitfalls": " ".join(p.text for p in node.pitfalls),
    }


class KnowledgeBase:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._nodes: List[FunctionNode] = []
        self._index: Dict[str, Dict[int, Dict[str, int]]] = {}  # term -> doc_idx -> field -> tf
        self._df: Dict[str, int] = {}

    # ---------- 建库 ----------
    def build(self, nodes: List[FunctionNode]) -> None:
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS functions (
                action_id TEXT PRIMARY KEY,
                software TEXT,
                category TEXT,
                keyword TEXT,
                title TEXT,
                name_zh TEXT,
                purpose TEXT,
                data_json TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_category ON functions(category)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_keyword ON functions(keyword)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_software ON functions(software)")
        conn.execute("DELETE FROM functions")
        for n in nodes:
            conn.execute(
                "INSERT INTO functions VALUES (?,?,?,?,?,?,?,?)",
                (n.action_id, n.software, n.category, n.keyword, n.title,
                 n.name_zh, n.purpose, json.dumps(n.to_dict(), ensure_ascii=False)),
            )
        conn.commit()
        conn.close()
        self._load()

    def _load(self) -> None:
        self._nodes = []
        self._index = {}
        self._df = {}
        if not os.path.exists(self.db_path):
            return
        conn = sqlite3.connect(self.db_path)
        rows = conn.execute("SELECT data_json FROM functions").fetchall()
        conn.close()
        nodes = [FunctionNode.from_dict(json.loads(r[0])) for r in rows]
        self._nodes = nodes
        for i, n in enumerate(nodes):
            doc = _node_doc(n)
            for field, text in doc.items():
                for term in tokenize(text):
                    postings = self._index.setdefault(term, {})
                    per_doc = postings.setdefault(i, {})
                    per_doc[field] = per_doc.get(field, 0) + 1  # 真实词频
        self._df = {term: len(postings) for term, postings in self._index.items()}

    # ---------- 查询 ----------
    def count(self) -> int:
        return len(self._nodes)

    def get(self, action_id: str) -> Optional[FunctionNode]:
        for n in self._nodes:
            if n.action_id == action_id:
                return n
        return None

    def stats(self) -> Dict:
        cats: Dict[str, int] = {}
        for n in self._nodes:
            cats[n.category] = cats.get(n.category, 0) + 1
        return {
            "total": len(self._nodes),
            "categories": len(cats),
            "by_category": dict(sorted(cats.items(), key=lambda kv: -kv[1])),
        }

    def list_categories(self) -> List[Dict]:
        return [
            {"category": c, "count": n}
            for c, n in sorted(self.stats()["by_category"].items(), key=lambda kv: -kv[1])
        ]

    def search(self, query: str, top_k: int = 10, software: Optional[str] = None,
               category: Optional[str] = None) -> List[Dict]:
        """离线检索：TF-IDF 打分 + 关键字精确匹配加权。"""
        if not self._nodes:
            return []
        N = len(self._nodes)
        qterms = tokenize(query)
        # 关键字精确命中：query 里出现 KW 或 *KW（同样遵守软件/分类过滤）
        # 精确关键字命中：query 里出现 KW 或 *KW（同样遵守软件/分类过滤）
        exact: set = set()
        q_l = query.lower()
        for i, n in enumerate(self._nodes):
            if software and n.software.lower() != software.lower():
                continue
            if category and n.category != category:
                continue
            bare = n.keyword.lower().lstrip("*")   # "perf"
            if bare and (bare in q_l or f"*{bare}" in q_l or bare in qterms):
                exact.add(i)

        scores: Dict[int, float] = {}
        for t in qterms:
            postings = self._index.get(t, {})
            if not postings:
                continue
            idf = math.log(1.0 + N / max(1, self._df.get(t, 1)))
            for i, fields in postings.items():
                if software and self._nodes[i].software.lower() != software.lower():
                    continue
                if category and self._nodes[i].category != category:
                    continue
                for field, tf in fields.items():
                    w = _FIELD_WEIGHTS.get(field, 1.0)
                    scores[i] = scores.get(i, 0.0) + idf * (1.0 + math.log(tf)) * w

        # 精确命中节点保证有分，并优先于其它节点排序（组内再按 TF-IDF 分）
        for i in exact:
            scores[i] = scores.get(i, 0.0)

        ranked = sorted(scores.items(), key=lambda kv: (0 if kv[0] in exact else 1, -kv[1]))[:top_k]
        results = []
        for i, score in ranked:
            n = self._nodes[i]
            results.append({
                "action_id": n.action_id,
                "keyword": n.keyword,
                "title": n.title,
                "name_zh": n.name_zh,
                "category": n.category,
                "score": round(score, 2),
                "purpose": n.purpose[:160],
                "pitfall_count": len(n.pitfalls),
            })
        return results
