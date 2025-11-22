# import json
# import os
# from typing import Any, Dict
# from pathlib import Path

# MEM_DIR = Path("./.checkpoints")
# MEM_DIR.mkdir(exist_ok=True)


# def save_checkpoint(agent_name: str, thread_id: str, state: Dict[str, Any]):
#     file = MEM_DIR / f"{agent_name}__{thread_id}.json"
#     with open(file, "w", encoding="utf-8") as f:
#         json.dump(state, f, indent=2)


# def load_checkpoint(agent_name: str, thread_id: str) -> Dict[str, Any]:
#     file = MEM_DIR / f"{agent_name}__{thread_id}.json"
#     if not file.exists():
#         return {}
#     with open(file, "r", encoding="utf-8") as f:
#         return json.load(f)
