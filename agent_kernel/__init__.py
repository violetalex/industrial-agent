"""工业软件适配 Agent 前端 —— 软件无关的核心内核。

模块：
  schema    统一数据模型（FunctionNode / Parameter / Pitfall / Binding）
  adapters  适配器抽象 + 插件发现
  knowledge SQLite 知识库 + 检索
  llm       可插拔 LLM（离线规则回退 + Ollama/OpenAI 兼容）
  context   上下文引擎
  agent     编排（意图理解 → 检索 → 引导/执行 → 校验）
  cli       命令行入口
"""
__version__ = "0.1.0"
