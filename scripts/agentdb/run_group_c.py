#!/usr/bin/env python3
"""C 读写性能 ADB-15..20。AI 缓存 FS 用 dd/fio；DB 用 sysbench。"""
import json, os, re, subprocess, sys, time
from pathlib import Path
ROOT = Path("/root/ags")
MNT = "/mnt/agentdb_aicache"
PW = os.environ["AGENTDB_PASSWORD"]
DB_HOST = "172.16.80.17"
cases = []


def case(cid, title, purpose):
    c = {"id": cid, "title": title, "group": "C 读写性能", "purpose": purpose, "status": "PASS", "steps": []}
    cases.append(c); print(f"\n>>> {cid} {title}"); return c


def chk(c, name, ok, detail=""):
    c["steps"].append({"name": name, "status": "PASS" if ok else "FAIL", "detail": str(detail)[:340]})
    if not ok: c["status"] = "FAIL"
    print(("  OK  " if ok else "  ERR ") + name + (" -- " + str(detail) if detail else ""))


def info(c, t):
    c["steps"].append({"name": "note", "status": "INFO", "detail": str(t)[:340]}); print("  ... " + str(t))


def sh(cmd, timeout=900):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, env=os.environ)
    return (p.stdout + p.stderr).strip(), p.returncode


os.makedirs(f"{MNT}/perf", exist_ok=True)

# ---------------- ADB-15 顺序写
c = case("ADB-15", "AI 缓存顺序写吞吐", "dd 1GB 顺序写 MB/s")
out, rc = sh(f"dd if=/dev/zero of={MNT}/perf/w1g.bin bs=1M count=1024 oflag=direct 2>&1 || "
             f"dd if=/dev/zero of={MNT}/perf/w1g.bin bs=1M count=1024 conv=fsync 2>&1")
m = re.search(r"([\d.]+)\s*(GB/s|MB/s|kB/s)", out)
speed = float(m.group(1)) * (1000 if m.group(2) == "GB/s" else 1) if m else None
chk(c, "1GB 顺序写完成", rc == 0 and Path(f"{MNT}/perf/w1g.bin").exists(), out.splitlines()[-1] if out else "")
chk(c, "写吞吐 > 50 MB/s", speed is not None and speed > 50, f"{speed:.1f} MB/s" if speed else out[-120:])

# ---------------- ADB-16 顺序读（先清缓存用直接读避免页缓存）
c = case("ADB-16", "AI 缓存顺序读吞吐", "dd 读 1GB MB/s")
out, rc = sh(f"dd if={MNT}/perf/w1g.bin of=/dev/null bs=1M iflag=direct 2>&1")
m = re.search(r"([\d.]+)\s*(GB/s|MB/s|kB/s)", out)
speed_r = float(m.group(1)) * (1000 if m.group(2) == "GB/s" else 1) if m else None
chk(c, "1GB 顺序读完成", rc == 0, out.splitlines()[-1] if out else "")
chk(c, "读吞吐 > 50 MB/s", speed_r is not None and speed_r > 50, f"{speed_r:.1f} MB/s" if speed_r else out[-120:])

# ---------------- ADB-17 4K 随机 IOPS (fio)
c = case("ADB-17", "小文件随机 IOPS", "fio 4K 随机读写 IOPS 与延迟")
fio_cmd = (f"fio --name=rnd --directory={MNT}/perf --rw=randrw --rwmixread=70 --bs=4k --size=512M "
           f"--numjobs=4 --iodepth=16 --ioengine=libaio --direct=1 --runtime=30 --time_based "
           f"--group_reporting --output-format=json")
out, rc = sh(fio_cmd, timeout=180)
try:
    fj = json.loads(out)
    jobs = fj["jobs"][0]
    riops = jobs["read"]["iops"]; wiops = jobs["write"]["iops"]
    rlat = jobs["read"]["clat_ns"]["mean"] / 1e6; wlat = jobs["write"]["clat_ns"]["mean"] / 1e6
    info(c, f"read iops={riops:.0f} clat={rlat:.2f}ms | write iops={wiops:.0f} clat={wlat:.2f}ms")
    chk(c, "fio 成功完成", rc == 0, f"total iops={riops+wiops:.0f}")
    chk(c, "随机 IO 可用（iops>0）", riops + wiops > 0, f"{riops+wiops:.0f} IOPS")
except Exception as exc:
    chk(c, "fio 解析", False, repr(exc)[:200] + " " + out[-200:])

