"""manual_parser 测试：内联样例 + 真实手册（若存在）。"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _PROJECT_ROOT)

from adapters.stars import manual_parser  # noqa: E402

_SAMPLE = """\
<!DOCTYPE html><html><head><title>Project Main Title (Optional) *TITLE1, *CASEID</title></head>
<body>
<h2>Project Main Title <span class="keyword">*TITLE1</span>, <span class="keyword">*CASEID</span></h2>
<h3>PURPOSE:</h3><p>Identify the project and runs with titles.</p>
<h3>DEFINITIONS:</h3>
<dl>
<dt><span class="keyword">*TITLE1</span></dt>
<dd>Character string for project identification.</dd>
<dt><span class="keyword">*CASEID</span></dt>
<dd>Character string to identify cases.</dd>
</dl>
</body></html>
"""


class TestManualParser(unittest.TestCase):
    def test_parse_sample(self):
        with tempfile.NamedTemporaryFile("w", suffix=".htm", delete=False, encoding="utf-8") as fh:
            fh.write(_SAMPLE)
            path = fh.name
        try:
            rec = manual_parser.parse_manual_page(path)
        finally:
            os.unlink(path)

        self.assertIsNotNone(rec)
        self.assertIn("*TITLE1", rec["keywords"])
        self.assertIn("*CASEID", rec["keywords"])
        self.assertIn("Identify the project", rec["purpose"])
        defs = dict(rec["definitions"])
        self.assertIn("*TITLE1", defs)
        self.assertIn("project identification", defs["*TITLE1"])

    def test_real_manual_dir(self):
        root = os.environ.get("CMG_ROOT", r"E:\CMG")
        manual = os.path.join(root, "Manuals", "2021.10", "STARS", "Content")
        if not os.path.isdir(manual):
            self.skipTest("未找到真实 STARS 手册目录")
        recs = manual_parser.parse_manual_dir(manual)
        self.assertGreater(len(recs), 100, "手册应解析出大量关键字页")
        # 抽查：应有含 *PERF 的页面
        has_perf = any("*PERF" in r["keywords"] for r in recs)
        self.assertTrue(has_perf, "手册应包含 *PERF 定义页")


if __name__ == "__main__":
    unittest.main()
