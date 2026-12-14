"""CMG STARS 适配器：一键扫描 → 功能地图（FunctionNode 列表）。

三源融合：
  st202110.key   —— 关键字 + 类型 + 默认/min/max/选项/量纲（脚本层，最权威）
  手册 HTML       —— 类别 + 用途 + 逐关键字定义（文档层）
  pitfalls.py    —— 实证坑位（工程经验层，已脱敏）

软件相关的差异全部收在本文件与同目录三个解析器里；
前端、知识库、Agent 都是软件无关的。
"""
from __future__ import annotations

import glob
import os
from typing import Dict, List, Optional

from agent_kernel.adapters import Adapter, register
from agent_kernel.schema import Binding, FunctionNode, Parameter, Pitfall

from . import key_parser, manual_parser
from . import pitfalls as pitfalls_mod

# —— 少量常用关键字的固定中文名（其余留英文，诚实不编造）——
_ZH_GLOSSARY: Dict[str, str] = {
    "*TITLE1": "项目主标题", "*TITLE2": "项目副标题", "*CASEID": "算例标识",
    "*INUNIT": "输入单位体系", "*GRID": "网格", "*PERF": "射孔/井段定义",
    "*INJWELL": "注入井", "*PRODWELL": "生产井", "*OPERATE": "操作/生产控制",
    "*STG": "地面注气速率", "*STW": "地面注水速率", "*CPOR": "岩石压缩系数",
    "*POR": "孔隙度", "*PERMI": "渗透率", "*KRW": "水相相对渗透率",
    "*KRO": "油相相对渗透率", "*TINJW": "注入温度", "*MAXSTEPS": "最大时间步数",
    "*DTWELL": "井时间步", "*TIME": "时间步长", "*AQUIFER": "水体",
    "*KVAR": "K 方向数组输入限定词", "*DI": "径向网格环宽", "*NINEPOINT": "九点离散",
}

_CATEGORY_ORDER = [
    "Reservoir Description", "Rock Fluid Properties", "Fluid Model",
    "Initial Conditions", "Numerical Methods", "Recurrent Data",
    "IO Control", "Geomechanics", "Other Reservoir Properties", "Tables",
]


def _kw_short(kw: str) -> str:
    return kw.lstrip("*").upper()


def _fallback_category(rec: Dict) -> str:
    """无手册覆盖的关键字，按类型给一个干净的兜底分类（.key 的 ** 注释行不可靠）。"""
    t = rec.get("type", "")
    if t == "ARRAY":
        return "数组属性"
    if t in ("GROUP", "SUBKEY", "BEGIN-GROUP", "END-GROUP"):
        return "关键字组"
    if t == "MULTI":
        return "多值关键字"
    return "其它关键字"


def _build_parameter(rec: Dict, definitions: Dict[str, str]) -> List[Parameter]:
    """从 key 记录 + 手册定义构造 Parameter 列表。"""
    kw = rec.get("keyword", "")
    typ = rec.get("type", "UNKNOWN")
    dims = rec.get("dimensions") or []
    params: List[Parameter] = []
    if typ in ("REAL", "INTEGER", "STRING", "KEYWORD"):
        p = Parameter(
            name=_kw_short(kw),
            type=typ,
            unit=" ".join(dims) if dims else None,
            default=rec.get("default"),
            min=rec.get("min"),
            max=rec.get("max"),
            options=list(rec.get("options", [])),
            required=bool(rec.get("required")),
            description=definitions.get(kw, ""),
        )
        params.append(p)
    elif typ == "ARRAY":
        p = Parameter(
            name=_kw_short(kw),
            type="ARRAY",
            unit=None,
            default=None,
            options=[],
            description=(f"{rec.get('array_kind', 'ARRAY')}（网格/空间属性数组）; "
                         f"限定词: {', '.join(rec.get('array_mods', {}).keys()) or '无'}"),
        )
        params.append(p)
    elif typ == "MULTI":
        p = Parameter(
            name=_kw_short(kw),
            type="MULTI",
            description=definitions.get(kw, "多值关键字"),
        )
        params.append(p)
    return params


