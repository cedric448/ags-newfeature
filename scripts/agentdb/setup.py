#!/usr/bin/env python3
"""AgentDB 资源准备与清理。

用法：
    python3 scripts/agentdb/setup.py --probe      # 只读探测，不创建任何资源
    python3 scripts/agentdb/setup.py --create     # 创建 VPC 子网 + AgentDB 实例 + AI 缓存
    python3 scripts/agentdb/setup.py --cleanup    # 删除全部分支与主实例

实测结论（2026-12-04）：
    ap-guangzhou-agentdb 专区当前返回「无法操作获取默认内核版本失败」，
    说明专区尚未对本账号就绪；普通可用区的 TDSQL-C 实例可创建，但不含 AgentDB 能力。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))
sys.path.insert(0, str(ROOT / "lib"))

from adb_client import AGENTDB_ZONE, REGION, AgentDB, AgentDBError  # noqa: E402

STATE = ROOT / "reports" / "artifacts" / "adb-state.json"
VPC_ID = os.environ.get("AGENTDB_VPC_ID", "vpc-rldcb339")


def save_state(data: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"state -> {STATE}")


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {}


def probe(adb: AgentDB) -> int:
    """只读探测：确认 AgentDB 专区是否可用。不发创建请求。"""
    print("=== AgentDB 只读探测 ===")
    print(f"region={REGION} zone={AGENTDB_ZONE}")

    ok = True
    try:
        r = adb.describe_clusters(limit=50)
        print(f" 现有实例: {r.get('TotalCount')}")
        for x in (r.get("ClusterSet") or []):
            print(f"   {x.get('ClusterId')} {x.get('Status')} {x.get('Zone')}")
    except AgentDBError as exc:
        print(f" DescribeClusters 失败: {exc}")
        ok = False

    # 用 CreateWorkspace 不带 ClusterId 探测接口是否开放
    try:
        adb.call("CreateWorkspace", {})
        print(" CreateWorkspace: 意外成功（不应发生）")
    except AgentDBError as exc:
        if "MissingParameter" in str(exc):
            print(" CreateWorkspace 接口可用（报缺参，说明已开放）")
        else:
            print(f" CreateWorkspace: {exc}")
            ok = False

    print()
    print("结论：" + ("AgentDB 接口已开放，可尝试创建" if ok else "AgentDB 接口不可用"))
    return 0 if ok else 1


def create(adb: AgentDB) -> int:
    st = load_state()
    print("=== 创建 AgentDB 资源 ===")

    subnet = st.get("subnet_id")
    if not subnet:
        print(" 未配置 AgentDB 专区子网；请先确认 ap-guangzhou-agentdb 可用")
        print(" 提示：现有广州 VPC 均无该专区子网，需先开通专区白名单")
        return 2

    try:
        r = adb.create_clusters(vpc_id=st.get("vpc_id", VPC_ID), subnet_id=subnet)
        print(f" CreateClusters 已提交: {json.dumps(r, ensure_ascii=False)[:200]}")
    except AgentDBError as exc:
        print(f" CreateClusters 失败: {exc}")
        return 1

    cid = (r.get("ClusterIds") or [None])[0]
    if not cid:
        print(" 未返回 ClusterId，需通过 DescribeResourcesByDealName 查询")
        return 1
    st.update({"cluster_id": cid})
    save_state(st)

    print(" 等待实例 running ...")
    adb.wait_cluster(cid)

    print(" 开通 AI 缓存 ...")
    r = adb.create_workspace(cid)
    op = r.get("OperationId")
    res = adb.wait_operation(op)
    print(f"  AI 缓存已开通: {json.dumps(res.get('Result'), ensure_ascii=False)[:300]}")
    st.update({"workspace": res.get("Result")})
    save_state(st)
    return 0


def cleanup(adb: AgentDB) -> int:
    st = load_state()
    print("=== 清理 AgentDB 资源 ===")
    cid = st.get("cluster_id")
    if not cid:
        print(" 无记录，尝试扫描全部实例")
        r = adb.describe_clusters(limit=50)
        for x in (r.get("ClusterSet") or []):
            if x.get("Status") == "running":
                print(f"  发现 running 实例 {x.get('ClusterId')}，需手工确认归属")
        return 0

    # 先删分支
    try:
        fam = adb.describe_family(cid)
        members = fam.get("Members") or []
        for m in members:
            if m.get("ParentWorkspaceId"):
                print(f" 删除分支 {m.get('WorkspaceName')} ({m.get('WorkspaceId')}) ...")
                try:
                    r = adb.delete_workspace(workspace_id=m["WorkspaceId"])
                    if r.get("OperationId"):
                        adb.wait_operation(r["OperationId"])
                except AgentDBError as exc:
                    print(f"  失败（有子分支时不可删）: {exc}")
    except AgentDBError as exc:
        print(f" 查询家族失败: {exc}")

    print(f" 删除主实例 {cid} ...")
    try:
        ws = adb.describe_workspace(cid)
        wid = ws.get("WorkspaceId")
        vol = ws.get("VolUuid")
        r = adb.delete_workspace(workspace_id=wid, vol_uuid=vol, is_main=True)
        if r.get("OperationId"):
            adb.wait_operation(r["OperationId"])
        print(" 主实例已删除")
    except AgentDBError as exc:
        print(f" 删除失败: {exc}")
        return 1
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--probe", action="store_true")
    g.add_argument("--create", action="store_true")
    g.add_argument("--cleanup", action="store_true")
    args = ap.parse_args()

    adb = AgentDB()
    if args.probe:
        return probe(adb)
    if args.create:
        return create(adb)
    return cleanup(adb)


if __name__ == "__main__":
    sys.exit(main())
