"""可插拔 LLM：离线规则回退（默认）+ Ollama + OpenAI 兼容端点。

工业软件常离线/涉密，默认不依赖任何模型；装了本地 Ollama 或配置了
兼容端点时自动启用，用于把检索到的上下文改写成更流畅的中文引导。
"""
from __future__ import annotations

import json
from typing import Dict, List, Optional

try:
    import requests
    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False


class LLMBackend:
    name = "none"

    def available(self) -> bool:
        return False

    def generate(self, system: str, user: str) -> str:
        raise NotImplementedError


class OllamaLLM(LLMBackend):
    name = "ollama"

    def __init__(self, base_url: str = "http://localhost:11434", model: str = "qwen2.5:7b"):
        self.base_url = base_url.rstrip("/")
        self.model = model

    def available(self) -> bool:
        if not _HAS_REQUESTS:
            return False
        try:
            r = requests.get(f"{self.base_url}/api/tags", timeout=2)
            return r.status_code == 200
        except Exception:
            return False

    def generate(self, system: str, user: str) -> str:
        payload = {
            "model": self.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        r = requests.post(f"{self.base_url}/api/chat", json=payload, timeout=120)
        r.raise_for_status()
        return r.json()["message"]["content"]


class OpenAICompatLLM(LLMBackend):
    name = "openai-compat"

    def __init__(self, base_url: str, api_key: str = "not-needed", model: str = "gpt-4o-mini"):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def available(self) -> bool:
        return _HAS_REQUESTS and bool(self.base_url)

    def generate(self, system: str, user: str) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        r = requests.post(f"{self.base_url}/v1/chat/completions",
                          json=payload, headers=headers, timeout=120)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


def get_backend(config: Optional[Dict] = None) -> LLMBackend:
    """按配置（或环境变量）返回一个可用后端；全不可用则返回 None 表示规则模式。

    配置：
      {"provider": "ollama"|"openai-compat", "base_url": ..., "model": ..., "api_key": ...}
    环境变量（便于本地配置）：
      AGENT_LLM_PROVIDER / AGENT_LLM_BASE_URL / AGENT_LLM_MODEL / AGENT_LLM_API_KEY
    """
    import os
    config = config or {}
    provider = config.get("provider") or os.environ.get("AGENT_LLM_PROVIDER", "")
    if provider == "ollama":
        b = OllamaLLM(
            base_url=config.get("base_url") or os.environ.get("AGENT_LLM_BASE_URL", "http://localhost:11434"),
            model=config.get("model") or os.environ.get("AGENT_LLM_MODEL", "qwen2.5:7b"),
        )
        return b if b.available() else None
    if provider == "openai-compat":
        b = OpenAICompatLLM(
            base_url=config.get("base_url") or os.environ.get("AGENT_LLM_BASE_URL", ""),
            api_key=config.get("api_key") or os.environ.get("AGENT_LLM_API_KEY", "not-needed"),
            model=config.get("model") or os.environ.get("AGENT_LLM_MODEL", "gpt-4o-mini"),
        )
        return b if b.available() else None
    # 未显式配置时，探测本机 Ollama
    probe = OllamaLLM()
    return probe if probe.available() else None
