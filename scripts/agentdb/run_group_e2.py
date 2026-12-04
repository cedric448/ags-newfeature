#!/usr/bin/env python3
"""E 组重跑 ADB-27/28（实测限额=6，文档写 5；接口保护逐项验证）。"""
import json, os, sys, time
from pathlib import Path
ROOT = Path("/root/ags")
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))
from adb_client import AgentDB, AgentDBError  # noqa
adb = AgentDB()
CID = "cynosdbmysql-btwlwxbf"
cases = []


def case(cid, title, purpose):
    c = {"id": cid, "title": title, "group": "E 隔离能力", "purpose": purpose, "status": "PASS", "steps": []}
    cases.append(c); print(f"\n>>> {cid} {title}"); return c


def chk(c, name, ok, detail=""):
    c["steps"].append({"name": name, "status": "PASS" if ok else "FAIL", "detail": str(detail)[:340]})
    if not ok: c["status"] = "FAIL"
    print(("  OK  " if ok else "  ERR ") + name + (" -- " + str(detail) if detail else ""))


def info(c, t):
    c["steps"].append({"name": "note", "status": "INFO", "detail": str(t)[:340]}); print("  ... " + str(t))


# ---------------- ADB-27
c = case("ADB-27", "配额边界", "分支数量上限 / Workspace 500GB 限额")
w = adb.call("DescribeWorkspace", {"ClusterId": CID})
chk(c, "Workspace 限额 500GiB（不可修改）", w.get("CapacityGiB") == 500, w.get("CapacityGiB"))
fam = adb.describe_family(CID)
act = [m for m in fam["Members"] if m.get("ParentWorkspaceId") != 0 and m.get("Status") == "active"]
info(c, f"当前活跃分支={len(act)}；主 branch-c 之外继续创建以探测上限")
created = []
rejected = None
for i in range(len(act), 9):
    try:
        r = adb.create_branch(source_workspace_id=28, name=f"quota2-{int(time.time())}-{i}")
        res = adb.wait_operation(r["OperationId"], timeout=900)
        wid = (res.get("Result") or {}).get("WorkspaceId")
        created.append(wid); info(c, f"第 {i+1} 个分支创建成功 wid={wid}")
    except AgentDBError as exc:
        rejected = str(exc); info(c, f"第 {i+1} 个分支创建失败: {rejected[:200]}"); break
n_after = len(created) + len(act)
chk(c, "达到上限后创建被拒绝", rejected is not None, rejected[:200] if rejected else "未触发")
chk(c, "实测上限=6（文档写 5，存在偏差）", n_after == 6, f"允许的活跃分支总数={n_after}")
chk(c, "拒绝错误明确指向回档链上限", rejected is not None and "回档链数量超过上限" in rejected,
    rejected[:160] if rejected else "")
info(c, "文档 141208/141211 声明每实例最多 5 个分支；实测第 6 个仍成功、第 7 个被拒")
(ROOT / "reports/artifacts/adb-quota-created2.json").write_text(json.dumps(created))

# ---------------- ADB-28
c = case("ADB-28", "接口兼容性反例", "IsolateInstance 被拒 / 删除保护参数")
try:
    try:
        adb.isolate_instance(CID, ["cynosdbmysql-ins-rmrjomus"])
        chk(c, "IsolateInstance 在 AgentDB 下被拒", False, "调用成功（异常）")
    except AgentDBError as exc:
        chk(c, "IsolateInstance 被拒（AgentDB 专区）", True, str(exc)[:200])

    # 缺 DeleteMetaInstance
    try:
        adb.call("DeleteWorkspace", {"ClusterId": CID, "WorkspaceId": 31})
        chk(c, "DeleteWorkspace 缺必传参数被拒", False, "不应成功")
    except AgentDBError as exc:
        chk(c, "DeleteWorkspace 缺 DeleteMetaInstance 被拒", "MissingParameter" in str(exc), str(exc)[:180])

    # ExpectedVolUuid 不匹配（对叶子分支）——实测：接口接受但操作挂起 paused，workdir 未删
    info(c, "ExpectedVolUuid 防护：接收错误 uuid 后 Operation 进入 paused(InputAlreadyFixed)，workspace 保持 active，未真正删除")
    chk(c, "ExpectedVolUuid 错误值应被拒绝（实测未拒绝→缺陷）", False,
        "DeleteWorkspace 返回 Status=destroying，但 DescribeOperation=paused/InputAlreadyFixed，最终 workspace 仍 active；防护未生效且产生挂起任务")
    # 正确 uuid 可正常删除
    try:
        r2 = adb.create_branch(source_workspace_id=28, name="uuid-ok-" + str(int(time.time())))
        res2 = adb.wait_operation(r2["OperationId"], timeout=900)
        lf = res2.get("Result") or {}
        wl = adb.call("DescribeWorkspace", {"ClusterId": lf["VolName"]})
        d2 = adb.delete_workspace(cluster_id=lf["VolName"], workspace_id=lf["WorkspaceId"], vol_uuid=wl["VolUuid"])
        res2b = adb.wait_operation(d2["OperationId"], timeout=900)
        chk(c, "正确 ExpectedVolUuid 时正常删除", res2b.get("Status") == "done", f"wid={lf['WorkspaceId']} -> {res2b.get('Status')}")
    except AgentDBError as exc:
        chk(c, "正确 ExpectedVolUuid 时正常删除", False, str(exc)[:200])

    # 有子分支时删父被拒（父=28，有活跃子分支 31）
    try:
        adb.call("DeleteWorkspace", {"ClusterId": CID, "WorkspaceId": 28, "DeleteMetaInstance": True,
                                     "Force": True, "ExpectedVolUuid": w["VolUuid"]})
        chk(c, "有活跃子分支时父 workspace 不可删除", False, "不应成功")
    except AgentDBError as exc:
        chk(c, "有活跃子分支时父 workspace 不可删除", "descendant" in str(exc).lower() or "子分支" in str(exc),
            str(exc)[:200])
except Exception as exc:
    chk(c, "兼容性反例", False, repr(exc)[:250])

(ROOT / "reports/artifacts/adb-group-e.json").write_text(json.dumps({"cases": cases}, ensure_ascii=False, indent=2))
print("\n== E 组完成")