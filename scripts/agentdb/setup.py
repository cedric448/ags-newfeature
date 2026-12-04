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
    """只读探测：确认 AgentDB 专区是否对本账号开放。不发创建请求。"""
    print("=== AgentDB 只读探测 ===")
    print(f"region={REGION} 目标专区={AGENTDB_ZONE}")
    print()

    ok = True

    # 1) 关键判据：DescribeZones 中 IsSupportAgentDb=1 的可用区
    print("[1] 查询支持 AgentDB 的可用区（IsSupportAgentDb=1）")
    try:
        hits = adb.find_agentdb_zones()
        if hits:
            for region, zone in hits:
                print(f"    ✅ {region} / {zone}")
        else:
            print("    ❌ 没有任何可用区 IsSupportAgentDb=1")
            print("    → AgentDB 专区尚未对本账号开放")
            ok = False
    except AgentDBError as exc:
        print(f"    ❌ 查询失败: {exc}")
        ok = False

    # 2) 目标专区是否出现在可用区列表中
    print()
    print("[2] 目标可用区是否存在于列表")
    try:
        r = adb.describe_zones()
        allz = [z.get("Zone") for reg in (r.get("RegionSet") or [])
                for z in (reg.get("ZoneSet") or [])]
        gz = sorted({z for z in allz if z and z.startswith("ap-guangzhou")})
        print(f"    广州可用区: {gz}")
        if AGENTDB_ZONE in allz:
            print(f"    ✅ 包含 {AGENTDB_ZONE}")
        else:
            print(f"    ❌ 不包含 {AGENTDB_ZONE}（专区未上线）")
            ok = False
    except AgentDBError as exc:
        print(f"    查询失败: {exc}")

    # 3) 接口可用性
    print()
    print("[3] 接口可用性")
    for action in ("CreateWorkspace", "CreateWorkspaceBranch", "DeleteWorkspace",
                   "DescribeWorkspaceFamily", "DescribeResourcesByDealName"):
        try:
            adb.call(action, {})
            print(f"    {action}: 意外成功")
        except AgentDBError as exc:
            msg = str(exc)
            if "InvalidAction" in msg:
                print(f"    ❌ {action}: 接口不存在")
                ok = False
            else:
                print(f"    ✅ {action}: 可调用（报缺参，说明已开放）")

    # 4) 现有实例
    print()
    print("[4] 现有实例")
    try:
        r = adb.describe_clusters(limit=50)
        print(f"    共 {r.get('TotalCount')} 个")
        for x in (r.get("ClusterSet") or []):
            print(f"    {x.get('ClusterId')} {x.get('Status')} {x.get('Zone')}")
    except AgentDBError as exc:
        print(f"    查询失败: {exc}")

    print()
    print("=" * 60)
    if ok:
        print("结论：AgentDB 专区可用，可执行 --create")
        return 0
    print("结论：AgentDB 专区不可用（IsSupportAgentDb=0 / 专区未上线）")
    print("需联系平台开通 AgentDB 专区后再执行")
    return 1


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
