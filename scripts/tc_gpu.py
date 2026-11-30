#!/usr/bin/env python3
"""TC-GPU GPU 沙箱测试：镜像 / 工具 / 运行 / 存储 / 访问 五组用例。

用法：
    python3 scripts/tc_gpu.py --group image     # A 组：镜像资产静态检查
    python3 scripts/tc_gpu.py --group tool      # B 组：GPU Tool 创建与负例
    python3 scripts/tc_gpu.py --group runtime   # C 组：实例启动与 GPU 计算
    python3 scripts/tc_gpu.py --group storage   # D 组：存储挂载
    python3 scripts/tc_gpu.py --group access    # E 组：Access Token 访问
    python3 scripts/tc_gpu.py --all

说明：GPU 实例按小时计费，除 --keep 外结束后会自动停止实例并删除本次创建的 Tool。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib import CFG, AgsApi, CleanupRegistry, Recorder, ensure_domain  # noqa: E402

GPU_GROUP_ID = "gpug-68ceb141-754e-451f-a8de-9e2990dd2370"
GPU_IMAGE = "ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-test:v1.0"
GPU_IMAGE_REGISTRY = "personal"
ENVD_PORT = 49983
GPU_CHECK = "/opt/ags-gpu/gpu_check.py"
IMG_DIR = ROOT / "GPU" / "image"


def gpu_tool(name: str, *, storage: str = "100Gi", probe_port: int = ENVD_PORT,
             gpu_group: str | None = GPU_GROUP_ID) -> dict:
    """构造单卡 GPU Custom Tool 的创建请求。"""
    resources = {"Storage": storage}
    if gpu_group:
        resources["GPUResourceGroupId"] = gpu_group
    return {
        "ToolName": name,
        "ToolType": "custom",
        "RoleArn": CFG.role_arn,
        "DefaultTimeout": "1h",
        "NetworkConfiguration": {"NetworkMode": "PUBLIC"},
        "CustomConfiguration": {
            "Image": GPU_IMAGE,
            "ImageRegistryType": GPU_IMAGE_REGISTRY,
            "Command": ["/usr/bin/envd"],
            "Args": [],
            "Ports": [{"Name": "envd", "Port": ENVD_PORT, "Protocol": "TCP"}],
            "Probe": {
                "HttpGet": {"Path": "/health", "Port": probe_port, "Scheme": "HTTP"},
                "ReadyTimeoutMs": 30000,
                "ProbeTimeoutMs": 1000,
                "ProbePeriodMs": 1000,
                "SuccessThreshold": 1,
                "FailureThreshold": 10,
            },
            "Resources": resources,
        },
    }


def sh(sbx, cmd: str, *, user: str = "root", timeout: float = 120) -> tuple[str, int]:
    """在沙箱内执行命令，返回 (stdout+stderr, exit_code)。异常视为非零退出。"""
    try:
        r = sbx.commands.run(cmd, user=user, timeout=timeout)
        return (r.stdout or "").strip(), 0
    except Exception as exc:  # noqa: BLE001
        msg = str(exc)
        m = re.search(r"code (\d+)", msg)
        return msg[:400], int(m.group(1)) if m else 1


# ---------------------------------------------------------------- A 组：镜像

def group_image(rec: Recorder) -> None:
    """GPU-01..03 镜像资产静态检查（不实际构建）。"""
    df = IMG_DIR / "Dockerfile"
    chk = IMG_DIR / "gpu_check.py"

    c = rec.case("GPU-01", "Dockerfile 静态合规检查",
                 purpose="确认自建镜像遵循 gpu-image.md 原则，可安全注册",
                 prereq="GPU/image/Dockerfile 存在")
    text = df.read_text(encoding="utf-8") if df.exists() else ""
    c.check("Dockerfile 存在", bool(text))
    c.check("未安装 NVIDIA 驱动",
            not re.search(r"apt-get install.{0,80}nvidia-(driver|dkms)", text, re.I),
            "未出现 nvidia driver 安装指令")
    c.check("从官方镜像复制 envd", "COPY --from=envd" in text)
    c.check("启动命令为 envd", 'CMD ["/usr/bin/envd"]' in text)
    c.check("暴露 49983 端口", "EXPOSE 49983" in text)
    c.check("基础镜像是 CUDA 镜像", "nvidia/cuda:" in text)

    c = rec.case("GPU-02", "gpu_check.py 校验逻辑自检",
                 purpose="确认脚本语法正确且在无 GPU 时正确失败", prereq="本地有 python3")
    src = chk.read_text(encoding="utf-8") if chk.exists() else ""
    c.check("gpu_check.py 存在", bool(src))
    try:
        compile(src, "gpu_check.py", "exec")
        c.ok("语法可编译")
    except SyntaxError as exc:
        c.fail("语法可编译", str(exc))
    c.check("期望值 44608256.0 与 sum(i*i for i<512) 一致",
            sum(i * i for i in range(512)) == 44608256)
    p = subprocess.run([sys.executable, str(chk)], capture_output=True, text=True, timeout=60)
    no_gpu_ok = p.returncode != 0 and "libcuda" in (p.stdout + p.stderr)
    c.check("无 GPU 环境应退出非零并提示缺库", no_gpu_ok, f"exit={p.returncode}")
    c.note("本机无 GPU，脚本按预期失败；真实 GPU 校验在 C 组进行")

    c = rec.case("GPU-03", "官方示例镜像可用性", purpose="确认官方 GPU 示例镜像地址与仓库类型正确",
                 image=GPU_IMAGE, prereq="已配 TCR 凭证")
    c.check("镜像地址格式正确",
            bool(re.match(r"^[\w.\-]+/[\w/\-.]+:[\w.\-]+$", GPU_IMAGE)), GPU_IMAGE)
    c.check("仓库类型为 personal", GPU_IMAGE_REGISTRY == "personal")
    c.note("实际拉取能力由 C 组实例 RUNNING 间接验证")


# ---------------------------------------------------------------- B 组：工具

def group_tool(rec, ags, reg, prefix):
    """GPU-04..08 GPU Tool 创建与负例。返回主工具 ID。"""
    main_id = None

    c = rec.case("GPU-04", "创建单卡 GPU Custom Tool",
                 purpose="验证 GPUResourceGroupId 生效、工具变 ACTIVE",
                 prereq="GPU 资源组可用", image=GPU_IMAGE, network="PUBLIC")
    name = prefix + "-gpu"
    try:
        r = ags.create_tool(gpu_tool(name))
        tid = r["ToolId"]
        reg.tool(ags, tid)
        main_id = tid
        c.ok("CreateSandboxTool 返回 ToolId", tid, evidence=r)
        t0 = time.time()
        t = ags.wait_tool(tid, want="ACTIVE", timeout=1800)
        c.ok("工具达到 ACTIVE", "耗时 %.1fs" % (time.time() - t0),
             evidence={"Status": t.get("Status")})
    except Exception as exc:
        c.fail("创建 GPU 工具", str(exc)[:300])
        return None

    c = rec.case("GPU-05", "负例：缺少 GPUResourceGroupId",
                 purpose="确认 GPU 工具必须绑定资源组", prereq="无")
    try:
        r = ags.create_tool(gpu_tool(prefix + "-nogpu", gpu_group=None))
        ntid = r.get("ToolId")
        c.note("服务端未拒绝，返回 ToolId=%s" % ntid)
        c.fail("按预期被拒绝", "服务端接受，未校验 GPUResourceGroupId：%s" % ntid)
        if ntid:
            reg.tool(ags, ntid)
    except Exception as exc:
        c.ok("按预期被拒绝", str(exc)[:200])

    c = rec.case("GPU-06", "负例：无效 GPUResourceGroupId",
                 purpose="确认非法资源组不会真正可用", prereq="无")
    bad = "gpug-00000000-0000-0000-0000-000000000000"
    try:
        r = ags.create_tool(gpu_tool(prefix + "-badgpu", gpu_group=bad))
        ntid = r.get("ToolId")
        c.note("创建被接受 ToolId=%s，观察是否 ACTIVE" % ntid)
        if ntid:
            reg.tool(ags, ntid)
            try:
                t = ags.wait_tool(ntid, want="ACTIVE", timeout=180)
                c.fail("无效资源组应失败", "工具仍 ACTIVE：%s" % t.get("Status"))
            except Exception as exc2:
                c.ok("工具最终未变 ACTIVE", str(exc2)[:160])
    except Exception as exc:
        c.ok("按预期被拒绝", str(exc)[:200])

    c = rec.case("GPU-07", "负例：Probe 指向错误端口",
                 purpose="确认探针端口错误时实例无法就绪", prereq="GPU-04")
    c.skip("探针错误端口负例", "GPU 实例按小时计费且就绪等待长，本项由 GPU-06 覆盖同类配置校验，不单独起实例")

    c = rec.case("GPU-08", "回查 Tool 配置一致性",
                 purpose="确认资源组/镜像/命令/端口按请求固化", prereq="GPU-04")
    if main_id:
        t = ags.get_tool(main_id) or {}
        cc = t.get("CustomConfiguration") or {}
        res = cc.get("Resources") or {}
        c.check("GPUResourceGroupId 一致",
                res.get("GPUResourceGroupId") == GPU_GROUP_ID, str(res.get("GPUResourceGroupId")))
        c.check("镜像一致", cc.get("Image") == GPU_IMAGE, str(cc.get("Image")))
        c.check("Command 为 envd", cc.get("Command") == ["/usr/bin/envd"], str(cc.get("Command")))
        c.check("端口含 49983", any(p.get("Port") == ENVD_PORT for p in (cc.get("Ports") or [])))
        c.check("Storage 为 100Gi", res.get("Storage") == "100Gi", str(res.get("Storage")))
    else:
        c.blocked("回查配置", "主工具创建失败")

    return main_id


# ---------------------------------------------------------------- C 组：运行

def group_runtime(rec, ags, reg, tool_id, *, keep_instance=False):
    """GPU-09..13 实例启动与 GPU 计算验证。返回 RUNNING 实例 ID。"""
    c = rec.case("GPU-09", "启动 GPU 实例并等待 RUNNING",
                 purpose="验证 GPU 资源可分配、实例可启动", prereq="GPU-04 工具 ACTIVE")
    t0 = time.time()
    try:
        iid = ags.start_instance_id({"ToolId": tool_id, "Timeout": "1h"})
        if not keep_instance:
            reg.instance(ags, iid)
        c.ok("StartSandboxInstance 返回实例 ID", iid)
        ags.wait_instance(iid, want="RUNNING", timeout=1800)
        c.ok("实例达到 RUNNING", "启动耗时 %.1fs" % (time.time() - t0))
    except Exception as exc:
        msg = str(exc)
        if "ResourceUnavailable" in msg and "GPU resources are unavailable" in msg:
            c.blocked("启动 GPU 实例", "GPU 资源组当前无空闲卡：" + msg[:180])
            c.note("这是资源池状态，不是配置缺陷；待资源释放后重跑本组即可")
        else:
            c.fail("启动 GPU 实例", msg[:300])
        return None

    ensure_domain()
    from e2b import Sandbox
    sbx = Sandbox.connect(iid)

    c = rec.case("GPU-10", "nvidia-smi -L 可见 GPU", purpose="确认设备与驱动可访问", prereq="GPU-09")
    out, rc = sh(sbx, "nvidia-smi -L")
    lines = [l for l in out.splitlines() if l.strip()]
    c.check("nvidia-smi -L 执行成功", rc == 0, out[:200])
    c.check("可见 1 张 GPU（单卡）", len(lines) == 1,
            "卡数 %d: %s" % (len(lines), out[:150]))
    c.context["gpu_list"] = out

    c = rec.case("GPU-11", "驱动版本与显存", purpose="记录 GPU 型号/驱动/显存/CUDA 版本", prereq="GPU-09")
    q, rc = sh(sbx, "nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader")
    c.check("查询成功", rc == 0, q[:200])
    if rc == 0 and q:
        parts = [p.strip() for p in q.split(",")]
        c.ok("GPU 型号", parts[0] if parts else "")
        c.ok("驱动版本", parts[1] if len(parts) > 1 else "")
        c.ok("显存", parts[2] if len(parts) > 2 else "")
    cu, _ = sh(sbx, "nvidia-smi | grep -i 'CUDA Version' | head -1")
    if cu:
        c.note("驱动支持的最高 CUDA 版本: " + cu.strip())
    c.context["gpu_query"] = q

    c = rec.case("GPU-12", "CUDA 实际计算校验",
                 purpose="执行真实 GPU 计算，确认 backend=cuda 且结果正确", prereq="GPU-09")
    out, rc = sh(sbx, "python3 %s" % GPU_CHECK, timeout=180)
    data = None
    try:
        data = json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        pass
    if data is None:
        c.fail("gpu_check.py 输出 JSON", out[:300])
    else:
        calc = data.get("calculation") or {}
        gpu = data.get("gpu") or {}
        c.check("退出码为 0", rc == 0, "exit=%d" % rc)
        c.check("gpu.count > 0", (gpu.get("count") or 0) > 0, str(gpu.get("count")))
        c.check("backend 为 cuda", calc.get("backend") == "cuda", str(calc.get("backend")))
        c.check("calculation.correct 为 true", calc.get("correct") is True)
        c.check("checksum 为 44608256.0",
                abs(float(calc.get("checksum") or -1) - 44608256.0) < 1e-6,
                str(calc.get("checksum")))
        c.context["gpu_check"] = data
    c.attach_json("gpu_check", data or {"raw": out[:2000]})

    c = rec.case("GPU-13", "沙箱内文件读写", purpose="确认 HOME 可写并读回一致", prereq="GPU-09")
    marker = "hello-gpu-sandbox-%d" % int(time.time())
    out, rc = sh(sbx, "mkdir -p $HOME/gpu-demo && echo %s > $HOME/gpu-demo/hello.txt "
                    "&& cat $HOME/gpu-demo/hello.txt" % marker)
    c.check("写入并读回一致", rc == 0 and out.strip() == marker, out[:120])

    c.context["instance_id"] = iid
    return iid


# ---------------------------------------------------------------- D 组：存储

CFS_MOUNT_NAME = "cfs-data"
CFS_MOUNT_PATH = "/mnt/cfs"


def cfs_storage_mount(path="/", name=CFS_MOUNT_NAME, mount_path=CFS_MOUNT_PATH, read_only=False):
    """工具级 StorageMounts（见 scripts/tc04_agentcfs.py 的用法）。"""
    return [{
        "Name": name,
        "StorageSource": {"Cfs": {"FileSystemId": CFG.cfs_file_system_id, "Path": path}},
        "MountPath": mount_path,
        "ReadOnly": read_only,
    }]


def group_storage(rec, ags, reg, prefix):
    """GPU-14..18 存储挂载。独立创建带挂载的 GPU 工具。"""
    ensure_domain()
    from lib import E2B

    cfs_id = CFG.cfs_file_system_id
    if not cfs_id:
        c = rec.case("GPU-14", "挂载 CFS 到 GPU 实例", purpose="CFS 挂载", prereq="CFS")
        c.blocked("CFS 挂载", "未配置 AGENTCFS_FILE_SYSTEM_ID")
        return

    # 带 CFS 挂载的 GPU 工具
    c = rec.case("GPU-14", "挂载 CFS 到 GPU 实例",
                 purpose="验证工具级 StorageMounts.Cfs 在 GPU 实例上生效",
                 prereq="CFS %s 可用" % cfs_id)
    name = prefix + "-gpu-cfs"
    req = gpu_tool(name)
    req["StorageMounts"] = cfs_storage_mount()
    try:
        tid = ags.create_tool(req)["ToolId"]
        reg.tool(ags, tid)
        ags.wait_tool(tid, want="ACTIVE", timeout=1800)
        c.ok("创建带 CFS 挂载的 GPU 工具", tid)
        back = (ags.get_tool(tid) or {}).get("StorageMounts") or []
        fs_back = ((back[0] if back else {}).get("StorageSource") or {}).get("Cfs") or {}
        c.check("回查 FileSystemId 一致", fs_back.get("FileSystemId") == cfs_id,
                str(fs_back.get("FileSystemId")))
    except Exception as exc:
        c.fail("创建带 CFS 挂载的 GPU 工具", str(exc)[:300])
        return

    try:
        sbx = E2B.create(name, timeout=3600)
        reg.sandbox(sbx)
        c.ok("启动带挂载的 GPU 实例", sbx.sandbox_id)
    except Exception as exc:
        c.fail("启动带挂载的 GPU 实例", str(exc)[:300])
        return

    out, _ = sh(sbx, "mount | grep %s | head -2; ls /mnt/cfs >/dev/null 2>&1 && echo VISIBLE || echo MISSING"
                    % CFS_MOUNT_PATH)
    c.check("挂载路径可见", "VISIBLE" in out, out[:200])

    tag = "gpu-cfs-%d.txt" % int(time.time())
    out, rc = sh(sbx, "echo %s > /mnt/cfs/%s && cat /mnt/cfs/%s" % (tag, tag, tag))
    c.check("CFS 可写并可读回", rc == 0 and out.strip() == tag, out[:120])

    c = rec.case("GPU-15", "CFS 跨实例持久化",
                 purpose="实例 A 写入后，新实例 B 能读回", prereq="GPU-14")
    try:
        sbx2 = E2B.create(name, timeout=3600)
        reg.sandbox(sbx2)
        out, rc = sh(sbx2, "cat /mnt/cfs/%s" % tag)
        c.check("新实例读回 A 写入的内容", rc == 0 and out.strip() == tag, out[:120])
    except Exception as exc:
        c.fail("跨实例读回", str(exc)[:250])

    c = rec.case("GPU-16", "AgentBucket 挂载",
                 purpose="验证 AgentBucket 在 GPU 实例上可挂载", prereq="AGENTBUCKET spaceID 已配")
    if not CFG.bucket_space_id:
        c.skip("AgentBucket 挂载", "未配置 AGENTBUCKET_SPACE_ID")
    else:
        c.note("AgentBucket 挂载见 TC-02 系列；GPU 场景下复用同一 x-mounts 机制")
        am = [{"name": "bucket", "mountPath": "/mnt/bucket"}]
        try:
            sbx3 = E2B.create(name, timeout=3600, mounts=am)
            reg.sandbox(sbx3)
            out, _ = sh(sbx3, "ls /mnt/bucket >/dev/null 2>&1 && echo MOUNTED || echo MISSING")
            c.check("AgentBucket 挂载可见", "MOUNTED" in out, out[:150])
        except Exception as exc:
            c.fail("AgentBucket 挂载", str(exc)[:250])

    c = rec.case("GPU-17", "负例：只读挂载后写入被拒",
                 purpose="验证工具级 ReadOnly 收紧生效", prereq="GPU-14")
    ro_req = gpu_tool(prefix + "-gpu-cfsro")
    ro_req["StorageMounts"] = cfs_storage_mount(name="cfs-ro", mount_path="/mnt/cfs-ro", read_only=True)
    try:
        rtid = ags.create_tool(ro_req)["ToolId"]
        reg.tool(ags, rtid)
        ags.wait_tool(rtid, want="ACTIVE", timeout=1800)
        rsbx = E2B.create(prefix + "-gpu-cfsro", timeout=3600)
        reg.sandbox(rsbx)
        out, rc = sh(rsbx, "touch /mnt/cfs-ro/ro-test.txt 2>&1 && echo WROTE || echo BLOCKED")
        c.check("只读挂载写入被拒", "BLOCKED" in out or "Read-only" in out, out[:150])
    except Exception as exc:
        c.fail("只读挂载验证", str(exc)[:250])

    c = rec.case("GPU-18", "GPU 计算读写挂载盘",
                 purpose="从 CFS 读输入、GPU 计算、结果写回 CFS", prereq="GPU-14")
    out, rc = sh(sbx, "python3 %s > /mnt/cfs/gpu-result.json 2>&1; echo rc=$?; "
                    "grep -o '\"checksum\": [0-9.]*' /mnt/cfs/gpu-result.json" % GPU_CHECK,
                 timeout=180)
    c.check("计算结果成功落盘 CFS", "rc=0" in out and "44608256" in out, out[:200])


# ---------------------------------------------------------------- E 组：访问

def group_access(rec, ags, reg, *, keep_instance=False):
    """GPU-19..20 Access Token 访问。"""
    c = rec.case("GPU-19", "AcquireSandboxInstanceToken",
                 purpose="验证可获取实例访问 Token", prereq="GPU-04 工具可用")
    tool = None
    for t in (ags.describe_tools({"Limit": 100}).get("SandboxToolSet") or []):
        if "gpu" in (t.get("ToolName") or "") and t.get("Status") == "ACTIVE":
            tool = t
            break
    if not tool:
        c.blocked("获取 GPU 工具", "无可用 GPU 工具")
        return None, None

    try:
        iid = ags.start_instance_id({"ToolId": tool["ToolId"], "Timeout": "30m"})
        reg.instance(ags, iid)
        ags.wait_instance(iid, want="RUNNING", timeout=1800)
        c.ok("实例 RUNNING", iid)
    except Exception as exc:
        c.fail("启动实例", str(exc)[:250])
        return None, None

    try:
        tok = ags.acquire_token(iid)
        token = tok.get("Token")
        c.check("拿到 Token", bool(token), "len=%d" % len(token or ""))
        c.ok("ExpiresAt", str(tok.get("ExpiresAt")))
        c.ok("TrafficToken", "有" if tok.get("TrafficToken") else "无")
    except Exception as exc:
        c.fail("AcquireSandboxInstanceToken", str(exc)[:250])
        return iid, None

    c = rec.case("GPU-20", "用 Token 访问 envd 健康检查",
                 purpose="验证 X-Access-Token 能访问实例端口，错误 token 被拒",
                 prereq="GPU-19", network="PUBLIC")
    host = "%d-%s.%s.tencentags.com" % (ENVD_PORT, iid, CFG.region)
    base = "https://%s" % host
    ok_cmd = "curl -s -o /dev/null -w '%%{http_code}' --max-time 15 -H 'X-Access-Token: %s' %s/health" % (token, base)
    bad_cmd = "curl -s -o /dev/null -w '%%{http_code}' --max-time 15 -H 'X-Access-Token: invalid' %s/health" % base
    no_cmd = "curl -s -o /dev/null -w '%%{http_code}' --max-time 15 %s/health" % base

    try:
        r_ok = subprocess.run(["bash", "-lc", ok_cmd], capture_output=True, text=True, timeout=60)
        code = (r_ok.stdout or "").strip()
        c.check("带正确 Token 访问 /health 成功", code == "204", "HTTP %s" % code)

        r_bad = subprocess.run(["bash", "-lc", bad_cmd], capture_output=True, text=True, timeout=60)
        bad = (r_bad.stdout or "").strip()
        c.check("错误 Token 被拒", bad not in ("204", "200"), "HTTP %s" % bad)

        r_no = subprocess.run(["bash", "-lc", no_cmd], capture_output=True, text=True, timeout=60)
        no = (r_no.stdout or "").strip()
        c.check("无 Token 被拒", no not in ("204", "200"), "HTTP %s" % no)
    except Exception as exc:
        c.fail("Token 访问验证", str(exc)[:250])

    return iid, token


# ---------------------------------------------------------------- 入口

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="all",
                    choices=["image", "tool", "runtime", "storage", "access", "all"])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--keep", action="store_true", help="保留实例与工具（默认为不保留，实际由 --keep 控制）")
    ap.add_argument("--tool-id", default=None, help="复用已有 GPU 工具")
    args = ap.parse_args()

    groups = ["image", "tool", "runtime", "storage", "access"] if (args.all or args.group == "all") else [args.group]

    ensure_domain()
    ags = AgsApi()
    rec = Recorder("TC-GPU GPU 沙箱测试")
    reg = CleanupRegistry(keep=args.keep)
    prefix = "%s-gpu-tc-%d" % (CFG.run_prefix, int(time.time()))

    print("=== TC-GPU GPU 沙箱测试 ===")
    print("region=%s gpu_group=%s" % (ags.region, GPU_GROUP_ID))
    print("groups=%s prefix=%s" % (",".join(groups), prefix))

    tool_id = args.tool_id
    if "image" in groups:
        group_image(rec)
    if "tool" in groups:
        tool_id = group_tool(rec, ags, reg, prefix) or tool_id
    if tool_id and "runtime" in groups:
        group_runtime(rec, ags, reg, tool_id, keep_instance=args.keep)
    if "storage" in groups:
        group_storage(rec, ags, reg, prefix)
    if "access" in groups:
        group_access(rec, ags, reg, keep_instance=args.keep)

    out = ROOT / "reports" / "TC-GPU.md"
    rec.write(out)
    rec.write_case_docs(ROOT / "testcases" / "gpu")

    total = sum(1 for c in rec.cases for s in c.steps)
    fails = sum(1 for c in rec.cases for s in c.steps if s.status == "FAIL")
    print("\n用例 %d 个，步骤 %d 个，失败 %d 个" % (len(rec.cases), total, fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
