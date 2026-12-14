"""Agent / 知识库 端到端测试：不依赖 CMG，用内联节点。"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _PROJECT_ROOT)

from agent_kernel.agent import Agent  # noqa: E402
from agent_kernel.knowledge import KnowledgeBase  # noqa: E402
from agent_kernel.schema import FunctionNode, Parameter, Pitfall  # noqa: E402


def _make_nodes():
    n1 = FunctionNode(
        action_id="stars.keyword.PERF", software="STARS", category="Recurrent Data",
        keyword="*PERF", title="Well Perforation / Completion Interval", name_zh="射孔/井段定义",
        purpose="Define well completion intervals.", description="",
        parameters=[Parameter(name="WELL", type="STRING")],
        pitfalls=[Pitfall(severity="fatal", text="WI 无反应时先查是否被体积控制盖住。", evidence="practice")],
    )
    n2 = FunctionNode(
        action_id="stars.keyword.STG", software="STARS", category="Recurrent Data",
        keyword="*STG", title="Surface Gas Injection Rate", name_zh="地面注气速率",
        purpose="Set surface gas injection rate.",
        pitfalls=[Pitfall(severity="fatal", text="单位 ft³/d，不是 Mscf/d。", evidence="practice")],
    )
    return [n1, n2]


class TestAgent(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = os.path.join(self.tmp, "test.db")
        self.kb = KnowledgeBase(self.db)
        self.kb.build(_make_nodes())
        self.agent = Agent(self.kb, llm=None)

    def tearDown(self):
        try:
            os.unlink(self.db)
            os.rmdir(self.tmp)
        except OSError:
            pass

    def test_exact_keyword_hits(self):
        res = self.agent.search("PERF")
        self.assertTrue(any(r["keyword"] == "*PERF" for r in res))

    def test_chinese_search(self):
        res = self.agent.search("注入井 射孔")
        self.assertTrue(any(r["keyword"] == "*PERF" for r in res))

    def test_answer_rule_mode(self):
        out = self.agent.answer("注气速率单位是什么")
        self.assertEqual(out["mode"], "rule")
        self.assertTrue(any(r["keyword"] == "*STG" for r in out["matches"]))
        self.assertIn("STG", out["answer"])

    def test_guide(self):
        card = self.agent.guide("stars.keyword.STG")
        self.assertEqual(card["keyword"], "*STG")
        self.assertEqual(len(card["pitfalls"]), 1)

    def test_preview_execute_does_not_run(self):
        prev = self.agent.preview_execute("stars.keyword.PERF", {"WELL": "W1"})
        self.assertEqual(prev["action_id"], "stars.keyword.PERF")
        self.assertIn("仅预览", prev.get("warning", ""))


if __name__ == "__main__":
    unittest.main()
