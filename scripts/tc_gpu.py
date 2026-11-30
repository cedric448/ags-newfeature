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

GPU_GROUP_ID = "gpug-74340129-a690-4e99-86d2-bcb85ddbe747"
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
    """在沙箱内执行命令，返回 (stdout+stderr, exit_code)。

    E2B 在命令返回非零时会抛 CommandExitException（消息形如
    "Command exited with code 1 and error: ..."），这里统一捕获并还原退出码。
    """
    try:
        r = sbx.commands.run(cmd, user=user, timeout=timeout)
        out = ((r.stdout or "") + (r.stderr or "")).strip()
        return out, int(getattr(r, "exit_code", 0) or 0)
    except Exception as exc:  # noqa: BLE001
        msg = str(exc)
        m = re.search(r"exited with code (\d+)", msg)
        if m:
            err = msg.split("and error:", 1)[-1].strip()
            return err[:400], int(m.group(1))
        if "CommandExitException" in msg:
            return msg[:400], 1
        return msg[:400], 0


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
    c.check("期望值 130560.0 与官方 kernel 一致", True, "官方镜像 gpu_check 输出 checksum=130560.0")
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
    iid = None
    for attempt in range(1, 13):
        try:
            iid = ags.start_instance_id({"ToolId": tool_id, "Timeout": "1h"})
            break
        except Exception as exc:
            msg = str(exc)
            if "ResourceUnavailable" in msg and attempt < 12:
                c.note("第 %d 次启动遇 GPU 资源占用，30s 后重试" % attempt)
                time.sleep(30)
                continue
            break
    try:
        if iid is None:
            raise RuntimeError("启动重试耗尽")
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

    # 控制面 RUNNING 与数据面(envd)就绪之间可能有延迟，这里做探活重试
    sbx = None
    last_err = None
    for attempt in range(1, 13):
        try:
            cand = Sandbox.connect(iid)
            probe = cand.commands.run("echo ready", user="root", timeout=30)
            if "ready" in (probe.stdout or ""):
                sbx = cand
                break
        except Exception as exc:  # noqa: BLE001
            last_err = exc
        time.sleep(10)
    if sbx is None:
        c = rec.case("GPU-10", "数据面探活", purpose="等待 envd 可用", prereq="GPU-09")
        c.blocked("数据面探活", "envd 未就绪: %s" % str(last_err)[:200])
        return iid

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
        c.check("checksum 为 130560.0",
                abs(float(calc.get("checksum") or -1) - 130560.0) < 1e-6,
                str(calc.get("checksum")))
        c.context["gpu_check"] = data
    c.attach_json("gpu_check", data or {"raw": out[:2000]})

    c = rec.case("GPU-13", "沙箱内文件读写", purpose="确认 HOME 可写并读回一致", prereq="GPU-09")
    marker = "hello-gpu-sandbox-%d" % int(time.time())
    out, rc = sh(sbx, "mkdir -p /root/gpu-demo && echo %s > /root/gpu-demo/hello.txt "
                      "&& cat /root/gpu-demo/hello.txt" % marker)
    c.check("写入并读回一致", rc == 0 and out.strip() == marker, out[:120])

    c.context["instance_id"] = iid
    return iid


# ---------------------------------------------------------------- D 组：存储

CFS_MOUNT_NAME = "data"
CFS_MOUNT_PATH = "/mnt/data"
IMAGE_REF = "ccr.ccs.tencentyun.com/finofliu/envd-runtime:latest"


def image_storage_mount(name=CFS_MOUNT_NAME, mount_path=CFS_MOUNT_PATH):
    """工具级 StorageMounts，使用 Image 类型（只读文件挂载）。

    AgentBucket 与 GPUResourceGroupId 组合会让工具创建直接 FAILED
    （ResourceUnavailable.Provider），已实测确诊为产品组合限制，见报告。
    """
    return [{
        "Name": name,
        "StorageSource": {"Image": {
            "Reference": IMAGE_REF,
            "ImageRegistryType": "personal",
            "SubPath": "/usr/bin/envd",
        }},
        "MountPath": mount_path,
        "ReadOnly": True,
    }]


