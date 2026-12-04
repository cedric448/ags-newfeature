#!/usr/bin/env python3
"""把测试依赖部署到 AGS 沙箱：pymysql 包 + agentdb_aicache 客户端。"""
import json, os, sys, tarfile, tempfile, time
from pathlib import Path
ROOT = Path("/root/ags")
os.environ["TENCENTCLOUD_REGION"] = "ap-guangzhou"
os.environ["E2B_DOMAIN"] = "ap-guangzhou.tencentags.com"
sys.path.insert(0, str(ROOT))
from lib import CFG  # noqa
os.environ["E2B_API_KEY"] = CFG.e2b_api_key or ""
from e2b import Sandbox  # noqa

st = json.loads((ROOT / "reports/artifacts/adb-ags-client.json").read_text())
s = Sandbox.connect(st["instance_id"])


def run(c, t=300):
    try:
        r = s.commands.run(c, user="root", timeout=t)
        return ((r.stdout or "") + (r.stderr or "")).strip(), int(getattr(r, "exit_code", 0) or 0)
    except Exception as exc:
        return "EXC " + str(exc)[:250], -1


# 1) 打包 pymysql
site = Path("/usr/local/lib/python3.11/site-packages")
tmpdir = Path(tempfile.mkdtemp())
tar = tmpdir / "pymysql.tgz"
with tarfile.open(tar, "w:gz") as tf:
    tf.add(site / "pymysql", arcname="pymysql")
print("pymysql tar", tar.stat().st_size, "bytes")

# 2) 上传
for local, remote in [(str(tar), "/tmp/pymysql.tgz"),
                      (str(ROOT / "tools/agentdb_aicache"), "/tmp/agentdb_aicache")]:
    with open(local, "rb") as fh:
        s.files.write(remote, fh)
    print("uploaded", remote)

out, rc = run("mkdir -p /opt/py && tar xzf /tmp/pymysql.tgz -C /opt/py && "
              "chmod +x /tmp/agentdb_aicache && mv /tmp/agentdb_aicache /usr/local/bin/ && "
              "PYTHONPATH=/opt/py python3 -c 'import pymysql;print(\"pymysql\",pymysql.__version__)'; "
              "agentdb_aicache version", 120)
print(out, "rc=", rc)
