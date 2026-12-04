#!/usr/bin/env python3
"""删除所有活跃非主分支（默认保留 tc-branch-c）。"""
import sys, json, time, argparse, os
from pathlib import Path
ROOT = Path("/root/ags")
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))
from adb_client import AgentDB, AgentDBError  # noqa

ap = argparse.ArgumentParser()
ap.add_argument("--all", action="store_true", help="删除全部活跃分支（不保留 tc-branch-c）")
args = ap.parse_args()

a = AgentDB()
KEEP = set() if args.all else set(os.environ.get("KEEP", "tc-branch-c").split(","))
CID = "cynosdbmysql-btwlwxbf"
fam = a.describe_family(CID)
targets = [m for m in fam["Members"]
           if m.get("ParentWorkspaceId") != 0 and m.get("Status") == "active" and m["WorkspaceName"] not in KEEP]
print("to delete:", [(m["WorkspaceId"], m["WorkspaceName"]) for m in targets])
for m in targets:
    try:
        r = a.delete_workspace(cluster_id=m["ClusterId"], workspace_id=m["WorkspaceId"], vol_uuid=m["VolUuid"])
        res = a.wait_operation(r["OperationId"], timeout=900)
        print(f"  deleted wid={m['WorkspaceId']} status={res.get('Status')}")
    except AgentDBError as exc:
        print(f"  ERR wid={m['WorkspaceId']}: {str(exc)[:160]}")
time.sleep(5)
fam = a.describe_family(CID)
act = [m for m in fam["Members"] if m.get("ParentWorkspaceId") != 0 and m.get("Status") == "active"]
print("active branches:", [(m["WorkspaceId"], m["WorkspaceName"]) for m in act])