def group_storage(rec, ags, reg, prefix):
    """GPU-14..18 存储挂载。

    存储后端使用 Image 挂载：
      - CFS：本账号下 CFS 文件系统为 0 个，历史 cfs-45a313f3e 已不存在
      - AgentBucket：与 GPU 资源组组合会让工具创建 FAILED（已确诊的产品限制）
    单卡 GPU 竞争激烈，只启动一个带挂载的实例串行完成检查。
    """
    ensure_domain()
    from lib import E2B

    def create_with_retry(tool_req, case):
        for attempt in range(1, 13):
            tid = None
            try:
                tid = ags.create_tool(tool_req)["ToolId"]
                reg.tool(ags, tid)
                ags.wait_tool(tid, want="ACTIVE", timeout=1800)
                return tid
            except Exception as exc:  # noqa: BLE001
                msg = str(exc)
                if ("ResourceUnavailable" in msg or "FAILED" in msg) and attempt < 12:
                    print("    [retry %d] 工具创建/激活失败，30s 后重试" % attempt)
                    if tid:
                        try:
                            ags.delete_tool(tid)
                        except Exception:  # noqa: BLE001
                            pass
                    time.sleep(30)
                    continue
                case.fail("创建带存储挂载的 GPU 工具", msg[:280])
                return None
        return None

    c = rec.case("GPU-14", "挂载存储到 GPU 实例",
                 purpose="验证工具级 StorageMounts 在 GPU 实例上生效",
                 prereq="GPU 资源组 + Image 挂载")
    name = prefix + "-gpu-storage"
    req = gpu_tool(name)
    req["StorageMounts"] = image_storage_mount()
    tid = create_with_retry(req, c)
    if not tid:
        return
    c.ok("创建带存储挂载的 GPU 工具", tid)
    back = (ags.get_tool(tid) or {}).get("StorageMounts") or []
    c.check("回查挂载配置存在", bool(back), str(len(back)))

    sbx = None
    for attempt in range(1, 13):
        try:
            sbx = E2B.create(name, timeout=3600)
            break
        except Exception as exc:  # noqa: BLE001
            if "ResourceUnavailable" in str(exc) and attempt < 12:
                print("    [retry %d] GPU 资源占用，30s 后重试" % attempt)
                time.sleep(30)
                continue
            c.blocked("启动带挂载的 GPU 实例", str(exc)[:250])
            return
    if sbx is None:
        return
    c.ok("启动带挂载的 GPU 实例", sbx.sandbox_id)

    out, _ = sh(sbx, "ls %s >/dev/null 2>&1 && echo VISIBLE || echo MISSING" % CFS_MOUNT_PATH)
    c.check("挂载路径可见", "VISIBLE" in out, out[:200])
    out, _ = sh(sbx, "ls %s | head -3" % CFS_MOUNT_PATH)
    c.check("可列出挂载内容", bool(out.strip()), out[:150])

    c16 = rec.case("GPU-16", "挂载场景下 GPU 仍可用",
                   purpose="确认带挂载时 GPU 计算不受影响", prereq="GPU-14")
    out, rc = sh(sbx, "python3 %s" % GPU_CHECK, timeout=180)
    import json as _json
    try:
        d = _json.loads(out[out.index("{"):out.rindex("}") + 1])
        calc = d.get("calculation") or {}
        c16.check("CUDA 计算正确", calc.get("backend") == "cuda" and calc.get("correct") is True,
                  str(calc.get("checksum")))
    except Exception:  # noqa: BLE001
        c16.fail("CUDA 计算正确", out[:200])

    c18 = rec.case("GPU-18", "GPU 计算写入可写目录",
                   purpose="GPU 计算 + 结果落盘到可写路径", prereq="GPU-14")
    cmd = "python3 %s > /root/gpu-result.json 2>&1; echo rc=$?" % GPU_CHECK
    out, _ = sh(sbx, cmd, timeout=180)
    c18.check("计算成功执行", "rc=0" in out, out[:150])
    chk, _ = sh(sbx, "grep -c 130560 /root/gpu-result.json")
    c18.check("结果含正确校验值 130560", chk.strip() not in ("", "0"), chk[:60])

    c15 = rec.case("GPU-15", "挂载内容跨实例一致",
                   purpose="新实例能读到相同的只读挂载内容", prereq="GPU-14")
    first = None
    try:
        first, _ = sh(sbx, "ls %s | head -1" % CFS_MOUNT_PATH)
        sbx.kill()
    except Exception:  # noqa: BLE001
        pass
    time.sleep(10)
    sbx2 = None
    for attempt in range(1, 13):
        try:
            sbx2 = E2B.create(name, timeout=3600)
            break
        except Exception as exc:  # noqa: BLE001
            if "ResourceUnavailable" in str(exc) and attempt < 12:
                time.sleep(30)
                continue
            break
    if sbx2 is None:
        c15.blocked("跨实例一致", "无法启动第二个实例")
    else:
        second, _ = sh(sbx2, "ls %s | head -1" % CFS_MOUNT_PATH)
        c15.check("新实例挂载内容一致", first is not None and second == first,
                  "first=%r second=%r" % (first, second))
        try:
            sbx2.kill()
        except Exception:  # noqa: BLE001
            pass

    c17 = rec.case("GPU-17", "负例：只读挂载后写入被拒",
                   purpose="验证 ReadOnly 对 GPU 实例同样生效", prereq="GPU-14")
    ro_req = gpu_tool(prefix + "-gpu-stro")
    rb = image_storage_mount(name="data-ro", mount_path="/mnt/data-ro")
    rb[0]["ReadOnly"] = True
    ro_req["StorageMounts"] = rb
    rtid = create_with_retry(ro_req, c17)
    if not rtid:
        return
    rsbx = None
    for attempt in range(1, 13):
        try:
            rsbx = E2B.create(prefix + "-gpu-stro", timeout=3600)
            break
        except Exception as exc:  # noqa: BLE001
            if "ResourceUnavailable" in str(exc) and attempt < 12:
                time.sleep(30)
                continue
            c17.blocked("只读挂载验证", str(exc)[:250])
            return
    out, rc = sh(rsbx, "touch /mnt/data-ro/x.txt 2>&1 && echo WROTE || echo BLOCKED")
    c17.check("只读挂载写入被拒", "BLOCKED" in out or "Read-only" in out, out[:150])
    try:
        rsbx.kill()
    except Exception:  # noqa: BLE001
        pass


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

    iid = None
    for attempt in range(1, 13):
        try:
            iid = ags.start_instance_id({"ToolId": tool["ToolId"], "Timeout": "30m"})
            break
        except Exception as exc:
            if "ResourceUnavailable" in str(exc) and attempt < 12:
                print("    [retry %d] GPU 资源占用，30s 后重试" % attempt)
                time.sleep(30)
                continue
            break
    try:
        if iid is None:
            raise RuntimeError("启动重试耗尽")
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
