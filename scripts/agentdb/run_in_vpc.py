#!/usr/bin/env python3
"""在 Default-VPC(vpc-e37n8dq9) 内启动 AGS 沙箱，跑 AI 缓存 / DB 性能基准。

这样客户端与 AgentDB 在同一个 VPC/子网，避免跨 CCN 的 37ms RTT 干扰。
"""
import json, os, sys, time
from pathlib import Path
ROOT = Path("/root/ags")
sys.path.insert(0, str(ROOT))
from lib import CFG, AgsApi, E2B  # noqa

REGION = "ap-guangzhou"
VPC_ID = "vpc-e37n8dq9"
SUBNET_ID = os.environ.get("BENCH_SUBNET", "subnet-12u0oboc")
os.environ["TENCENTCLOUD_REGION"] = REGION
os.environ["E2B_DOMAIN"] = f"{REGION}.tencentags.com"

ags = AgsApi(region=REGION)
name = f"adb-bench-{int(time.time())}"
tool_id = inst_id = None

try:
    payload = {
        "ToolName": name,
        "ToolType": "custom",
        "Description": "AgentDB 同 VPC 压测",
        "NetworkConfiguration": {"NetworkMode": "VPC",
                                 "VpcConfig": {"VpcId": VPC_ID, "SubnetIds": [SUBNET_ID],
                                   "SecurityGroupIds": [os.environ.get("BENCH_SG", "sg-in84fu1z")]}},
        "DefaultTimeout": "2h",
        "RoleArn": CFG.role_arn,
        "CustomConfiguration": {
            "Image": os.environ.get("BENCH_IMAGE", "euson-tcr.tencentcloudcr.com/cedricbwang/test:v1"),
            "ImageRegistryType": "enterprise",
            "Command": ["sh"],
            "Args": ["-c", "/usr/bin/envd -port 49983"],
            "Ports": [{"Name": "envd", "Port": 49983, "Protocol": "TCP"}],
            "Resources": {"CPU": "4000m", "Memory": "8192Mi"},
            "Probe": {"HttpGet": {"Path": "/health", "Port": 49983, "Scheme": "HTTP"},
                      "ReadyTimeoutMs": 30000, "ProbeTimeoutMs": 2000, "ProbePeriodMs": 3000,
                      "SuccessThreshold": 1, "FailureThreshold": 100},
        },
    }
    t0 = time.time()
    r = ags.create_tool(payload)
    tool_id = r.get("ToolId")
    print(f"tool={tool_id} created in {time.time()-t0:.1f}s")
    tool = ags.wait_tool(tool_id, want="ACTIVE", timeout=900)
    print("tool ACTIVE", tool.get("Status"))
    r = ags.start_instance({"ToolName": name, "Timeout": "2h"})
    inst_id = (r.get("Instance") or {}).get("InstanceId") or r.get("InstanceId")
    print("instance", inst_id)
    inst = ags.wait_instance(inst_id, want="RUNNING", timeout=900)
    print("instance RUNNING", inst.get("Status"), inst.get("NetworkMode"))
    (ROOT / "reports/artifacts/adb-bench-sandbox.json").write_text(json.dumps(
        {"tool_id": tool_id, "tool_name": name, "instance_id": inst_id, "vpc": VPC_ID, "subnet": SUBNET_ID}))
except Exception as exc:
    print("ERR", str(exc)[:500])
    if tool_id:
        print("tool_id=", tool_id, "instance_id=", inst_id)
    sys.exit(1)