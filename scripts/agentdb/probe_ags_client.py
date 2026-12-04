#!/usr/bin/env python3
"""连接已启动的 AGS 沙箱，验证 VPC 内到 AgentDB 的连通性与延迟。"""
import json, os, sys, time
from pathlib import Path
ROOT = Path("/root/ags")
sys.path.insert(0, str(ROOT))
from lib import CFG  # noqa
from lib.e2b_api import ensure_domain  # noqa

st = json.loads((ROOT / "reports/artifacts/adb-ags-client.json").read_text())
os.environ["TENCENTCLOUD_REGION"] = "ap-guangzhou"
os.environ["E2B_DOMAIN"] = "ap-guangzhou.tencentags.com"
from lib import CFG as _F  # noqa
os.environ["E2B_API_KEY"] = _F.e2b_api_key or ""
from e2b import Sandbox  # noqa

iid = st["instance_id"]
sbx = None
err = None
for i in range(1, 13):
    try:
        cand = Sandbox.connect(iid)
        pr = cand.commands.run("echo ready", user="root", timeout=30)
        if "ready" in (pr.stdout or ""):
            sbx = cand
            print(f"connected on attempt {i}")
            break
    except Exception as exc:
        err = exc
        print(f"  attempt {i}: {str(exc)[:120]}")
    time.sleep(10)
if sbx is None:
    print("CONNECT FAILED", str(err)[:300])
    sys.exit(1)


def run(cmd, timeout=120):
    t = time.time()
    r = sbx.commands.run(cmd, user="root", timeout=timeout)
    return ((r.stdout or "") + (r.stderr or "")).strip(), int(getattr(r, "exit_code", 0) or 0), time.time() - t


CMDS = [
    "id; hostname; uname -a",
    "cat /etc/os-release 2>/dev/null | head -3",
    "cat /proc/net/route | head -5",
    "command -v mysql mysqldump sysbench fio curl wget nc dd bash python3 python java",
    "cat /proc/net/tcp | wc -l",
    "cat /proc/net/route | awk 'NR==2{print \"gw_hex=\"$3}'",
    "python3 -c 'import socket;print(socket.gethostbyname(socket.gethostname()))'",
    "python3 -c \"import socket,struct;f=open('/proc/net/route').readlines()[1].split();print('gw',socket.inet_ntoa(struct.pack('<L',int(f[2],16))),'mask',socket.inet_ntoa(struct.pack('<L',int(f[7],16))))\"",
    "python3 -c \"import socket,time;t=time.perf_counter();s=socket.create_connection(('172.16.80.17',3306),5);print('connect_ms',round((time.perf_counter()-t)*1000,2));s.close()\"",
    "python3 -c 'import pymysql;print(pymysql.__version__)' 2>&1 | head -2",
    "timeout 5 bash -c 'echo > /dev/tcp/172.16.80.17/3306' && echo DB_PORT_OPEN || echo DB_PORT_CLOSED",
    "timeout 5 bash -c 'exec 3<>/dev/tcp/172.16.80.17/3306; head -c 30 <&3' 2>/dev/null | head -c 60",
]
for cmd in CMDS:
    try:
        out, rc, dt = run(cmd)
    except Exception as exc:
        out, rc, dt = "EXC " + str(exc)[:200], -1, 0
    print(f"$ {cmd}\n{out}\n[rc={rc} {dt:.1f}s]\n")