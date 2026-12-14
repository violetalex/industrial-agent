"""便捷入口：`python run.py ...` 等价于 `python -m agent_kernel.cli ...`。"""
import sys
from agent_kernel.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
