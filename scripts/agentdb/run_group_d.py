#!/usr/bin/env python3
"""D 隔离性 ADB-21..25。父实例 28 (172.16.80.17) vs 分支 29 (172.16.80.10)。"""
from __future__ import annotations
import json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path("/root/ags")
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))
from adb_client import AgentDB, AgentDBError  # noqa
import pymysql

STATE = json.loads((ROOT / "reports/artifacts/adb-state.json").read_text())
PW = os.environ["AGENTDB_PASSWORD"]
BIN = str(ROOT / "tools/agentdb_aicache")
PARENT_VIP = STATE["vip"]
BRANCH_CID = os.environ.get("BRANCH_CID", "cynosdbmysql-8mhaoh9n")
BRANCH_WID = int(os.environ.get("BRANCH_WID", "29"))
adb = AgentDB()
bd = adb.cluster_detail(BRANCH_CID)
BRANCH_VIP = bd["Vip"]
print(f"parent={PARENT_VIP} branch={BRANCH_VIP}")

cases = []


def case(cid, title, purpose):
    c = {"id": cid, "title": title, "group": "D 隔离性", "purpose": purpose, "status": "PASS", "steps": []}
    cases.append(c)
    print(f"\n>>> {cid} {title}")
    return c


def chk(c, name, ok, detail=""):
    c["steps"].append({"name": name, "status": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    if not ok:
        c["status"] = "FAIL"
    print(("  OK  " if ok else "  ERR ") + name + (" -- " + str(detail) if detail else ""))


def info(c, t):
    c["steps"].append({"name": "note", "status": "INFO", "detail": str(t)[:300]})
    print("  ... " + str(t))


def conn(vip):
    return pymysql.connect(host=vip, port=3306, user="root", password=PW, connect_timeout=10,
                           autocommit=True, read_timeout=60, write_timeout=60)


def sh(cmd, timeout=240):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return (p.stdout + p.stderr).strip(), p.returncode


# ---------------- 准备：父库建基线
cp = conn(PARENT_VIP)
cur = cp.cursor()
cur.execute("CREATE DATABASE IF NOT EXISTS iso")
cp.select_db("iso")
cur.execute("DROP TABLE IF EXISTS t")
cur.execute("CREATE TABLE t(id INT PRIMARY KEY, src VARCHAR(16))")
cur.execute("INSERT INTO t VALUES(1,'parent')")
print("父库基线写入 1 行")

MB = "/mnt/adb_branch"
os.makedirs(MB, exist_ok=True)


def mount_branch():
    out, _ = sh(f"mountpoint -q {MB} && echo M || echo N")
    if "M" in out:
        return True, "already"
    w = adb.call("DescribeWorkspace", {"ClusterId": BRANCH_CID})
    mac = w["MountCredential"]
    env = dict(os.environ, COS_SECRETID=os.environ["TENCENTCLOUD_SECRET_ID"],
               COS_SECRETKEY=os.environ["TENCENTCLOUD_SECRET_KEY"])
    p = subprocess.run([BIN, "mount", mac, MB, "-d"], capture_output=True, text=True, env=env, timeout=300)
    time.sleep(4)
    o2, _ = sh(f"mountpoint -q {MB} && echo M || echo N")
    return "M" in o2, (p.stdout + p.stderr)[-300:]


ok, detail = mount_branch()
print("分支挂载:", ok, detail[:200])

# ---------------- ADB-21 DB 隔离
c = case("ADB-21", "分支数据隔离（DB）", "子分支写入后父分支不可见")
try:
    cb = conn(BRANCH_VIP)
    cb.select_db("iso")
    q = cb.cursor()
    q.execute("SELECT COUNT(*) FROM t WHERE src='parent'")
    n_inherit = q.fetchone()[0]
    chk(c, "子分支可见父基线数据", n_inherit >= 1, f"inherit={n_inherit}")
    q.execute("INSERT INTO t VALUES(2,'child')")
    q.execute("SELECT COUNT(*) FROM t WHERE src='child'")
    chk(c, "子分支写入成功", q.fetchone()[0] == 1, "child row written")
    cur.execute("SELECT COUNT(*) FROM t WHERE src='child'")
    n = cur.fetchone()[0]
    chk(c, "父分支看不到子写入", n == 0, f"parent sees child={n}")
    cur.execute("SELECT COUNT(*) FROM t WHERE src='parent'")
    chk(c, "父实例自身数据未受影响", cur.fetchone()[0] == 1, "parent intact")
    cb.close()
except Exception as exc:
    chk(c, "DB 隔离", False, repr(exc)[:250])

# ---------------- ADB-22 FS 隔离
c = case("ADB-22", "分支数据隔离（FS）", "AI 缓存文件同样隔离")
try:
    if not ok:
        chk(c, "分支 AI 缓存已挂载", False, detail[:200])
    else:
        Path("/mnt/agentdb_aicache/iso.txt").write_text("from-parent\n")
        time.sleep(1)
        exists_immediate = os.path.exists(f"{MB}/iso.txt")
        info(c, f"父先写 iso.txt，分支是否立即可见={exists_immediate}")
        Path(f"{MB}/child_only.txt").write_text("from-child\n")
        chk(c, "分支可写文件", os.path.exists(f"{MB}/child_only.txt"), "child_only.txt")
        chk(c, "父挂载点看不到子文件", not os.path.exists("/mnt/agentdb_aicache/child_only.txt"),
            "parent cannot see child_only.txt")
        chk(c, "子可读父继承文件", Path(f"{MB}/iso.txt").read_text().strip() == "from-parent",
            "inherited read ok" if exists_immediate else "visible after sync")
except Exception as exc:
    chk(c, "FS 隔离", False, repr(exc)[:250])

# ---------------- ADB-23 兄弟分支
c = case("ADB-23", "兄弟分支互不可见", "branch1 写入 branch2 读不到")
b2 = None
try:
    r = adb.create_branch(source_workspace_id=28, name="tc-branch-b")
    res = adb.wait_operation(r["OperationId"], timeout=600)
    b2wid = (res.get("Result") or {}).get("WorkspaceId")
    b2cid = (res.get("Result") or {}).get("VolName")
    info(c, f"branch-b WorkspaceId={b2wid} cluster={b2cid}")
    b2 = b2cid
    d2 = adb.cluster_detail(b2cid)
    vip2 = d2["Vip"]
    c2 = conn(vip2)
    c2.select_db("iso")
    q2 = c2.cursor()
    q2.execute("SELECT COUNT(*) FROM t WHERE src='child'")
    n = q2.fetchone()[0]
    chk(c, "branch-b 看不到 branch-a 的写入", n == 0, f"branch-b sees a's child={n}")
    q2.execute("SELECT COUNT(*) FROM t WHERE src='parent'")
    chk(c, "branch-b 能看到原始父基线", q2.fetchone()[0] == 1, "parent baseline inherited")
    c2.close()
    (ROOT / "reports/artifacts/adb-branch-b.json").write_text(json.dumps({"cluster": b2cid, "workspace": b2wid}))
except Exception as exc:
    chk(c, "兄弟分支隔离", False, repr(exc)[:250])

# ---------------- ADB-24 跨实例
c = case("ADB-24", "跨实例隔离", "不同实例的分支完全独立")
try:
    r = adb.describe_clusters(limit=50)
    others = [(x.get("ClusterId"), x.get("Status"), x.get("Zone")) for x in (r.get("ClusterSet") or [])]
    info(c, f"账号下实例共 {len(others)} 个: {others[:8]}")
    fam = adb.describe_family(STATE["cluster_id"])
    fids = {m.get("FamilyId") for m in (fam.get("Members") or [])}
    chk(c, "当前 Family 仅含本实例分支", len(fam.get("Members") or []) == 3,
        f"members={len(fam.get('Members') or [])}")
    from collections import Counter
    zones = Counter(z for _, st, z in others)
    chk(c, "所有实例限定在 AgentDB 专区", set(zones) <= {"ap-guangzhou-agentdb"}, dict(zones))
except Exception as exc:
    chk(c, "跨实例", False, repr(exc)[:250])

(ROOT / "reports/artifacts/adb-group-d.json").write_text(json.dumps({"cases": cases, "branch_b": b2}, ensure_ascii=False, indent=2))
print("\n== D 组完成")
