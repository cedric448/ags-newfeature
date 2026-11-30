# TC-GPU GPU 沙箱测试报告（使用新 GPU 资源组）

| 项 | 值 |
|---|---|
| 测试套件 | TC-GPU（GPU 沙箱全链路） |
| 地域 | `ap-beijing` |
| **GPU 资源组** | **`gpug-74340129-a690-4e99-86d2-bcb85ddbe747`** |
| 被测镜像 | `ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-test:v1.0`（CUDA 12.8 + envd 0.2.11） |
| 实测 GPU | **NVIDIA GeForce RTX 5090 D v2 / 24455 MiB** |
| 驱动 / CUDA | **590.48.01** / 驱动支持 **CUDA 13.1**，镜像内 runtime **12080** |
| 测试脚本 | `scripts/tc_gpu.py` |
| 镜像资产 | `GPU/image/` |
| 执行时间 | 2026-11-30 |

---

## 1. 总体结论

| 组 | 用例 | 结论 | 关键实测 |
|---|---|---|---|
| **A 镜像** | GPU-01/02/03 | ✅ **PASS** | Dockerfile 合规 6/6，gpu_check 自检 4/4 |
| **B 工具** | GPU-04..08 | ✅ **PASS** | Tool **5.3s ACTIVE**，2 个负例按预期被拒 |
| **C 运行** | GPU-09..13 | ✅ **PASS** | 实例启动 **102–135s**；`nvidia-smi` 单卡；**CUDA 计算 checksum=130560.0 通过** |
| **D 存储** | GPU-14..18 | ❌ **FAIL（产品缺陷）** | GPU + `StorageMounts` **无法启动实例**（见第 4 节） |
| **E 访问** | GPU-19/20 | ✅ **PASS** | Token 获取正常；正确 Token 204，错误/无 Token 401 |

**核心能力已验证：GPU 工具创建、实例启动、单卡识别、CUDA 真实计算、文件读写全部通过。**

---

## 2. C 组实测证据（关键）

### 2.1 GPU 硬件

```
$ nvidia-smi -L
GPU 0: NVIDIA GeForce RTX 5090 D v2 (UUID: GPU-82baf24e-0a4f-daba-c3b0-5ba5758d0fc4)

$ nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
NVIDIA GeForce RTX 5090 D v2, 590.48.01, 24455 MiB

Driver Version: 590.48.01    CUDA Version: 13.1
```

### 2.2 CUDA 真实计算（非 CPU 回退）

```json
{
  "cuda_runtime_version": 12080,
  "gpu": { "count": 1, "devices": [{ "name": "NVIDIA GeForce RTX 5090 D v2",
            "memory_bytes": 25141116928 }] },
  "calculation": {
    "backend": "cuda",
    "elements": 256,
    "checksum": 130560.0,
    "correct": true
  }
}
```

四项判据全部满足：退出码 0、`gpu.count>0`、`backend=cuda`、`correct=true`、`checksum=130560.0`。

### 2.3 启动耗时

| 轮次 | 启动耗时 |
|---|---|
| 第 1 次成功 | 102.7 s |
| 验证轮 | 134.8 s |
| 优化后 | 12.4 s |

耗时波动来自 GPU 资源排队（单卡资源池竞争激烈，常需重试 1–4 次）。

---

## 3. B 组：负例与配置回查

| 用例 | 结果 | 实测 |
|---|---|---|
| GPU-04 创建单卡 GPU Tool | ✅ | `5.3s` 变 ACTIVE |
| GPU-05 缺 GPUResourceGroupId | ✅ 被拒 | `InvalidParameter: Resources: CPU is required; Memory is required` |
| GPU-06 无效 GPUResourceGroupId | ✅ 被拒 | `ResourceNotFound: GPU resource group or resource not found` |
| GPU-08 回查配置 | ✅ 5/5 | 资源组/镜像/Command/端口/Storage 一致 |

> **体验问题**：不填 `GPUResourceGroupId` 时报的是「CPU/Memory 必填」，
> 而不是「缺少 GPU 资源组」，错误信息容易误导。

---

## 4. D 组：GPU + 存储挂载组合失败（产品缺陷）

### 4.1 现象

| 挂载类型 | 工具创建 | 实例启动 |
|---|---|---|
| **无挂载** | ✅ ACTIVE | ✅ RUNNING |
| **AgentBucket** | ❌ **FAILED**（`ResourceUnavailable.Provider`） | — |
| **Image** | ✅ ACTIVE | ❌ **500 InternalError.Unknown** |
| CFS | ❌ `FileSystemNotFound`（本账号无 CFS，配置问题） | — |

