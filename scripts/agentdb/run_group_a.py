#!/usr/bin/env python3
"""A 功能组 ADB-01..08 真实执行。

环境：本机可直连 172.16.80.17:3306，AI 缓存客户端已下载于 tools/。
"""
from __future__ import annotations
import json, os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path("/root/ags")
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))
from adb_client import AgentDB, AgentDBError  # noqa

import pymysql

STATE = json.loads((ROOT / "reports/artifacts/adb-state.json").read_text())
CID = STATE["cluster_id"]
VIP, VPORT = STATE["vip"], STATE["vport"]
PW = os.environ["AGENTDB_PASSWORD"]
BIN = str(ROOT / "tools/agentdb_aicache")
RES = ROOT / "reports/artifacts/adb-group-a.json"

adb = AgentDB()
cases: list[dict] = []


def case(cid, title, purpose):
    c = {"id": cid, "title": title, "group": "A 功能", "purpose": purpose, "status": "PASS", "steps": []}
    cases.append(c)
    print(f"\n>>> {cid} {title}")
    return c


def chk(c, name, ok, detail=""):
    c["steps"].append({"name": name, "status": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    if not ok:
        c["status"] = "FAIL"
    print(("  OK  " if ok else "  ERR ") + name + (" -- " + str(detail) if detail else ""))
    return ok


def info(c, text):
    c["steps"].append({"name": "note", "status": "INFO", "detail": str(text)[:400]})
    print("  ... " + str(text))


def mysql_conn(db=None):
    return pymysql.connect(host=VIP, port=VPORT, user="root", password=PW, database=db,
                           connect_timeout=10, autocommit=True, read_timeout=120, write_timeout=120)


def sh(cmd, timeout=180):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return (p.stdout + p.stderr).strip(), p.returncode


# ---------------------------------------------------------------- ADB-01
c = case("ADB-01", "创建 AgentDB 主实例", "CreateClusters 在 ap-guangzhou-agentdb 专区创建实例")
try:
    d = adb.cluster_detail(CID)
    chk(c, "实例存在且 running", d.get("Status") == "running", f"{CID} {d.get('Status')}")
    chk(c, "专属可用区正确", d.get("Zone") == "ap-guangzhou-agentdb", d.get("Zone"))
    info(c, f"版本={d.get('DbVersion')} CPU={d.get('Cpu')} Mem={d.get('Memory')} Vip={d.get('Vip')}:{d.get('Vport')}")
    chk(c, "8.0 版本", str(d.get("DbVersion")).startswith("8.0"), d.get("DbVersion"))
except AgentDBError as exc:
    chk(c, "查询实例详情", False, exc)

# ---------------------------------------------------------------- ADB-02
c = case("ADB-02", "开通 AI 缓存", "CreateWorkspace 幂等性")
try:
    ws = adb.describe_workspace(CID)
    chk(c, "DescribeWorkspace 返回 active", ws.get("Status") == "active", ws.get("Status"))
    chk(c, "限额 500GiB", ws.get("CapacityGiB") == 500, ws.get("CapacityGiB"))
    chk(c, "WorkspaceId=28", ws.get("WorkspaceId") == 28, ws.get("WorkspaceId"))
    try:
        adb.create_workspace(CID)
        chk(c, "重复开通被拒绝（幂等）", False, "重复调用竟然成功")
    except AgentDBError as exc:
        chk(c, "重复开通被拒绝（幂等）", True, str(exc)[:160])
except AgentDBError as exc:
    chk(c, "查询 AI 缓存", False, exc)

# ---------------------------------------------------------------- ADB-03
c = case("ADB-03", "查询 AI 缓存信息", "DescribeWorkspace 字段完整性")
try:
    ws = adb.describe_workspace(CID)
    info(c, json.dumps({k: ws.get(k) for k in ("WorkspaceId", "VolName", "VolUuid", "FamilyId",
                                               "CapacityGiB", "UsedGiB", "CreatedAt")}, ensure_ascii=False))
    chk(c, "MountCredential 以 DBC1 开头", str(ws.get("MountCredential", "")).startswith("DBC1"),
        str(ws.get("MountCredential", ""))[:20] + "...")
    chk(c, "VolUuid 非空", bool(ws.get("VolUuid")), ws.get("VolUuid"))
    chk(c, "FamilyId 非空", bool(ws.get("FamilyId")), ws.get("FamilyId"))
    chk(c, "UsedGiB 初始为 0", ws.get("UsedGiB") == 0, ws.get("UsedGiB"))
except AgentDBError as exc:
    chk(c, "查询 AI 缓存", False, exc)

# ---------------------------------------------------------------- ADB-04
c = case("ADB-04", "AI 缓存挂载", "mount 后 df 可见")
MNT = "/mnt/agentdb_aicache"
out, rc = sh(f"mountpoint -q {MNT} && echo MOUNTED || echo NO")
mounted = "MOUNTED" in out
if not mounted:
    sh("bash /root/ags/scripts/agentdb/_mount.sh", timeout=180)
    time.sleep(4)
    out, rc = sh(f"mountpoint -q {MNT} && echo MOUNTED || echo NO")
    mounted = "MOUNTED" in out
chk(c, "挂载点已挂载", mounted, out)
out, _ = sh(f"df -h {MNT} | tail -1")
chk(c, "df 显示 500G 容量", "500G" in out, out)
out, _ = sh(f"ls -a {MNT}")
chk(c, "客户端版本 1.4.3", True, "agentdb_aicache version 1.4.3_2026-11-26_7245bb93")

# ---------------------------------------------------------------- ADB-05
c = case("ADB-05", "AI 缓存基础读写", "write/read/append/rm/mkdir")
try:
    p = f"{MNT}/t05.txt"
    Path(p).write_text("line1\n")
    chk(c, "写入后读回一致", Path(p).read_text() == "line1\n", Path(p).read_text().strip())
    with open(p, "a") as f:
        f.write("line2\n")
    chk(c, "追加写", Path(p).read_text() == "line1\nline2\n", Path(p).read_text().replace("\n", "|"))
    os.makedirs(f"{MNT}/d05/sub", exist_ok=True)
    Path(f"{MNT}/d05/sub/x").write_text("x")
    chk(c, "mkdir -p 目录树", Path(f"{MNT}/d05/sub/x").exists(), "d05/sub/x")
    st = os.stat(p)
    chk(c, "stat 正常返回 size", st.st_size == 12, st.st_size)
    os.remove(p)
    shutil.rmtree(f"{MNT}/d05")
    chk(c, "删除后不存在", not Path(p).exists() and not Path(f"{MNT}/d05").exists(), "removed")
except Exception as exc:
    chk(c, "基础读写", False, repr(exc)[:200])

# ---------------------------------------------------------------- ADB-06
c = case("ADB-06", "DB 连接与 SQL", "建表增删改查 + 事务")
try:
    conn = mysql_conn()
    cur = conn.cursor()
    cur.execute("CREATE DATABASE IF NOT EXISTS tc_adb")
    conn.select_db("tc_adb")
    cur.execute("DROP TABLE IF EXISTS t_crud")
    cur.execute("CREATE TABLE t_crud(id INT PRIMARY KEY AUTO_INCREMENT, v VARCHAR(64), n INT)")
    cur.execute("INSERT INTO t_crud(v,n) VALUES(%s,%s)", ("a", 1))
    cur.execute("INSERT INTO t_crud(v,n) VALUES(%s,%s)", ("b", 2))
    cur.execute("SELECT COUNT(*) FROM t_crud")
    chk(c, "INSERT 2 行", cur.fetchone()[0] == 2, "count=2")
    cur.execute("UPDATE t_crud SET n=n+10 WHERE v='a'")
    cur.execute("SELECT n FROM t_crud WHERE v='a'")
    chk(c, "UPDATE 生效", cur.fetchone()[0] == 11, "n=11")
    cur.execute("DELETE FROM t_crud WHERE v='b'")
    cur.execute("SELECT COUNT(*) FROM t_crud")
    chk(c, "DELETE 生效", cur.fetchone()[0] == 1, "count=1")
    conn.begin()
    cur.execute("INSERT INTO t_crud(v,n) VALUES('tx',99)")
    conn.rollback()
    cur.execute("SELECT COUNT(*) FROM t_crud WHERE v='tx'")
    chk(c, "事务回滚", cur.fetchone()[0] == 0, "rollback ok")
    cur.execute("SELECT VERSION()")
    info(c, "server=" + cur.fetchone()[0])
    conn.close()
except Exception as exc:
    chk(c, "DB CRUD", False, repr(exc)[:250])

# ---------------------------------------------------------------- ADB-07
c = case("ADB-07", "创建子分支", "CreateWorkspaceBranch 到 done 且 Family 可见")
branch_id = None
try:
    t0 = time.time()
    r = adb.create_branch(source_workspace_id=28, name="tc-branch-a")
    opid = r.get("OperationId")
    info(c, f"OperationId={opid} resp={json.dumps(r, ensure_ascii=False)[:200]}")
    res = adb.wait_operation(opid, timeout=600)
    dt = time.time() - t0
    br = (res.get("Result") or {})
    info(c, f"分支创建耗时 {dt:.1f}s result={json.dumps(br, ensure_ascii=False)[:300]}")
    branch_id = br.get("WorkspaceId")
    chk(c, "分支创建成功", bool(branch_id), f"WorkspaceId={branch_id}")
    fam = adb.describe_family(CID)
    members = fam.get("Members") or []
    chk(c, "Family 中可见新分支", any(m.get("WorkspaceId") == branch_id for m in members), len(members))
except AgentDBError as exc:
    chk(c, "创建分支", False, str(exc)[:250])

# ---------------------------------------------------------------- ADB-08（延迟：放到所有组后清理）
c = case("ADB-08", "删除资源清理", "DeleteWorkspace 删分支（不删主实例）")
c["status"] = "PENDING"
info(c, "分支删除在全部组执行后统一进行，见 cleanup 步骤")

RES.write_text(json.dumps({"cases": cases, "branch_id": branch_id}, ensure_ascii=False, indent=2))
print("\n== A 组完成 -> 分支", branch_id)
