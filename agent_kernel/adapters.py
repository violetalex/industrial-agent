"""适配器层抽象 + 插件发现。

对应架构 L0：唯一的软件相关差异都收进 Adapter，前端/扫描器/Agent 软件无关。
每个 Adapter 暴露三个统一引擎：
  scan    —— 一键扫描 → 功能地图（FunctionNode 列表）
  execute —— 驱动软件执行（脚本/API 优先，GUI 兜底）
  observe —— 读回当前上下文状态
"""
from __future__ import annotations

import importlib
import pkgutil
from typing import Dict, List, Optional, Type

from .schema import FunctionNode


class Adapter:
    """适配器基类。子类只需实现 detect + scan；execute/observe 可选。"""

    software: str = "generic"       # 软件名
    version: str = "unknown"
    display_name: str = "Generic"

    def detect(self, root: str) -> bool:
        """检测该软件是否安装在 root 下（默认 False，子类覆盖）。"""
        return False

    def scan(self, root: str) -> List[FunctionNode]:
        raise NotImplementedError

    def execute(self, action_id: str, params: Dict) -> Dict:
        """执行（脚本优先，GUI 兜底）。默认只返回预览，不真正执行。"""
        return {
            "ok": False,
            "preview_only": True,
            "action_id": action_id,
            "params": params,
            "message": "该适配器未实现执行引擎，仅支持扫描/引导。",
        }

    def observe(self) -> Dict:
        """读回当前上下文（激活窗口/对话框/字段）。"""
        return {"software": self.software, "state": "unknown"}

    def __repr__(self) -> str:
        return f"<Adapter {self.display_name} ({self.software} {self.version})>"


_REGISTRY: Dict[str, Type[Adapter]] = {}


def register(cls: Type[Adapter]) -> Type[Adapter]:
    """注册适配器。用法：@register / class XxxAdapter(Adapter)。"""
    _REGISTRY[cls.software.lower()] = cls
    return cls


def discover_adapters() -> Dict[str, Adapter]:
    """发现所有已安装适配器：import adapters 包下的所有子模块。

    每个子模块 import 时通过 @register 把自己登记进 _REGISTRY。
    """
    try:
        import adapters  # noqa: F401
    except ImportError:
        return {}

    for _, modname, _ in pkgutil.iter_modules(adapters.__path__):
        if modname.startswith("_"):
            continue
        try:
            importlib.import_module(f"adapters.{modname}")
        except Exception as exc:  # 单个适配器坏掉不影响其它
            import sys
            print(f"[warn] 适配器 adapters.{modname} 加载失败: {exc}", file=sys.stderr)

    return {name: cls() for name, cls in _REGISTRY.items()}


def get_adapter(software: str) -> Optional[Adapter]:
    """按名字取一个适配器（若尚未发现则先发现一遍）。"""
    if not _REGISTRY:
        discover_adapters()
    cls = _REGISTRY.get(software.lower())
    return cls() if cls else None
