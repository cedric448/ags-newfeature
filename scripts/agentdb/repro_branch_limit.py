#!/usr/bin/env python3
"""复现偏差：分支数上限文档写 5，实测为 6。

步骤：清理到仅主实例 → 连续创建分支直到被拒 → 统计实际活跃分支数。

用法：
    python3 scripts/agentdb/repro_branch_limit.py
    python3 scripts/agentdb/repro_branch_limit.py --keep   # 不自动清理（默认会清理）
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))

from adb_client import AgentDB, AgentDBError  # noqa: E402

CID = "cynosdbmysql-btwlwxbf"
PARENT = 28


def active_branches(a: AgentDB) -> list[dict]:
    fam = a.describe_family(CID)
    return [m for m in fam["Members"]
            if m.get("ParentWorkspaceId") != 0 and m.get("Status") == "active"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="保留创建出的分支（默认清理）")
    args = ap.parse_args()

    a = AgentDB()

    print("== Step 1: 清理到仅主实例 ==")
    subprocess.run([sys.executable, str(ROOT / "scripts/agentdb/cleanup_branches.py"),
                    "--all"], check=False)
    n0 = len(active_branches(a))
    print(f"  当前活跃分支 = {n0}")

    print("\n== Step 2: 连续创建分支直到被拒 ==")
    created, rejected = [], None
    for i in range(n0, 10):
        try:
            r = a.create_branch(source_workspace_id=PARENT, name=f"limit-{int(time.time())}-{i}")
            res = a.wait_operation(r["OperationId"], timeout=900)
            wid = (res.get("Result") or {}).get("WorkspaceId")
            created.append(wid)
            print(f"  #{i+1} 成功 wid={wid}")
        except AgentDBError as exc:
            rejected = str(exc)
            print(f"  #{i+1} 被拒: {rejected[:160]}")
            break

    print("\n== Step 3: 统计 ==")
    n = len(active_branches(a))
    print(f"  实际活跃分支总数 = {n}")
    print(f"  文档声明上限   = 5")

    print("\n== 结论 ==")
    if n == 6:
        print("  ✔ 偏差复现：实测允许 6 个分支，文档写 5")
        print(f"  拒绝时的错误: {rejected[:120] if rejected else '未触发'}")
    elif n == 5:
        print("  与文档一致（5 个）——该环境已修复或口径不同")
    else:
        print(f"  异常：活跃分支 = {n}")

    if not args.keep:
        print("\n== 清理 ==")
        subprocess.run([sys.executable, str(ROOT / "scripts/agentdb/cleanup_branches.py")], check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
