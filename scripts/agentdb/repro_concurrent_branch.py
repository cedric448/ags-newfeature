#!/usr/bin/env python3
"""复现限制：同一 source workspace 不支持并发创建分支。

步骤：3 线程同时对 WorkspaceId=28 调 CreateWorkspaceBranch → 统计成功数。

用法：
    python3 scripts/agentdb/repro_concurrent_branch.py
    python3 scripts/agentdb/repro_concurrent_branch.py --n 5
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))

from adb_client import AgentDB, AgentDBError  # noqa: E402

PARENT = 28
CID = "cynosdbmysql-btwlwxbf"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=3, help="并发数，默认 3")
    args = ap.parse_args()

    a = AgentDB()
    results: list[tuple] = []
    lock = threading.Lock()

    def mk(i: int) -> None:
        t0 = time.time()
        try:
            r = a.create_branch(source_workspace_id=PARENT, name=f"conc-{int(time.time())}-{i}")
            res = a.wait_operation(r["OperationId"], timeout=900)
            wid = (res.get("Result") or {}).get("WorkspaceId")
            with lock:
                results.append((i, "OK", wid, time.time() - t0))
        except AgentDBError as exc:
            with lock:
                results.append((i, str(exc)[:120], None, time.time() - t0))

    print(f"== 并发 {args.n} 个 CreateWorkspaceBranch（source={PARENT}）==")
    ths = [threading.Thread(target=mk, args=(i,)) for i in range(args.n)]
    t0 = time.time()
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    wall = time.time() - t0

    ok = 0
    for i, st, wid, dt in sorted(results):
        mark = "OK " if st == "OK" else "ERR"
        print(f"  #{i} {mark} {dt:6.1f}s  {st if st != 'OK' else 'wid=' + str(wid)}")
        if st == "OK":
            ok += 1

    print(f"\n  墙钟 {wall:.1f}s，成功 {ok}/{args.n}")

    print("\n== 结论 ==")
    if ok == 1 and args.n > 1:
        print("  ✔ 限制复现：并发仅 1 个成功，其余立即 UserResourceTaskConflictError")
        print("  上层需串行 + 重试")
    elif ok == args.n:
        print("  全部成功——该环境已支持并发（或排队）")
    else:
        print(f"  部分成功 {ok}/{args.n}")

    print("\n== 清理 ==")
    subprocess.run([sys.executable, str(ROOT / "scripts/agentdb/cleanup_branches.py")], check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
