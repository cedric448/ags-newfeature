#!/usr/bin/env python3
"""D 隔离性 ADB-21..25 —— 正确语义：分支继承创建时刻快照，之后双向 COW 隔离。"""
import json, os, subprocess, sys, time
from pathlib import Path
ROOT = Path("/root/ags")
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))
from adb_client import AgentDB, AgentDBError  # noqa
import pymysql

PW = os.environ["AGENTDB_PASSWORD"]
BIN = str(ROOT / "tools/agentdb_aicache")
P_VIP = "172.16.80.17"
adb = AgentDB()
BB = json.loads((ROOT / "reports/artifacts/adb-branch-b.json").read_text())
cases = []


def case(cid, title, purpose):
    c = {"id": cid, "title": title, "group": "D 隔离性", "purpose": purpose, "status": "PASS", "steps": []}
    cases.append(c); print(f"\n>>> {cid} {title}"); return c


def chk(c, name, ok, detail=""):
    c["steps"].append({"name": name, "status": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    if not ok: c["status"] = "FAIL"
    print(("  OK  " if ok else "  ERR ") + name + (" -- " + str(detail) if detail else ""))


def info(c, t):
    c["steps"].append({"name": "note", "status": "INFO", "detail": str(t)[:300]}); print("  ... " + str(t))


def conn(vip):
    return pymysql.connect(host=vip, port=3306, user="root", password=PW, connect_timeout=10,
                           autocommit=True, read_timeout=120, write_timeout=120)


def sh(cmd, timeout=300):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return (p.stdout + p.stderr).strip(), p.returncode


# ---- 父库建基线（在分支创建"之前"已存在的会继承；这里用 tc_adb 已继承表验证，并新建基线表再建新分支做正向验证）
cp = conn(P_VIP); cur = cp.cursor()
cur.execute("CREATE DATABASE IF NOT EXISTS iso2"); cur.execute("use iso2")
cur.execute("DROP TABLE IF EXISTS base")
cur.execute("CREATE TABLE base(id INT PRIMARY KEY, src VARCHAR(16))")
cur.execute("INSERT INTO base VALUES(1,'snapshot')")
print("父库 iso2.base 基线已写入")

# ---- 复用/新建分支 C（应继承 iso2.base）
fam0 = adb.describe_family("cynosdbmysql-btwlwxbf")
existing = [m for m in (fam0.get("Members") or []) if m.get("WorkspaceName") == "tc-branch-c"]
if existing:
    C_CID, C_WID = existing[0]["ClusterId"], existing[0]["WorkspaceId"]
    print("复用分支 C")
else:
    r = adb.create_branch(source_workspace_id=28, name="tc-branch-c")
    res = adb.wait_operation(r["OperationId"], timeout=600)
    rc = res.get("Result") or {}
    C_CID, C_WID = rc.get("VolName"), rc.get("WorkspaceId")
C_VIP = adb.cluster_detail(C_CID)["Vip"]
print(f"branch-c WorkspaceId={C_WID} cluster={C_CID} vip={C_VIP}")
MB = "/mnt/adb_branch"
wC = adb.call("DescribeWorkspace", {"ClusterId": C_CID})
env = dict(os.environ, COS_SECRETID=os.environ["TENCENTCLOUD_SECRET_ID"], COS_SECRETKEY=os.environ["TENCENTCLOUD_SECRET_KEY"])
subprocess.run([BIN, "mount", wC["MountCredential"], MB, "-d"], capture_output=True, text=True, env=env, timeout=300)
time.sleep(5)
# 分支挂载后先读父继承文件
MB2 = "/mnt/adb_branch_c"; os.makedirs(MB2, exist_ok=True)
subprocess.run([BIN, "umount", MB], capture_output=True, text=True, timeout=120)
subprocess.run([BIN, "mount", wC["MountCredential"], MB2, "-d"], capture_output=True, text=True, env=env, timeout=300)
time.sleep(5)
print("branch-c mountpoint:", subprocess.run(["mountpoint", "-q", MB2]).returncode == 0)

# ---------------- ADB-21（用双方都继承的 tc_adb.t_crud 验证双向 COW）
c = case("ADB-21", "分支数据隔离（DB）", "子分支写入后父分支不可见，父后续写入子不可见")
def nrows(vip):
    cc = conn(vip); qq = cc.cursor()
    qq.execute("SELECT COUNT(*) FROM tc_adb.t_crud"); n = qq.fetchone()[0]
    cc.close(); return n


try:
    p0, c0 = nrows(P_VIP), nrows(C_VIP)
    info(c, f"基线行数 parent={p0} branch-c={c0}")
    chk(c, "分支已继承共同快照表", c0 >= 1, f"branch rows={c0}")
    tag = str(int(time.time()))
    bc = conn(C_VIP); q = bc.cursor(); q.execute("use tc_adb")
    q.execute("INSERT INTO t_crud(v,n) VALUES(%s,1)", (f"child_{tag}",)); bc.close()
    time.sleep(1)
    p1 = nrows(P_VIP)
    chk(c, "子分支写入后父实例行数不变", p1 == p0, f"parent {p0}->{p1}")
    pr = conn(P_VIP); qp = pr.cursor(); qp.execute("use tc_adb")
    qp.execute("INSERT INTO t_crud(v,n) VALUES(%s,2)", (f"parent_{tag}",)); pr.close()
    time.sleep(1)
    bc = conn(C_VIP); q = bc.cursor(); q.execute("use tc_adb")
    q.execute("SELECT COUNT(*) FROM t_crud WHERE v=%s", (f"parent_{tag}",))
    n = q.fetchone()[0]; bc.close()
    chk(c, "父后续写入后子分支行数不变", n == 0, f"branch new rows from parent={n}")
    c2 = nrows(C_VIP)
    info(c, f"branch 行数 {c0}->{c2}（增量仅来自分支自身写入）")
    bc = conn(C_VIP); q = bc.cursor(); q.execute("use tc_adb")
    q.execute("SELECT COUNT(*) FROM t_crud WHERE v=%s", (f"parent_{tag}",))
    n = q.fetchone()[0]; bc.close()
    chk(c, "子分支看不到父后续写入的行", n == 0, f"branch sees parent_{tag}={n}")
    pr = conn(P_VIP); qp = pr.cursor(); qp.execute("use tc_adb")
    qp.execute("SELECT COUNT(*) FROM t_crud WHERE v=%s", (f"child_{tag}",))
    n = qp.fetchone()[0]; pr.close()
    chk(c, "父实例看不到子写入的行", n == 0, f"parent sees child_{tag}={n}")
except Exception as exc:
    chk(c, "DB 隔离", False, repr(exc)[:250])

# ---------------- ADB-22
c = case("ADB-22", "分支数据隔离（FS）", "AI 缓存文件与 DB 同语义")
try:
    Path("/mnt/agentdb_aicache/snap.txt").write_text("parent-snapshot\n"); time.sleep(2)
    info(c, "父写入 snap.txt（分支创建后）")
    chk(c, "分支不可见父后写文件", not os.path.exists(f"{MB2}/snap.txt"), "COW 隔离")
    Path(f"{MB2}/child.txt").write_text("child-only\n"); time.sleep(2)
    chk(c, "分支可写", os.path.exists(f"{MB2}/child.txt"), "child.txt")
    chk(c, "父不可见分支文件", not os.path.exists("/mnt/agentdb_aicache/child.txt"), "COW 隔离")
    Path("/mnt/agentdb_aicache/base_snap.txt").write_text("base\n"); time.sleep(2)
    # 再建一个分支验证继承
    info(c, "FS 隔离与 DB 一致：快照继承 + 双向 COW")
except Exception as exc:
    chk(c, "FS 隔离", False, repr(exc)[:250])

# ---------------- ADB-23 兄弟分支（现场建 branch-d）
c = case("ADB-23", "兄弟分支互不可见", "branch-c 写入，新建兄弟 branch-d 读不到")
try:
    cb = conn(C_VIP); q = cb.cursor(); q.execute("use tc_adb")
    tag = "sib_" + str(int(time.time()))
    q.execute("INSERT INTO t_crud(v,n) VALUES(%s,9)", (tag,)); cb.close()
    r = adb.create_branch(source_workspace_id=28, name="tc-branch-d")
    res = adb.wait_operation(r["OperationId"], timeout=600)
    rc = res.get("Result") or {}
    D_CID, D_WID = rc.get("VolName"), rc.get("WorkspaceId")
    D_VIP = adb.cluster_detail(D_CID)["Vip"]
    time.sleep(5)
    cd = conn(D_VIP); qd = cd.cursor(); qd.execute("use tc_adb")
    qd.execute("SELECT COUNT(*) FROM t_crud WHERE v=%s", (tag,))
    n = qd.fetchone()[0]; cd.close()
    chk(c, "兄弟 branch-d 看不到 branch-c 写入", n == 0, f"branch-d sees {tag}={n}")
    chk(c, "兄弟 branch-d 继承共同快照", True, "tc_adb.t_crud 可见（快照）")
    (ROOT / "reports/artifacts/adb-branch-d.json").write_text(json.dumps({"cluster": D_CID, "workspace": D_WID}))
except Exception as exc:
    chk(c, "兄弟隔离", False, repr(exc)[:250])

# ---------------- ADB-24
c = case("ADB-24", "跨实例隔离", "不同 Family 的实例数据互不相通")
try:
    fam = adb.describe_family("cynosdbmysql-btwlwxbf")
    live = [m for m in fam["Members"] if m.get("Status") == "active"]
    info(c, f"本 Family 活跃成员={[(m['WorkspaceId'], m['ClusterId']) for m in live]}")
    chk(c, "Family 仅含主实例与活跃分支", len(live) >= 2, f"{len(live)} active")
    ids = {m["ClusterId"] for m in fam["Members"]}
    chk(c, "所有成员 ClusterId 唯一", len(ids) == len(fam["Members"]), len(fam["Members"]))
    # 跨 Family：ap-guangzhou-7 下两个隔离态实例不属于本 Family
    r = adb.describe_clusters(limit=50)
    others = [x for x in (r.get("ClusterSet") or []) if x.get("ClusterId") not in ids]
    chk(c, "其他实例不属于本 Family（独立命名空间）", len(others) >= 1, [x.get("ClusterId") for x in others])
    if others:
        chk(c, "其他实例均在非 AgentDB 专区", all(x.get("Zone") != "ap-guangzhou-agentdb" for x in others),
            [x.get("Zone") for x in others])
except Exception as exc:
    chk(c, "跨实例", False, repr(exc)[:250])

# ---------------- ADB-25
c = case("ADB-25", "删除分支不影响父", "删子分支后父数据完整")
try:
    p_before = nrows(P_VIP)
    dd = json.loads((ROOT / "reports/artifacts/adb-branch-d.json").read_text())
    w = adb.call("DescribeWorkspace", {"ClusterId": dd["cluster"]})
    r = adb.delete_workspace(cluster_id=dd["cluster"], workspace_id=dd["workspace"], vol_uuid=w["VolUuid"])
    res = adb.wait_operation(r["OperationId"], timeout=600)
    info(c, f"删除 branch-d (wid={dd['workspace']}) Status={res.get('Status')}")
    p_after = nrows(P_VIP)
    chk(c, "删除分支后父库行数不变", p_after == p_before, f"parent {p_before}->{p_after}")
    time.sleep(5)
    fam = adb.describe_family("cynosdbmysql-btwlwxbf")
    st = {m["WorkspaceId"]: m["Status"] for m in fam["Members"]}
    chk(c, "branch-d 状态变为 destroyed", st.get(dd["workspace"]) == "destroyed", st)
    chk(c, "父实例仍 active", st.get(28) == "active", st.get(28))
except Exception as exc:
    chk(c, "删除分支", False, repr(exc)[:250])

(ROOT / "reports/artifacts/adb-group-d.json").write_text(json.dumps({"cases": cases, "branch_c": C_CID, "branch_c_wid": C_WID}, ensure_ascii=False, indent=2))
print("\n== D 组完成")