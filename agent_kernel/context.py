"""上下文引擎：把观测到的「当前上下文」匹配到 action_id。

对应架构 L2。STARS 是关键字卡驱动，上下文 = 当前打开的 deck 文件 +
光标/最近出现的关键字；其它软件由各自适配器的 observe() 提供快照。
"""
from __future__ import annotations

from typing import Dict, Optional

from .knowledge import KnowledgeBase
from .schema import FunctionNode


def resolve_context(snapshot: Dict, kb: KnowledgeBase) -> Optional[FunctionNode]:
    """根据一个观测快照定位当前功能节点。

    snapshot 可含：
      action_id   —— 直接命中
      keyword     —— 关键字（如 "*PERF" 或 "PERF"）
      window_title / focused_text —— 用知识库检索兜底
    """
    if not snapshot:
        return None
    aid = snapshot.get("action_id")
    if aid:
        node = kb.get(aid)
        if node:
            return node

    kw = snapshot.get("keyword")
    if kw:
        if not kw.startswith("*"):
            kw = "*" + kw.upper()
        else:
            kw = kw.upper()
        # 先精确
        for n in kb.search(kw, top_k=1):
            if n["keyword"].upper() == kw:
                return kb.get(n["action_id"])
        hits = kb.search(kw, top_k=1)
        if hits:
            return kb.get(hits[0]["action_id"])

    text = snapshot.get("window_title") or snapshot.get("focused_text") or ""
    if text:
        hits = kb.search(text, top_k=1)
        if hits:
            return kb.get(hits[0]["action_id"])
    return None