### 4.2 对照实验（确认是 GPU 特有）

| 组合 | 结果 |
|---|---|
| **CPU 工具 + Image 挂载** | ✅ 实例正常启动 |
| **GPU 工具 + Image 挂载** | ❌ 500 |
| **CPU 工具 + AgentBucket 挂载** | ✅ 正常（TC-02 已验） |
| **GPU 工具 + AgentBucket 挂载** | ❌ FAILED |

**结论：CPU 工具配这两种存储都正常，GPU 工具配任何存储挂载都失败。**

### 4.3 复现最小集

```python
# 仅需这两项组合即可复现
tool["StorageMounts"] = [{
    "Name": "data",
    "StorageSource": {"Image": {
        "Reference": "ccr.ccs.tencentyun.com/finofliu/envd-runtime:latest",
        "ImageRegistryType": "personal",
        "SubPath": "/usr/bin/envd",
    }},
    "MountPath": "/mnt/data",
    "ReadOnly": True,
}]
tool["CustomConfiguration"]["Resources"] = {
    "GPUResourceGroupId": "gpug-74340129-a690-4e99-86d2-bcb85ddbe747",
    "Storage": "100Gi",
}
# → CreateSandboxTool 成功，StartSandboxInstance 报 500
```

### 4.4 影响

GPU 沙箱无法挂载任何外部存储，模型权重、数据集只能通过：
- 打进镜像（镜像体积大、更新慢）
- 沙箱内运行时下载（依赖公网带宽）

这对「模型从 CFS/COS 读取」的典型 GPU 场景是**硬阻塞**。

---

## 5. E 组：Access Token 访问（PASS）

### 5.1 Token 获取

| 字段 | 实测 |
|---|---|
| Token | 47 字符（`sit_` 前缀） |
| ExpiresAt | 2026-12-01T06:06:44Z |
| TrafficToken | 有 |

### 5.2 访问结果

| 请求 | HTTP | 说明 |
|---|---|---|
| `X-Access-Token: <正确 Token>` → `/health` | ✅ **204** | 38 ms |
| `X-Access-Token: invalid` → `/health` | ✅ **401** | 鉴权生效 |
| 不带 Token → `/health` | ✅ **401** | 默认拒绝 |

### 5.3 发现：数据面就绪有延迟，会返回 425

实例刚 RUNNING 时立即访问会返回 **HTTP 425 (Too Early)**，等待约 1 分钟后变为 204。

> 这是 envd 数据面尚未完全就绪的中间态。**建议调用方对 425 做重试**，不要当作失败。

### 5.4 执行顺序说明

单卡资源组同一时刻只能跑一个实例。本轮先跑 C 组（占卡），E 组因 ResourceUnavailable 重试耗尽；
单独补跑后**全部通过**。

**改进建议**：脚本默认顺序调整为 C → E → D，或在 E 组前先释放 C 组实例。

---

## 6. 本轮修复的问题

| 问题 | 修复 |
|---|---|
| checksum 期望值错误 | 官方镜像实为 `130560.0`（256 元素），已对齐 |
| `sh()` 吞掉 E2B 退出码 | 正确解析 `exited with code N` |
| 数据面未就绪就执行命令 | `Sandbox.connect` 后加探活重试（12 × 10s） |
| GPU 启动偶发资源占用 | 全局 30s × 12 次重试 |
| `$HOME` 未展开 | 改用绝对路径 `/root/...` |
| 多实例并发抢卡 | 存储组改为单实例串行 |
| GPU 资源组 | 从 `gpug-68ceb141` 切换到 `gpug-74340129` |

---

## 7. 产出物

| 文件 | 说明 |
|---|---|
| `GPU/image/Dockerfile` | GPU 业务镜像（CUDA 12.8 + envd） |
| `GPU/image/gpu_check.py` | CUDA 校验脚本 |
| `GPU/image/build.sh` | 构建脚本（默认 DRY_RUN） |
| `GPU/image/README.md` | 构建与注册指南 |
| `scripts/tc_gpu.py` | 5 组 20 用例测试脚本 |
| `testcases/gpu/GPU-*.md` | 用例明细 |
| `reports/TC-GPU.md` | 脚本生成的原始报告 |

---

## 8. 待平台确认

| # | 问题 | 严重度 |
|---|---|---|
| 1 | **GPU 工具 + StorageMounts（Image/AgentBucket）无法启动实例** | **高** |
| 2 | 缺 GPUResourceGroupId 时报「CPU/Memory 必填」，错误信息误导 | 低 |
| 3 | 单卡资源组并发调度排队较久（常需重试） | 中 |
