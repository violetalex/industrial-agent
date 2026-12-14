"""Web 服务：stdlib http.server 实现（零第三方依赖），服务 REST API + 前端单页。

路由：
  GET  /                      前端 index.html
  GET  /static/<file>         静态资源
  GET  /api/stats             知识库统计
  GET  /api/categories        分类列表
  GET  /api/search?q=&top=&category=   检索
  GET  /api/function/<action_id>       单个功能引导卡片
  POST /api/query             {q: ...} 自然语言问答
  GET  /api/context?keyword=  上下文引导（按关键字定位）
"""
from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict
from urllib.parse import urlparse, parse_qs

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from agent_kernel.agent import Agent  # noqa: E402
from agent_kernel.knowledge import KnowledgeBase  # noqa: E402

_STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def _json(obj, code: int = 200) -> bytes:
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def make_handler(db_path: str):
    kb = KnowledgeBase(db_path)
    kb._load()
    agent = Agent(kb)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):  # 静默默认日志
            pass

        def _send(self, code: int, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json_resp(self, obj, code: int = 200):
            self._send(code, _json(obj), "application/json; charset=utf-8")

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if path in ("/", "/index.html"):
                return self._serve_static("index.html")
            if path.startswith("/static/"):
                return self._serve_static(path[len("/static/"):])
            if path == "/api/stats":
                return self._json_resp(kb.stats())
            if path == "/api/categories":
                return self._json_resp(kb.list_categories())
            if path == "/api/search":
                q = qs.get("q", [""])[0]
                try:
                    top = int(qs.get("top", ["10"])[0])
                except (ValueError, TypeError):
                    top = 10
                category = qs.get("category", [None])[0]
                return self._json_resp(kb.search(q, top_k=top, category=category))
            if path.startswith("/api/function/"):
                aid = path[len("/api/function/"):]
                card = agent.guide(aid)
                if card is None:
                    return self._json_resp({"error": "not found"}, 404)
                return self._json_resp(card)
            if path == "/api/context":
                kw = qs.get("keyword", [""])[0]
                card = agent.guide_by_context({"keyword": kw})
                if card is None:
                    return self._json_resp({"error": "not found"}, 404)
                return self._json_resp(card)
            return self._json_resp({"error": "not found"}, 404)

        def do_POST(self):
            parsed = urlparse(self.path)
            if parsed.path == "/api/query":
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length) if length else b"{}"
                try:
                    data = json.loads(body.decode("utf-8"))
                except Exception:
                    data = {}
                q = data.get("q", "")
                try:
                    top = int(data.get("top", 5))
                except (ValueError, TypeError):
                    top = 5
                result = agent.answer(q, top_k=top)
                return self._json_resp(result)
            return self._json_resp({"error": "not found"}, 404)

        def _serve_static(self, name: str):
            safe = os.path.normpath(name).lstrip(os.sep + ".")
            full = os.path.join(_STATIC_DIR, safe)
            if not full.startswith(_STATIC_DIR) or not os.path.isfile(full):
                return self._json_resp({"error": "not found"}, 404)
            ctype = "text/html; charset=utf-8"
            if name.endswith(".css"):
                ctype = "text/css; charset=utf-8"
            elif name.endswith(".js"):
                ctype = "application/javascript; charset=utf-8"
            with open(full, "rb") as fh:
                self._send(200, fh.read(), ctype)

    return Handler


def serve(host: str = "127.0.0.1", port: int = 8765, db_path: str = None) -> int:
    from agent_kernel.cli import _default_db
    db_path = db_path or _default_db()
    if not os.path.exists(db_path):
        print(f"知识库不存在：{db_path}\n先运行 build。", file=sys.stderr)
        return 1
    handler = make_handler(db_path)
    httpd = ThreadingHTTPServer((host, port), handler)
    print(f"工业软件 Agent 前端已启动：http://{host}:{port}")
    print(f"知识库：{db_path}")
    print("Ctrl+C 停止。")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        httpd.server_close()
    return 0