@register
class StarsAdapter(Adapter):
    software = "stars"
    version = "2021.10"
    display_name = "CMG STARS"

    def detect(self, root: str) -> bool:
        key = self._find_key_file(root)
        manual = self._find_manual_dir(root)
        return key is not None or manual is not None

    # ---------- 定位真实文件 ----------
    @staticmethod
    def _find_key_file(root: str) -> Optional[str]:
        candidates = glob.glob(os.path.join(root, "DICTS", "st*.key"))
        if not candidates:
            candidates = glob.glob(os.path.join(root, "**", "*.key"), recursive=True)
        if not candidates:
            # 兼容直接把 STARS 目录当 root
            candidates = glob.glob(os.path.join(root, "STARS", "**", "dict*.dat"), recursive=True)
        return candidates[0] if candidates else None

    @staticmethod
    def _find_manual_dir(root: str) -> Optional[str]:
        candidates = glob.glob(os.path.join(root, "Manuals", "*", "STARS", "Content"))
        if candidates:
            return candidates[0]
        candidates = glob.glob(os.path.join(root, "**", "STARS", "Content"), recursive=True)
        return candidates[0] if candidates else None

    # ---------- 扫描 ----------
    def scan(self, root: str) -> List[FunctionNode]:
        key_file = self._find_key_file(root)
        manual_dir = self._find_manual_dir(root)

        key_records: List[Dict] = []
        if key_file:
            key_records = key_parser.parse_key_file(key_file)

        manual_records: List[Dict] = []
        if manual_dir:
            manual_records = manual_parser.parse_manual_dir(manual_dir)

        # 手册按关键字建索引：keyword -> {category, purpose, title, is_primary, definitions}
        # 关键：目的/标题只属于「页面主关键字」（出现在 <title> 里的 *KW）；
        # 次级关键字（如 *STG/*STW 出现在其它页正文）只拿逐关键字定义，不拿整页目的。
        manual_by_kw: Dict[str, Dict] = {}
        for rec in manual_records:
            cat = rec.get("category", "")
            purpose = rec.get("purpose", "")
            page_title = rec.get("h2", "") or rec.get("title", "")
            defs = {kw: dd for (kw, dd) in rec.get("definitions", []) if kw}
            primary = set(rec.get("primary", []))
            for kw in rec.get("keywords", []):
                entry = manual_by_kw.setdefault(kw, {
                    "category": "", "purpose": "", "title": "",
                    "is_primary": False, "definitions": {},
                })
                # 只取「这个关键字自己」的定义（dd 对应 dt=kw）
                dd = defs.get(kw)
                if dd and not entry["definitions"].get(kw):
                    entry["definitions"][kw] = dd
                if kw in primary:
                    entry["is_primary"] = True
                    if cat:
                        entry["category"] = cat
                    if purpose:
                        entry["purpose"] = purpose
                    if page_title:
                        entry["title"] = page_title
                else:
                    # 次级关键字：只兜底分类（不拿目的/标题）
                    if cat and not entry["category"]:
                        entry["category"] = cat

        nodes: List[FunctionNode] = []
        seen: set = set()

        def _node_for(kw: str, rec: Optional[Dict], category: str) -> FunctionNode:
            m = manual_by_kw.get(kw, {})
            mdefs = m.get("definitions", {})
            is_primary = bool(m.get("is_primary", False))
            title = (m.get("title", "") if is_primary else "") or (rec or {}).get("title", "")
            purpose = m.get("purpose", "") if is_primary else ""
            desc_bits = []
            if rec and rec.get("title"):
                desc_bits.append(f"[{rec.get('title')}]")
            if purpose:
                desc_bits.append(purpose)
            def_text = mdefs.get(kw, "")
            if def_text:
                desc_bits.append(def_text)

            kp = pitfalls_mod.KEYWORD_PITFALLS.get(kw, [])
            node = FunctionNode(
                action_id=f"stars.keyword.{_kw_short(kw)}",
                software="STARS",
                category=category or "Uncategorized",
                keyword=kw,
                title=title or kw,
                name_zh=_ZH_GLOSSARY.get(kw, ""),
                purpose=purpose,
                description=" ".join(desc_bits).strip(),
                parameters=_build_parameter(rec or {}, mdefs),
                pitfalls=list(kp),
                source=["key"] if rec else [],
                binding=Binding(script=kw, ui_path=["Builder", category or "", kw]),
            )
            if m:
                node.source.append("manual")
            if kp:
                node.source.append("practice")
            node.source = list(dict.fromkeys(node.source))
            return node

        # 1) 从 key 记录建节点（同一关键字可能多处定义，按关键字归并）
        _TYPE_PRIORITY = {"REAL": 5, "INTEGER": 5, "STRING": 5, "KEYWORD": 5,
                          "ARRAY": 4, "MULTI": 3, "GROUP": 2, "SUBKEY": 1}
        key_by_kw: Dict[str, Dict] = {}

        def _merge(merged: Dict, rec: Dict) -> None:
            if _TYPE_PRIORITY.get(rec.get("type"), 0) > _TYPE_PRIORITY.get(merged.get("type"), 0):
                # 用更具体的那条覆盖类型/约束，但保留已合并的选项
                keep_opts = merged.get("options", [])
                keep_dims = merged.get("dimensions", [])
                keep_flags = merged.get("flags", [])
                merged.update(rec)
                merged["options"] = list(dict.fromkeys(keep_opts + rec.get("options", [])))
                merged["dimensions"] = list(dict.fromkeys(keep_dims + rec.get("dimensions", [])))
                merged["flags"] = list(dict.fromkeys(keep_flags + rec.get("flags", [])))
            else:
                merged["options"] = list(dict.fromkeys(merged.get("options", []) + rec.get("options", [])))
                merged["dimensions"] = list(dict.fromkeys(merged.get("dimensions", []) + rec.get("dimensions", [])))
                merged["flags"] = list(dict.fromkeys(merged.get("flags", []) + rec.get("flags", [])))
                for k in ("min", "max", "default", "fillin", "title", "section", "array_kind", "array_mods"):
                    if not merged.get(k):
                        merged[k] = rec.get(k)

        for rec in key_records:
            kw = rec.get("keyword")
            if not kw or rec.get("type") in ("BEGIN-GROUP", "END-GROUP"):
                continue
            if kw in key_by_kw:
                _merge(key_by_kw[kw], rec)
            else:
                key_by_kw[kw] = dict(rec)

        for kw, rec in key_by_kw.items():
            category = (manual_by_kw.get(kw) or {}).get("category") or _fallback_category(rec)
            node = _node_for(kw, rec, category)
            nodes.append(node)
            seen.add(kw)

        # 2) 手册里有、key 里没有的关键字（补全）
        for kw in manual_by_kw:
            if kw in seen:
                continue
            cat = manual_by_kw[kw]["category"]
            node = _node_for(kw, None, cat)
            nodes.append(node)
            seen.add(kw)

        # 3) 合成节点：全局方法学坑位
        nodes.append(FunctionNode(
            action_id="stars.guidance",
            software="STARS",
            category="运行与判读",
            keyword="*GUIDANCE",
            title="STARS 运行与结果判读（全局注意）",
            name_zh="运行与结果判读",
            purpose="算例提交、收敛判断、结果对比的通用注意事项。",
            description="这些坑不绑定单一关键字，但每次跑批都要检查。",
            pitfalls=list(pitfalls_mod.GLOBAL_PITFALLS),
            source=["practice"],
            binding=Binding(script="*RUN"),
        ))

        # 按分类排序（已知顺序在前，其余按字母）
        def _cat_key(n: FunctionNode):
            try:
                return _CATEGORY_ORDER.index(n.category), n.category.lower(), n.keyword
            except ValueError:
                return len(_CATEGORY_ORDER), n.category.lower(), n.keyword

        nodes.sort(key=_cat_key)
        return nodes

    # ---------- 观察（读回上下文）----------
    def observe(self) -> Dict:
        return {
            "software": self.software,
            "state": "ready",
            "note": "STARS 为关键字卡（deck）驱动；观测引擎以当前打开的 deck 文件与光标处关键字为准。",
        }
