#!/usr/bin/env python3
"""复现限制：ap-guangzhou 的 PreCacheImage 持续失败。

步骤：提交预热 → 轮询到终态 → （可选）用 custom 工具 + 该镜像创建验证。
注意：Step 3 会在 AGS 创建一个工具，失败后会自动删除。

用法：
    python3 scripts/agentdb/repro_precache_gz.py
    python3 scripts/agentdb/repro_precache_gz.py --image <镜像> --no-tool
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import CFG, AgsApi  # noqa: E402

REGION = "ap-guangzhou"
DEFAULT_IMAGE = "euson-tcr.tencentcloudcr.com/sandbox/sandbox:v1"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default=DEFAULT_IMAGE)
    ap.add_argument("--registry-type", default="enterprise")
    ap.add_argument("--no-tool", action="store_true", help="只测预热，不建工具")
    ap.add_argument("--timeout", type=int, default=900)
    args = ap.parse_args()

    ags = AgsApi(region=REGION)

    print(f"== Step 1: 提交预热 {args.image} ==")
    try:
        r = ags.create_precache(args.image, args.registry_type)
        print(f"  受理: PreCacheImageId={r.get('PreCacheImageId')} "
              f"Status={r.get('Status')} Digest={str(r.get('ImageDigest'))[:20]}...")
    except Exception as exc:  # noqa: BLE001
        print(f"  提交失败: {str(exc)[:200]}")
        return 1

    print("\n== Step 2: 轮询预热状态 ==")
    status, msg = None, ""
    deadline = time.time() + args.timeout
    while time.time() < deadline:
        d = ags.describe_precache(args.image, args.registry_type)
        status, msg = d.get("Status"), d.get("Message", "")
        print(f"  Status={status}  {msg[:100]}")
        if status in ("Success", "Failed"):
            break
        time.sleep(20)

    print("\n== 结论（预热） ==")
    if status == "Success":
        print("  ✔ 预热成功——当前地域可用")
    else:
        print(f"  ✘ 预热终态={status}")
        print(f"    {msg}")
        print("  → 该地域无法用自定义镜像创建 custom 工具；建议改用 aio 等预置类型。")

    # ---- Step 3: custom 工具验证
    if not args.no_tool:
        print("\n== Step 3: custom 工具 + 该镜像 ==")
        payload = {
            "ToolName": f"repro-custom-{int(time.time())}",
            "ToolType": "custom",
            "Description": "PreCache 复现",
            "NetworkConfiguration": {"NetworkMode": "PUBLIC"},
            "DefaultTimeout": "30m",
            "RoleArn": CFG.role_arn,
            "CustomConfiguration": {
                "Image": args.image,
                "ImageRegistryType": args.registry_type,
                "Command": ["sh"],
                "Args": ["-c", "/usr/bin/envd -port 49983"],
                "Ports": [{"Name": "envd", "Port": 49983, "Protocol": "TCP"}],
                "Resources": {"CPU": "2000m", "Memory": "4096Mi"},
                "Probe": {"HttpGet": {"Path": "/health", "Port": 49983, "Scheme": "HTTP"},
                          "ReadyTimeoutMs": 30000, "ProbeTimeoutMs": 2000,
                          "ProbePeriodMs": 3000, "SuccessThreshold": 1,
                          "FailureThreshold": 100},
            },
        }
        tid = None
        try:
            resp = ags.create_tool(payload)
            tid = resp.get("ToolId")
            print(f"  创建 tool={tid}")
            t = ags.wait_tool(tid, want="ACTIVE", timeout=600)
            print(f"  ✔ 工具 ACTIVE: {t.get('Status')}")
        except Exception as exc:  # noqa: BLE001
            print(f"  ✘ 工具失败: {str(exc)[:250]}")
        finally:
            if tid:
                try:
                    ags.delete_tool(tid)
                    print(f"  已删除 tool={tid}")
                except Exception:
                    print(f"  删除失败，请手工清理 tool={tid}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
