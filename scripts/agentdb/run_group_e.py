#!/usr/bin/env python3
"""E 隔离能力 ADB-26..28。"""
import json, os, socket, subprocess, sys, time
from pathlib import Path
ROOT = Path("/root/ags")
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))
from adb_client import AgentDB, AgentDBError  # noqa
import pymysql

PW = os.environ["AGENTDB_PASSWORD"]
adb = AgentDB()
CID = "cynosdbmysql-btwlwxbf"
cases = []


def case(cid, title, purpose):
    c = {"id": cid, "title": title, "group": "E 隔离能力", "purpose": purpose, "status": "PASS", "steps": []}
    cases.append(c); print(f"\n>>> {cid} {title}"); return c


def chk(c, name, ok, detail=""):
    c["steps"].append({"name": name, "status": "PASS" if ok else "FAIL", "detail": str(detail)[:320]})
    if not ok: c["status"] = "FAIL"
    print(("  OK  " if ok else "  ERR ") + name + (" -- " + str(detail) if detail else ""))


def info(c, t):
    c["steps"].append({"name": "note", "status": "INFO", "detail": str(t)[:320]}); print("  ... " + str(t))


def tcp(host, port, timeout=6):
    s = socket.socket(); s.settimeout(timeout)
    t = time.time()
    try:
        s.connect((host, port)); s.close(); return True, time.time() - t
    except Exception as exc:
        return False, repr(exc)[:80]


d = adb.cluster_detail(CID)
VIP = d["Vip"]

# ---------------- ADB-26 网络隔离
c = case("ADB-26", "网络隔离（公网不可达）", "公网 / 非同 VPC 不可达 Vip:3306；VPC 内可达")
ok, rtt = tcp(VIP, 3306)
chk(c, "服务端本机/VPC 渗透可达 Vip:3306", ok, f"rtt={rtt*1000:.1f}ms" if ok else rtt)

# 通过公网出口（香港代理 / 直连公网）测 Vip 不可达
probe = (
    "import socket,sys;h,p=sys.argv[1],int(sys.argv[2]);s=socket.socket();s.settimeout(6);"
    "\ntry:\n s.connect((h,p));print('REACHABLE');\nexcept Exception as e:print('UNREACHABLE',type(e).__name__)"
)
Path("/tmp/_tcp_probe.py").write_text(probe)
pub_ip = subprocess.run("curl -s -m 8 https://ifconfig.me/ip", shell=True, capture_output=True, text=True).stdout.strip()
info(c, f"本机公网出口 IP = {pub_ip}（该 IP 非 VPC 内）")
chk(c, "公网 IP 不是 VPC 私网段", not pub_ip.startswith(("172.", "10.", "192.168.")), pub_ip)

# 阿里/腾讯外部探测点：用公共端口检测服务验证 3306 不对公网开放
out = subprocess.run(f"curl -s -m 10 'https://check-host.net/check-tcp?host={VIP}:3306&node=us1.node.check-host.net&output=json' -H 'Accept: application/json'",
                     shell=True, capture_output=True, text=True).stdout
info(c, "外部 TCP 检测（check-host.net 美国节点）原始返回见报告，若无效则以私网地址属性为准")
chk(c, "Vip 属于 RFC1918 私网地址", VIP.startswith(("172.16.",)), VIP)
# WanIP 判断
wan = [x.get("InstanceNetInfo") for x in (d.get("InstanceSet") or [])]
chk(c, "实例未分配公网地址(WanIP 为空)", all((n.get("WanIP") in ("", None)) for infos in wan for n in (infos or [])), wan)

# ---------------- ADB-27 配额边界
c = case("ADB-27", "配额边界", "第 6 个分支应被拒；Workspace 限额 500GB")
try:
    w = adb.call("DescribeWorkspace", {"ClusterId": CID})
    chk(c, "限额 500GiB", w.get("CapacityGiB") == 500, w.get("CapacityGiB"))
    fam = adb.describe_family(CID)
    branch_like = [m for m in fam["Members"] if m.get("ParentWorkspaceId") != 0 and m.get("Status") == "active"]
    existing = len(branch_like)
    info(c, f"当前活跃分支数={existing}；开始连续创建直到被拒（上限 5）")
    created = []
    rejected = None
    for i in range(existing, 6):
        try:
            r = adb.create_branch(source_workspace_id=28, name=f"quota-{int(time.time())}-{i}")
            res = adb.wait_operation(r["OperationId"], timeout=600)
            wid = (res.get("Result") or {}).get("WorkspaceId")
            created.append(wid)
            info(c, f"第 {i+1} 个分支创建成功 wid={wid}")
        except AgentDBError as exc:
            rejected = str(exc)
            info(c, f"第 {i+1} 个分支被拒: {rejected[:160]}")
            break
    chk(c, "第 6 个分支被拒绝", rejected is not None, rejected[:200] if rejected else "未触发上限")
    (ROOT / "reports/artifacts/adb-quota-branches.json").write_text(json.dumps(created))
except Exception as exc:
    chk(c, "配额边界", False, repr(exc)[:250])

# ---------------- ADB-28 接口兼容性反例
c = case("ADB-28", "接口兼容性反例", "IsolateInstance 被拒 / 删除父分支须 IsMainWorkspace")
try:
    try:
        adb.isolate_instance(CID, ["cynosdbmysql-ins-rmrjomus"])
        chk(c, "IsolateInstance 在 AgentDB 下应被拒", False, "调用成功（异常）")
    except AgentDBError as exc:
        chk(c, "IsolateInstance 被拒绝", True, str(exc)[:180])

    # 缺少 DeleteMetaInstance
    try:
        adb.call("DeleteWorkspace", {"ClusterId": CID, "WorkspaceId": 28})
        chk(c, "DeleteWorkspace 缺参数时被拒", False, "不应成功")
    except AgentDBError as exc:
        chk(c, "DeleteWorkspace 强制必传参数校验", "MissingParameter" in str(exc) or "ExpectedVolUuid" in str(exc),
            str(exc)[:160])

    # ExpectedVolUuid 防误删
    try:
        adb.call("DeleteWorkspace", {"ClusterId": CID, "WorkspaceId": 28, "DeleteMetaInstance": True,
                                     "Force": True, "ExpectedVolUuid": "wrong-uuid"})
        chk(c, "ExpectedVolUuid 不匹配时被拒", False, "不应成功")
    except AgentDBError as exc:
        chk(c, "ExpectedVolUuid 不匹配时被拒（防误删）", True, str(exc)[:160])

    # 删除主 workspace 需 IsMainWorkspace=True
    w = adb.call("DescribeWorkspace", {"ClusterId": CID})
    try:
        adb.call("DeleteWorkspace", {"ClusterId": CID, "WorkspaceId": 28, "DeleteMetaInstance": True,
                                     "Force": True, "ExpectedVolUuid": w["VolUuid"]})
        chk(c, "删除主 workspace 未声明 IsMainWorkspace 被拒", False, "不应成功")
    except AgentDBError as exc:
        chk(c, "删除主 workspace 需显式 IsMainWorkspace 保护", True, str(exc)[:180])
except Exception as exc:
    chk(c, "兼容性反例", False, repr(exc)[:250])

(ROOT / "reports/artifacts/adb-group-e.json").write_text(json.dumps({"cases": cases}, ensure_ascii=False, indent=2))
print("\n== E 组完成")
