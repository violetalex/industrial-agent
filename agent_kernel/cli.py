"""命令行入口：scan / build / query / guide / serve / info / list / adapters。

用法示例（在项目根目录下）：
  python -m agent_kernel.cli adapters
  python -m agent_kernel.cli scan    --root E:\\CMG
  python -m agent_kernel.cli build   --root E:\\CMG
  python -m agent_kernel.cli query   "注入井怎么设"
  python -m agent_kernel.cli guide   stars.keyword.PERF
  python -m agent_kernel.cli serve   --port 8765
"""
from __future__ import annotations

import argparse
import json
import os
import sys

# Windows 控制台中文输出：统一 UTF-8，避免 GBK 乱码
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 保证从任意 cwd 都能 import 到 agent_kernel / adapters
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from agent_kernel.adapters import discover_adapters, get_adapter  # noqa: E402
from agent_kernel.agent import Agent  # noqa: E402
from agent_kernel.knowledge import KnowledgeBase  # noqa: E402


def _default_db() -> str:
    return os.path.join(_PROJECT_ROOT, "knowledge_db", "stars.db")


def _load_kb(db_path: str) -> KnowledgeBase:
    kb = KnowledgeBase(db_path)
    kb._load()
    return kb


def cmd_adapters(args) -> int:
    adapters = discover_adapters()
    if not adapters:
        print("未发现任何适配器（adapters/ 下没有子包）。")
        return 0
    print("已注册适配器：")
    for name, a in adapters.items():
        print(f"  {name:10s} -> {a.display_name} {a.version}")
    return 0


def cmd_scan(args) -> int:
    adapters = discover_adapters()
    if not adapters:
        print("错误：未发现适配器。", file=sys.stderr)
        return 1
    for name, a in adapters.items():
        if not a.detect(args.root):
            print(f"[skip] {a.display_name}: 未在 {args.root} 检测到安装")
            continue
        nodes = a.scan(args.root)
        print(f"[ok] {a.display_name}: 扫描到 {len(nodes)} 个功能节点")
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                json.dump([n.to_dict() for n in nodes], fh, ensure_ascii=False, indent=1)
            print(f"     已写入 {args.out}")
        if args.verbose:
            from collections import Counter
            cats = Counter(n.category for n in nodes)
            for c, cnt in sorted(cats.items(), key=lambda kv: -kv[1]):
                print(f"     {cnt:5d}  {c}")
    return 0


def cmd_build(args) -> int:
    adapters = discover_adapters()
    if not adapters:
        print("错误：未发现适配器。", file=sys.stderr)
        return 1
    db_path = args.db or _default_db()
    kb = KnowledgeBase(db_path)
    all_nodes = []
    for name, a in adapters.items():
        if not a.detect(args.root):
            print(f"[skip] {a.display_name}: 未在 {args.root} 检测到安装")
            continue
        nodes = a.scan(args.root)
        all_nodes.extend(nodes)
        print(f"[ok] {a.display_name}: 扫描到 {len(nodes)} 个节点")
    if not all_nodes:
        print("未扫描到任何节点，知识库未写入。", file=sys.stderr)
        return 1
    kb.build(all_nodes)
    st = kb.stats()
    print(f"[ok] 知识库已建：{db_path}")
    print(f"     共 {st['total']} 个功能，{st['categories']} 个分类")
    return 0


def cmd_query(args) -> int:
    db_path = args.db or _default_db()
    if not os.path.exists(db_path):
        print(f"知识库不存在：{db_path}\n先运行 build。", file=sys.stderr)
        return 1
    kb = _load_kb(db_path)
    agent = Agent(kb)
    result = agent.answer(args.query, top_k=args.top)
    print(result["answer"])
    return 0


def cmd_guide(args) -> int:
    db_path = args.db or _default_db()
    if not os.path.exists(db_path):
        print(f"知识库不存在：{db_path}", file=sys.stderr)
        return 1
    kb = _load_kb(db_path)
    agent = Agent(kb)
    card = agent.guide(args.action_id)
    if card is None:
        print(f"未找到 {args.action_id}", file=sys.stderr)
        return 1
    print(json.dumps(card, ensure_ascii=False, indent=2))
    return 0


