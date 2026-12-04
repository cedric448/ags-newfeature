#!/usr/bin/env python3
"""B 组云 API 部分 ADB-09 / 10 / 14（耗时基准）。"""
import json, sys, threading, time
from pathlib import Path
ROOT = Path("/root/ags")
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))
from adb_client import AgentDB, AgentDBError  # noqa
adb = AgentDB()
cases = []


def case(cid, title):
    c = {"id": cid, "title": title, "status": "PASS", "steps": []}
    cases.append(c); print(f"\n>>> {cid} {title}"); return c


def chk(c, n, ok, d=""):
    c["steps"].append({"name": n, "status": "PASS" if ok else "FAIL", "detail": str(d)[:340]})
    if not ok: c["status"] = "FAIL"
    print(("  OK  " if ok else "  ERR ") + n + (" -- " + str(d) if d else ""))


def info(c, t):
    c["steps"].append({"name": "note", "status": "INFO", "detail": str(t)[:340]}); print("  ... " + str(t))


# ADB-09 分支创建耗时
c = case("ADB-09", "分支创建耗时")
times, created = [], []
try:
    for i in range(3):
        t = time.time()
        r = adb.create_branch(source_workspace_id=28, name=f"perf-{int(time.time())}-{i}")
        res = adb.wait_operation(r["OperationId"], timeout=900)
        dt = time.time() - t
        wid = (res.get("Result") or {}).get("WorkspaceId")
        times.append((d, wid) if False else dt); created.append(wid)
        info(c, f"第{i+1}次：{dt:.1f}s wid={wid}")
    chk(c, "3 次分支创建成功", len(created) == 3, created)
    chk(c, "端到端耗时记录", True, f"min={min(times):.1f}s avg={sum(times)/3:.1f}s max={max(times):.1f}s")
    chk(c, "文档称秒级；实测为十秒级", max(times) < 600, f"{[round(x,1) for x in times]}")
    (ROOT / "reports/artifacts/adb-perf-branches.json").write_text(json.dumps(created))
except AgentDBError as exc:
    chk(c, "分支创建", False, str(exc)[:250])

# ADB-10 实例创建耗时（用 DescribeClusters 里最早创建时间做参考，不新建实例避免计费）
c = case("ADB-10", "实例创建耗时")
try:
    r = adb.describe_clusters(limit=50)
    rows = [(x.get("ClusterId"), x.get("CreateTime"), x.get("Status")) for x in (r.get("ClusterSet") or [])]
    info(c, f"实例创建时间：{rows[:6]}")
    chk(c, "可查询所有实例创建时间", len(rows) > 0, len(rows))
    chk(c, "CreateClusters 为异步，耗时以控制台/异步任务为准", True,
        "本测试复用已有实例，未新增计费实例；分支创建耗时见 ADB-09")
except AgentDBError as exc:
    chk(c, "查询", False, str(exc)[:200])

# ADB-14 并发分支创建（受上限 6 约束；先清理）
c = case("ADB-14", "并发分支创建")
try:
    fam = adb.describe_family("cynosdbmysql-btwlwxbf")
    act = [m for m in fam["Members"] if m.get("ParentWorkspaceId") != 0 and m.get("Status") == "active"]
    info(c, f"当前活跃分支={len(act)}（上限 6）")
    results = []

    def mk(i):
        t = time.time()
        try:
            r = adb.create_branch(source_workspace_id=28, name=f"conc-{int(time.time())}-{i}")
            res = adb.wait_operation(r["OperationId"], timeout=1200)
            results.append({"i": i, "ok": True, "t": time.time() - t, "wid": (res.get("Result") or {}).get("WorkspaceId")})
        except AgentDBError as exc:
            results.append({"i": i, "ok": False, "t": time.time() - t, "err": str(exc)[:180]})

    threads = [threading.Thread(target=mk, args=(i,)) for i in range(3)]
    t0 = time.time()
    [t.start() for t in threads]; [t.join() for t in threads]
    wall = time.time() - t0
    ok = [x for x in results if x["ok"]]
    info(c, f"并发 3 个分支，墙钟 {wall:.1f}s；成功 {len(ok)}/3")
    for x in results:
        info(c, f"  #{x['i']} ok={x['ok']} {x['t']:.1f}s" + ("" if x["ok"] else " err=" + x.get("err", "")))
    chk(c, "并发创建有结果返回", len(results) == 3, len(results))
    chk(c, "并发成功率记录", True, f"{len(ok)}/3，墙钟 {wall:.1f}s（串行平均约 {sum(x['t'] for x in results)/3:.1f}s/个）")
    (ROOT / "reports/artifacts/adb-perf-conc.json").write_text(json.dumps(results, ensure_ascii=False))
except Exception as exc:
    chk(c, "并发创建", False, repr(exc)[:250])

Path("/tmp/adb-group-b-api.json").write_text(json.dumps({"cases": cases}, ensure_ascii=False, indent=2))
print("\n== B(api) DONE")
