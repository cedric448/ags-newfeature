#!/usr/bin/env python3
"""在 Default-VPC 内创建 AGS 沙箱作为 AgentDB 压测客户端。

优先用预置模板类型（免镜像预热）；失败则回退 custom + 已预热镜像。
"""
import json, os, sys, time
from pathlib import Path
ROOT = Path("/root/ags")
sys.path.insert(0, str(ROOT))
from lib import CFG, AgsApi  # noqa

REGION = "ap-guangzhou"
VPC_ID = "vpc-e37n8dq9"
SUBNET_ID = os.environ.get("BENCH_SUBNET", "subnet-12u0oboc")
SG = os.environ.get("BENCH_SG", "sg-in84fu1z")
os.environ["TENCENTCLOUD_REGION"] = REGION
os.environ["E2B_DOMAIN"] = f"{REGION}.tencentags.com"

ags = AgsApi(region=REGION)
MODE = os.environ.get("CLIENT_MODE", "auto")   # auto | template | custom
TEMPLATE = os.environ.get("CLIENT_TEMPLATE", "code-interpreter")
IMAGE = os.environ.get("CLIENT_IMAGE", "euson-tcr.tencentcloudcr.com/sandbox/sandbox:v1")

vpc_cfg = {"VpcId": VPC_ID, "SubnetIds": [SUBNET_ID], "SecurityGroupIds": [SG]}


def try_template():
    name = f"adb-cli-{int(time.time())}"
    payload = {
        "ToolName": name, "ToolType": TEMPLATE,
        "Description": "AgentDB 压测客户端（预置模板）",
        "NetworkConfiguration": {"NetworkMode": "VPC", "VpcConfig": vpc_cfg},
        "DefaultTimeout": "2h", "RoleArn": CFG.role_arn,
    }
    r = ags.create_tool(payload)
    return name, r.get("ToolId")


def try_custom():
    name = f"adb-cli-{int(time.time())}"
    payload = {
        "ToolName": name, "ToolType": "custom",
        "Description": "AgentDB 压测客户端（预热镜像）",
        "NetworkConfiguration": {"NetworkMode": "VPC", "VpcConfig": vpc_cfg},
        "DefaultTimeout": "2h", "RoleArn": CFG.role_arn,
        "CustomConfiguration": {
            "Image": IMAGE, "ImageRegistryType": "enterprise",
            "Command": ["sh"], "Args": ["-c", "/usr/bin/envd -port 49983"],
            "Ports": [{"Name": "envd", "Port": 49983, "Protocol": "TCP"}],
            "Resources": {"CPU": "4000m", "Memory": "8192Mi"},
            "Probe": {"HttpGet": {"Path": "/health", "Port": 49983, "Scheme": "HTTP"},
                      "ReadyTimeoutMs": 30000, "ProbeTimeoutMs": 2000, "ProbePeriodMs": 3000,
                      "SuccessThreshold": 1, "FailureThreshold": 100},
        },
    }
    r = ags.create_tool(payload)
    return name, r.get("ToolId")


def wait_ok(tool_id, timeout=900):
    t0 = time.time()
    while time.time() - t0 < timeout:
        t = ags.get_tool(tool_id) or {}
        st = t.get("Status")
        if st == "ACTIVE":
            return True, st
        if st in ("FAILED", "ERROR"):
            return False, (st, t.get("StatusReason"))
        time.sleep(10)
    return False, "timeout"


candidates = []
if MODE in ("auto", "template"):
    candidates.append(("template", try_template))
if MODE in ("auto", "custom"):
    candidates.append(("custom", try_custom))

for label, fn in candidates:
    try:
        name, tid = fn()
        print(f"[{label}] tool={tid}")
    except Exception as exc:
        print(f"[{label}] create err: {str(exc)[:300]}")
        continue
    ok, info = wait_ok(tid)
    print(f"[{label}] status={info}")
    if not ok:
        try:
            ags.delete_tool(tid)
        except Exception:
            pass
        continue
    try:
        r = ags.start_instance({"ToolName": name, "Timeout": "2h"})
        iid = (r.get("Instance") or {}).get("InstanceId") or r.get("InstanceId")
        print(f"[{label}] instance={iid}")
        inst = ags.wait_instance(iid, want="RUNNING", timeout=900)
        print(f"[{label}] instance RUNNING network={inst.get('NetworkMode')}")
        (ROOT / "reports/artifacts/adb-ags-client.json").write_text(json.dumps(
            {"mode": label, "tool_id": tid, "tool_name": name, "instance_id": iid,
             "vpc": VPC_ID, "subnet": SUBNET_ID, "sg": SG}, ensure_ascii=False, indent=2))
        print("SAVED")
        sys.exit(0)
    except Exception as exc:
        print(f"[{label}] start err: {str(exc)[:300]}")
        try:
            ags.delete_tool(tid)
        except Exception:
            pass

print("ALL FAILED")
sys.exit(1)
