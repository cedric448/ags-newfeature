#!/usr/bin/env python3
"""复现缺陷：DeleteWorkspace 的 ExpectedVolUuid 防误删机制失效。

步骤：建叶子分支 → 用【错误】uuid 删除 → 轮询 Operation → 确认 workspace 仍 active
      → 用【正确】uuid 重删 → 确认已无法删除（资源残留）。

用法：
    python3 scripts/agentdb/repro_uuid_guard.py
    python3 scripts/agentdb/repro_uuid_guard.py --cluster cynosdbmysql-btwlwxbf --parent 28

注意：一旦执行，被创建的分支将**永久残留**（无法删除），请用测试实例。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))

from adb_client import AgentDB, AgentDBError  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cluster", default="cynosdbmysql-btwlwxbf")
    ap.add_argument("--parent", type=int, default=28)
    args = ap.parse_args()

    a = AgentDB()

    # ---- Step 1: 建叶子分支，读取真实 uuid
    print("== Step 1: 创建叶子分支 ==")
    try:
        r = a.create_branch(source_workspace_id=args.parent,
                            name="repro-uuid-" + str(int(time.time())))
        res = a.wait_operation(r["OperationId"], timeout=900)
    except AgentDBError as exc:
        print(f"  创建失败: {exc}")
        print("  提示：分支数可能已达上限 6，先执行 cleanup_branches.py")
        return 1
    leaf = res.get("Result") or {}
    wid, cid = leaf["WorkspaceId"], leaf["VolName"]
    w = a.call("DescribeWorkspace", {"ClusterId": cid})
    real_uuid = w["VolUuid"]
    print(f"  WorkspaceId={wid} ClusterId={cid}")
    print(f"  真实 VolUuid={real_uuid}")

    # ---- Step 2: 用错误 uuid 删除
    print("\n== Step 2: 用【错误】ExpectedVolUuid 调用 DeleteWorkspace ==")
    wrong = "WRONG-uuid-" + str(int(time.time()))
    try:
        d = a.call("DeleteWorkspace", {
            "ClusterId": cid, "WorkspaceId": wid,
            "DeleteMetaInstance": True, "Force": True,
            "ExpectedVolUuid": wrong,
        })
        print(f"  接口返回: {json.dumps(d, ensure_ascii=False)}")
        print("  >>> 预期：应被拒绝(InvalidParameterValue)；实际：已受理 <<<")
    except AgentDBError as exc:
        print(f"  接口拒绝（正常行为）: {exc}")
        print("  缺陷未复现——该版本已修复或环境不同")
        return 0
    opid = d.get("OperationId")

    # ---- Step 3: 轮询 Operation
    print("\n== Step 3: 轮询 Operation ==")
    for i in range(6):
        try:
            op = a.describe_operation(opid)
        except AgentDBError as exc:
            print(f"  [{i}] 查询失败: {exc}")
            break
        st = op.get("Status")
        print(f"  [{i}] Status={st} Error={str(op.get('ErrorMessage'))[:120]}")
        if st in ("done", "failed"):
            break
        time.sleep(8)

    # ---- Step 4: workspace 是否还在
    print("\n== Step 4: 检查 workspace 状态 ==")
    try:
        status = a.call("DescribeWorkspace", {"ClusterId": cid}).get("Status")
        print(f"  Status={status}  （active 说明没有真正删除）")
    except AgentDBError as exc:
        print(f"  查询失败（可能已不存在）: {exc}")
        return 0

    # ---- Step 5: 用正确 uuid 重删
    print("\n== Step 5: 用【正确】uuid 重新删除 ==")
    try:
        w2 = a.call("DescribeWorkspace", {"ClusterId": cid})
        d2 = a.delete_workspace(cluster_id=cid, workspace_id=wid, vol_uuid=w2["VolUuid"])
        r2 = a.wait_operation(d2["OperationId"], timeout=900)
        print(f"  删除成功 Status={r2.get('Status')}")
    except AgentDBError as exc:
        print(f"  删除失败: {exc}")
        print("  >>> 缺陷确认：资源已进入 DeleteAgentFS 僵死态，永久残留 <<<")
        print(f"  残留: WorkspaceId={wid} ClusterId={cid}")

    print("\n== 结论 ==")
    print("  错误 uuid 被接受 → 任务挂起 paused(InputAlreadyFixed) → 资源无法回收。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