# ---------------- ADB-18 DB 点查 QPS
c = case("ADB-18", "DB 点查 QPS", "sysbench oltp_point_select")
tables, size = 10, 10000
prep = (f"sysbench oltp_point_select --db-driver=mysql --mysql-host={DB_HOST} --mysql-port=3306 "
        f"--mysql-user=root --mysql-password='{PW}' --mysql-db=sbtest --tables={tables} --table-size={size} prepare")
sh(f"sysbench oltp_read_write --db-driver=mysql --mysql-host={DB_HOST} --mysql-port=3306 --mysql-user=root "
   f"--mysql-password='{PW}' --mysql-db=sbtest --tables=1 --table-size=10 prepare 2>&1 | tail -2", timeout=300)
out, rc = sh(prep, timeout=900)
info(c, "prepare: " + (out.splitlines()[-1] if out else ""))
run = (f"sysbench oltp_point_select --db-driver=mysql --mysql-host={DB_HOST} --mysql-port=3306 --mysql-user=root "
       f"--mysql-password='{PW}' --mysql-db=sbtest --tables={tables} --table-size={size} "
       f"--threads=16 --time=60 --report-interval=10 run")
out, rc = sh(run, timeout=300)
m = re.search(r"transactions:\s+\d+\s+\(([\d.]+) per sec", out)
qps = float(m.group(1)) if m else None
m2 = re.search(r"queries:\s+\d+\s+\(([\d.]+) per sec", out)
qqps = float(m2.group(1)) if m2 else None
chk(c, "sysbench 运行成功", rc == 0, out.splitlines()[-3] if out else "")
chk(c, "点查 TPS 记录", qps is not None and qps > 0, f"TPS={qps:.0f} QPS={qqps:.0f}" if qps else out[-200:])
if qps:
    info(c, f"oltp_point_select 16线程 60s TPS={qps:.0f}, queries/s={qqps:.0f}")

# ---------------- ADB-19 DB 写吞吐
c = case("ADB-19", "DB 写吞吐", "sysbench oltp_write_only")
sh(f"sysbench oltp_write_only --db-driver=mysql --mysql-host={DB_HOST} --mysql-port=3306 --mysql-user=root "
   f"--mysql-password='{PW}' --mysql-db=sbtest --tables={tables} --table-size={size} prepare 2>&1 | tail -1", timeout=900)
run = (f"sysbench oltp_write_only --db-driver=mysql --mysql-host={DB_HOST} --mysql-port=3306 --mysql-user=root "
       f"--mysql-password='{PW}' --mysql-db=sbtest --tables={tables} --table-size={size} "
       f"--threads=16 --time=60 run")
out, rc = sh(run, timeout=300)
m = re.search(r"transactions:\s+\d+\s+\(([\d.]+) per sec", out)
wtps = float(m.group(1)) if m else None
chk(c, "写测试运行成功", rc == 0, out.splitlines()[-3] if out else "")
chk(c, "写 TPS 记录", wtps is not None and wtps > 0, f"TPS={wtps:.0f}" if wtps else out[-200:])

# ---------------- ADB-20 混合负载
c = case("ADB-20", "FS 与 DB 混合负载", "同时读写 AI 缓存与 DB，观察相互影响")
import threading
res = {}


def fs_load():
    t = time.time()
    sh(f"dd if=/dev/zero of={MNT}/perf/mix.bin bs=1M count=512 conv=fsync 2>&1", timeout=600)
    res["fs_write_s"] = time.time() - t


th = threading.Thread(target=fs_load); th.start()
run = (f"sysbench oltp_read_write --db-driver=mysql --mysql-host={DB_HOST} --mysql-port=3306 --mysql-user=root "
       f"--mysql-password='{PW}' --mysql-db=sbtest --tables={tables} --table-size={size} --threads=8 --time=30 run")
out, rc = sh(run, timeout=300)
th.join()
m = re.search(r"transactions:\s+\d+\s+\(([\d.]+) per sec", out)
mix_tps = float(m.group(1)) if m else None
info(c, f"混合期 FS 512MB 写入耗时 {res.get('fs_write_s', 0):.1f}s；DB 混合 TPS={mix_tps}")
chk(c, "混合负载均完成", rc == 0 and "fs_write_s" in res, f"fs={res.get('fs_write_s',0):.1f}s db_tps={mix_tps}")
chk(c, "混合期 DB 仍有吞吐", mix_tps is not None and mix_tps > 0, f"{mix_tps}")

# 清理
sh(f"rm -rf {MNT}/perf")
(Root := ROOT / "reports/artifacts/adb-group-c.json").write_text(json.dumps({"cases": cases}, ensure_ascii=False, indent=2))
print("\n== C 组完成")
