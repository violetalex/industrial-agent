"""Agent 编排：意图理解 → 检索 → 引导/执行 → 校验（对应架构 L3）。

默认离线可用：检索 + 结构化引导卡片不依赖任何模型；
装了 LLM 时把检索到的上下文改写成流畅中文。
"""
from __future__ import annotations

from typing import Dict, List, Optional

from . import context as context_engine
from .adapters import Adapter
from .knowledge import KnowledgeBase
from .llm import LLMBackend, get_backend
from .schema import FunctionNode


def _node_card(n: FunctionNode) -> Dict:
    """把 FunctionNode 转成引导卡片（前端/终端两用）。"""
    params = [
        {
            "name": p.name, "type": p.type, "unit": p.unit,
            "default": p.default, "min": p.min, "max": p.max,
            "options": p.options, "required": p.required, "description": p.description,
        }
        for p in n.parameters
    ]
    pitfalls = [{"severity": p.severity, "text": p.text, "evidence": p.evidence, "source": p.source}
                for p in n.pitfalls]
    return {
        "action_id": n.action_id,
        "software": n.software,
        "category": n.category,
        "keyword": n.keyword,
        "title": n.title,
        "name_zh": n.name_zh,
        "purpose": n.purpose,
        "description": n.description,
        "parameters": params,
        "pitfalls": pitfalls,
        "source": n.source,
        "binding": n.binding.to_dict(),
    }


class Agent:
    def __init__(self, kb: KnowledgeBase, adapter: Optional[Adapter] = None,
                 llm: Optional[LLMBackend] = None):
        self.kb = kb
        self.adapter = adapter
        self.llm = llm if llm is not None else get_backend()

    # ---------- 检索 ----------
    def search(self, query: str, top_k: int = 8, software: Optional[str] = None,
               category: Optional[str] = None) -> List[Dict]:
        return self.kb.search(query, top_k=top_k, software=software, category=category)

    # ---------- 引导 ----------
    def guide(self, action_id: str) -> Optional[Dict]:
        n = self.kb.get(action_id)
        return _node_card(n) if n else None

    # ---------- 自然语言问答 ----------
    def answer(self, query: str, top_k: int = 5) -> Dict:
        matches = self.kb.search(query, top_k=top_k)
        if not matches:
            return {"mode": "rule", "answer": "没有在功能地图里找到相关功能。",
                    "matches": []}

        # 规则模式直接组装；有 LLM 时改写成流畅中文
        if self.llm is not None:
            try:
                text = self._llm_answer(query, matches)
                return {"mode": self.llm.name, "answer": text, "matches": matches}
            except Exception:
                pass  # LLM 失败则回落规则模式

        text = self._rule_answer(query, matches)
        return {"mode": "rule", "answer": text, "matches": matches}

    def _rule_answer(self, query: str, matches: List[Dict]) -> str:
        lines = [f"关于「{query}」，功能地图里最相关的是：", ""]
        for i, m in enumerate(matches, 1):
            label = m["name_zh"] or m["title"] or m["keyword"]
            lines.append(f"{i}. {m['keyword']}  {label}  [{m['category']}]")
            if m["purpose"]:
                lines.append(f"   {m['purpose']}")
            if m["pitfall_count"]:
                lines.append(f"   ⚠ {m['pitfall_count']} 条注意事项")
        lines.append("")
        lines.append("（离线规则模式：未接入 LLM。接入本地 Ollama 可得到更自然的回答。）")
        return "\n".join(lines)

    def _llm_answer(self, query: str, matches: List[Dict]) -> str:
        ctx = []
        for m in matches:
            node = self.kb.get(m["action_id"])
            if node is None:
                continue
            ctx.append({
                "keyword": node.keyword, "title": node.title, "name_zh": node.name_zh,
                "category": node.category, "purpose": node.purpose,
                "description": node.description[:600],
                "pitfalls": [p.text for p in node.pitfalls],
            })
        system = ("你是工业仿真软件（CMG STARS 油藏数值模拟）的操作助手。"
                  "基于给定的事实回答，用简体中文，简明、准确、分点。"
                  "不要编造给定内容里没有的参数或数值；没把握就说没把握。")
        user = (f"用户问：{query}\n\n以下是功能地图里检索到的相关功能：\n"
                f"{json_dumps_compact(ctx)}\n\n请据此回答。")
        return self.llm.generate(system, user)

    # ---------- 执行（预览 + 确认门）----------
    def preview_execute(self, action_id: str, params: Optional[Dict] = None) -> Dict:
        """危险操作（提交/运行/删除）只给预览，不真正执行。"""
        node = self.kb.get(action_id)
        if node is None:
            return {"ok": False, "message": "未知 action_id"}
        preview = {
            "action_id": action_id,
            "keyword": node.keyword,
            "binding": node.binding.to_dict(),
            "params": params or {},
            "warning": "仅预览。真正执行需显式确认门（本版本默认不代执行）。",
        }
        if self.adapter is not None:
            try:
                preview["adapter_execute"] = self.adapter.execute(action_id, params or {})
            except Exception as exc:
                preview["adapter_execute"] = {"ok": False, "message": str(exc)}
        return preview

    # ---------- 上下文引导 ----------
    def guide_by_context(self, snapshot: Dict) -> Optional[Dict]:
        node = context_engine.resolve_context(snapshot, self.kb)
        return _node_card(node) if node else None


def json_dumps_compact(obj) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False, indent=1)
