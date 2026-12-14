"""key_parser 测试：先用内联样例验证解析逻辑，再（若存在）验证真实 .key 文件。"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _PROJECT_ROOT)

from adapters.stars import key_parser  # noqa: E402

_SAMPLE = """\
** Simulator Flags and Global Settings
SIMNAME    'STARS'

** Ordered Keyword List
SIMPLEKW INTEGER MAXERROR SHORT_NAME "Maximum Number of Error Messages"
SIMPLE_VALUES MIN 1 MAX 100 DEFAULT 20
REC_OK

SIMPLEKW KEYWORD RANGECHECK SHORT_NAME "Data Range Checking Control"
SIMPLE_OPTIONS ON OFF
SIMPLE_VALUES DEFAULT 0 FILLIN 0

SIMPLEKW STRING TITLE1 SHORT_NAME "Project Main Title 1"
SIMPLE_VALUES MAX 40

GRARRAY POR
AIQUAL MATRIX
INITVAL 0.3

SPARRAY KRW
REQ_PHASES WATER
"""


class TestKeyParser(unittest.TestCase):
    def test_parse_sample(self):
        with tempfile.NamedTemporaryFile("w", suffix=".key", delete=False, encoding="utf-8") as fh:
            fh.write(_SAMPLE)
            path = fh.name
        try:
            recs = key_parser.parse_key_file(path)
        finally:
            os.unlink(path)

        by_kw = {r["keyword"]: r for r in recs}
        self.assertIn("*MAXERROR", by_kw)
        self.assertEqual(by_kw["*MAXERROR"]["type"], "INTEGER")
        self.assertEqual(by_kw["*MAXERROR"]["default"], "20")
        self.assertEqual(by_kw["*MAXERROR"]["min"], "1")
        self.assertEqual(by_kw["*MAXERROR"]["max"], "100")
        self.assertIn("REC_OK", by_kw["*MAXERROR"].get("flags", []))

        self.assertEqual(by_kw["*RANGECHECK"]["type"], "KEYWORD")
        self.assertEqual(by_kw["*RANGECHECK"]["options"], ["ON", "OFF"])

        self.assertEqual(by_kw["*TITLE1"]["type"], "STRING")
        self.assertEqual(by_kw["*TITLE1"]["title"], "Project Main Title 1")

        self.assertEqual(by_kw["*POR"]["type"], "ARRAY")
        self.assertEqual(by_kw["*POR"]["array_kind"], "GRARRAY")
        self.assertIn("AIQUAL", by_kw["*POR"].get("array_mods", {}))

        self.assertEqual(by_kw["*KRW"]["array_kind"], "SPARRAY")

    def test_real_key_file(self):
        root = os.environ.get("CMG_ROOT", r"E:\CMG")
        path = key_parser and None  # placeholder
        candidates = [
            os.path.join(root, "DICTS", "st202110.key"),
            os.path.join(root, "DICTS", "st202110.key".replace("202110", "202110")),
        ]
        key = next((c for c in candidates if os.path.exists(c)), None)
        if key is None:
            self.skipTest("未找到真实 st202110.key")
        recs = key_parser.parse_key_file(key)
        self.assertGreater(len(recs), 500, "真实字典应解析出大量关键字")
        kws = {r["keyword"] for r in recs}
        for must in ("*PERF", "*TITLE1", "*INUNIT", "*MAXERROR"):
            self.assertIn(must, kws, f"应包含 {must}")
        s = key_parser.summarize(recs)
        self.assertGreater(s["total"], 500)


if __name__ == "__main__":
    unittest.main()