def cmd_info(args) -> int:
    db_path = args.db or _default_db()
    if not os.path.exists(db_path):
        print(f"知识库不存在：{db_path}", file=sys.stderr)
        return 1
    kb = _load_kb(db_path)
    st = kb.stats()
    print(f"知识库：{db_path}")
    print(f"功能总数：{st['total']}    分类数：{st['categories']}")
    print("\n分类统计：")
    for c, cnt in st["by_category"].items():
        print(f"  {cnt:5d}  {c}")
    return 0


def cmd_list(args) -> int:
    db_path = args.db or _default_db()
    if not os.path.exists(db_path):
        print(f"知识库不存在：{db_path}", file=sys.stderr)
        return 1
    kb = _load_kb(db_path)
    nodes = kb._nodes
    if args.category:
        nodes = [n for n in nodes if n.category == args.category]
    if args.keyword:
        nodes = [n for n in nodes if args.keyword.upper() in n.keyword]
    nodes = nodes[: args.limit]
    for n in nodes:
        pit = f" ⚠{len(n.pitfalls)}" if n.pitfalls else ""
        zh = f"（{n.name_zh}）" if n.name_zh else ""
        print(f"{n.keyword:14s} {n.title[:40]:42s} [{n.category}]{zh}{pit}")
    print(f"\n共 {len(nodes)} 条（limit={args.limit}）")
    return 0


def cmd_serve(args) -> int:
    db_path = args.db or _default_db()
    if not os.path.exists(db_path):
        print(f"知识库不存在：{db_path}\n先运行 build。", file=sys.stderr)
        return 1
    from server.app import serve
    return serve(host=args.host, port=args.port, db_path=db_path)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="industrial-agent", description="工业软件适配 Agent 前端")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("adapters", help="列出已注册适配器")
    sp.set_defaults(func=cmd_adapters)

    sp = sub.add_parser("scan", help="扫描软件 → 功能地图")
    sp.add_argument("--root", default=os.environ.get("CMG_ROOT") or r"E:\CMG",
                    help="软件安装根目录（默认取环境变量 CMG_ROOT，回退 E:\\CMG）")
    sp.add_argument("--out", help="把结果写为 JSON 文件")
    sp.add_argument("-v", "--verbose", action="store_true")
    sp.set_defaults(func=cmd_scan)

    sp = sub.add_parser("build", help="扫描并建知识库")
    sp.add_argument("--root", default=os.environ.get("CMG_ROOT") or r"E:\CMG",
                    help="软件安装根目录（默认取环境变量 CMG_ROOT）")
    sp.add_argument("--db", help="SQLite 路径（默认 knowledge_db/stars.db）")
    sp.set_defaults(func=cmd_build)

    sp = sub.add_parser("query", help="自然语言查询")
    sp.add_argument("query")
    sp.add_argument("--db")
    sp.add_argument("--top", type=int, default=5)
    sp.set_defaults(func=cmd_query)

    sp = sub.add_parser("guide", help="查看单个功能的引导卡片")
    sp.add_argument("action_id")
    sp.add_argument("--db")
    sp.set_defaults(func=cmd_guide)

    sp = sub.add_parser("info", help="知识库统计")
    sp.add_argument("--db")
    sp.set_defaults(func=cmd_info)

    sp = sub.add_parser("list", help="列出关键字")
    sp.add_argument("--db")
    sp.add_argument("--category")
    sp.add_argument("--keyword", help="按关键字过滤（子串）")
    sp.add_argument("--limit", type=int, default=50)
    sp.set_defaults(func=cmd_list)

    sp = sub.add_parser("serve", help="启动 Web 服务")
    sp.add_argument("--host", default="127.0.0.1")
    sp.add_argument("--port", type=int, default=8765)
    sp.add_argument("--db")
    sp.set_defaults(func=cmd_serve)

    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
