"""统一数据模型：Function 节点 / 参数 / 坑位 / 绑定。

对应架构 L1 的「统一 Function 节点 + 参数说明 + 坑位 + 关联关系」。
每个工业软件的每个功能最终都归一化成一个 FunctionNode，存进 SQLite，
供检索、引导、执行三处复用。
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional


@dataclass
class Parameter:
    """一个功能的一个可填参数。"""
    name: str                              # 参数名，如 "size" / "STG"
    type: str = "REAL"                     # REAL | INTEGER | STRING | KEYWORD
    unit: Optional[str] = None             # 单位，如 "ft3/d"
    default: Optional[str] = None
    min: Optional[str] = None
    max: Optional[str] = None
    options: List[str] = field(default_factory=list)   # KEYWORD 类型允许的取值
    dimensions: List[str] = field(default_factory=list)
    required: bool = False
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Binding:
    """混合驱动关键：把「脚本调用」与「UI 路径」绑定到同一个 action_id。"""
    script: Optional[str] = None           # 脚本/关键字卡模板，如 "*PERF"
    ui_path: List[str] = field(default_factory=list)   # 菜单路径，如 ["Mesh","Part","Tet"]
    ui_invoke: Optional[str] = None        # UI 调用描述

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Pitfall:
    """一条坑位/注意事项（来自手册或工程经验）。"""
    severity: str = "warn"                 # fatal | warn | info
    text: str = ""                         # 中文提示
    evidence: str = ""                     # 证据/来源（如实证缺陷记录）
    source: str = ""                       # 来源类型：manual / project / inferred

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class FunctionNode:
    """一个功能（STARS 里的一个关键字，Abaqus 里的一个菜单项……）。"""
    action_id: str                         # 全局唯一，如 "stars.keyword.PERF"
    software: str                          # "STARS"
    category: str                          # 分类，如 "Recurrent Data"
    keyword: str                           # 主关键字，如 "*PERF"
    aliases: List[str] = field(default_factory=list)
    title: str = ""                        # 人类可读标题
    name_zh: str = ""                      # 中文名（有则填）
    purpose: str = ""
    description: str = ""
    parameters: List[Parameter] = field(default_factory=list)
    preconditions: List[str] = field(default_factory=list)
    related: List[str] = field(default_factory=list)
    common_errors: List[str] = field(default_factory=list)
    pitfalls: List[Pitfall] = field(default_factory=list)
    source: List[str] = field(default_factory=list)   # 出处：key / manual / project / inferred
    binding: Binding = field(default_factory=Binding)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "FunctionNode":
        d = dict(d)
        d["parameters"] = [Parameter(**p) for p in d.get("parameters", [])]
        d["binding"] = Binding(**d.get("binding", {}))
        d["pitfalls"] = [Pitfall(**p) for p in d.get("pitfalls", [])]
        return cls(**d)
