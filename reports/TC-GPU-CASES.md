# TC-GPU：AGS GPU 沙箱测试用例全集

| 项 | 值 |
|---|---|
| 测试套件 | **TC-GPU**（GPU 沙箱全链路） |
| 版本 | v2（基于新 GPU 资源组重测） |
| 地域 | `ap-beijing` |
| GPU 资源组 | `gpug-74340129-a690-4e99-86d2-bcb85ddbe747` |
| 被测镜像 | `ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-test:v1.0` |
| 执行时间 | 2026-11-30 |
| 用例总数 | **20**（A/B/C/D/E 五组） |
| 执行脚本 | [`scripts/tc_gpu.py`](../scripts/tc_gpu.py) |
| 镜像资产 | [`GPU/image/`](../GPU/image/) |

---

## 目录

- [第一部分：测试设计](#第一部分测试设计)
  - [1. 测试目标与范围](#1-测试目标与范围)
  - [2. 测试架构与数据流](#2-测试架构与数据流)
  - [3. 用例矩阵](#3-用例矩阵)
  - [4. 判定标准](#4-判定标准)
- [第二部分：测试步骤](#第二部分测试步骤)
  - [A 组 镜像（GPU-01 ~ 03）](#a-组镜像gpu-01--03)
  - [B 组 工具（GPU-04 ~ 08）](#b-组工具gpu-04--08)
  - [C 组 运行（GPU-09 ~ 13）](#c-组运行gpu-09--13)
  - [D 组 存储（GPU-14 ~ 18）](#d-组存储gpu-14--18)
  - [E 组 访问（GPU-19 ~ 20）](#e-组访问gpu-19--20)
- [第三部分：测试结论](#第三部分测试结论)
  - [1. 通过率汇总](#1-通过率汇总)
  - [2. 关键实测数据](#2-关键实测数据)
  - [3. 缺陷清单](#3-缺陷清单)
  - [4. 建议与后续](#4-建议与后续)

---
---

# 第一部分：测试设计

## 1. 测试目标与范围

### 1.1 需求来源

来自 `GPU/p.md`：

> 在北京创建一个单卡 GPU 沙箱并做测试：
> 1. 包括镜像制作
> 2. 运行测试，包括存储挂载
> 3. 通过 Access Token 访问

### 1.2 设计原则

| 原则 | 落地方式 |
|---|---|
| **分层验证** | 从静态资产 → 控制面 → 数据面逐层递进，前层失败则后层 BLOCKED，不产生假阳性 |
| **负例覆盖** | 每个正向能力都配一个反例，验证服务端校验真实生效 |
| **证据可查** | 每个检查点记录原始输出（命令回显 / API 响应 / JSON），而非仅记录 PASS |
| **资源友好** | GPU 按小时计费且单卡竞争激烈，用例串行、单实例复用、结束即回收 |
| **缺陷可复现** | 发现的组合限制给出最小复现配置与对照实验 |

### 1.3 覆盖范围

| 维度 | 覆盖 | 说明 |
|---|---|---|
| 镜像 | ✅ | Dockerfile 合规性、校验脚本、官方镜像可用性 |
| 工具（控制面） | ✅ | 创建、回查、2 个负例 |
| 实例（数据面） | ✅ | 启动、GPU 识别、驱动信息、CUDA 真实计算、文件 IO |
| 存储 | ⚠️ | 设计覆盖 Image / AgentBucket / CFS 三种，实测暴露组合缺陷 |
| 访问 | ✅ | Token 获取、正确/错误/无 Token 三种访问 |
| 性能基准 | ❌ | 不在本期范围（可作后续扩展） |
| 多卡 | ❌ | 资源组为单卡 |

---

## 2. 测试架构与数据流

```
┌─────────────────────────────────────────────────────────────┐
│  A 组 · 镜像资产（纯静态，无需 GPU）                          │
│  GPU/image/Dockerfile ──► 合规检查                           │
│  GPU/image/gpu_check.py ─► 语法 + 无 GPU 时正确失败           │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  B 组 · 控制面 Tool（CreateSandboxTool，不占 GPU）            │
│  Resources.GPUResourceGroupId ──► 绑定资源组                  │
│  Tool ACTIVE ──► 启动实例时会分配一张 GPU                     │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  C 组 · 数据面（StartSandboxInstance，占 1 张 GPU）           │
│  nvidia-smi -L ─► 单卡                                        │
│  gpu_check.py  ─► backend=cuda / correct=true / 130560.0      │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  D 组 · 存储挂载（可选 StorageMounts）                        │
│  Image / AgentBucket / CFS ──► 挂载点可见 + 可读写            │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  E 组 · 访问控制（不占 GPU，用 envd 端口）                    │
│  AcquireSandboxInstanceToken ─► X-Access-Token ─► /health     │
└─────────────────────────────────────────────────────────────┘
```

**分层意义**：A 组零成本可反复跑；B 组只建 Tool 不占卡；C/D 组才真正消耗 GPU；
E 组验证鉴权边界。任何一层失败都会阻断后续，避免把「资源不足」误判为「功能异常」。

---

## 3. 用例矩阵

| ID | 分组 | 用例 | 类型 | 占 GPU | 关键校验 |
|---|---|---|---|---|---|
| GPU-01 | A 镜像 | Dockerfile 静态合规检查 | 正向 | 否 | 6 项硬性规则 |
| GPU-02 | A 镜像 | gpu_check.py 自检 | 正向 | 否 | 语法 + 无 GPU 时失败 |
| GPU-03 | A 镜像 | 官方示例镜像可用性 | 正向 | 否 | 地址格式 + 仓库类型 |
| GPU-04 | B 工具 | 创建单卡 GPU Tool | 正向 | 否 | Tool ACTIVE + 耗时 |
| GPU-05 | B 工具 | 缺 GPUResourceGroupId | **负例** | 否 | 必须被拒 |
| GPU-06 | B 工具 | 无效 GPUResourceGroupId | **负例** | 否 | 必须被拒 |
| GPU-07 | B 工具 | Probe 指向错误端口 | **负例** | 否 | 设计覆盖，本轮 SKIP |
| GPU-08 | B 工具 | 回查配置一致性 | 正向 | 否 | 5 个字段逐一比对 |
| GPU-09 | C 运行 | 启动实例到 RUNNING | 正向 | **是** | 记录启动耗时 |
| GPU-10 | C 运行 | nvidia-smi 可见 GPU | 正向 | **是** | 卡数 = 1 |
| GPU-11 | C 运行 | 驱动版本与显存 | 正向 | **是** | 型号/驱动/显存/CUDA |
| GPU-12 | C 运行 | **CUDA 实际计算** | 正向 | **是** | 5 项判据全过 |
| GPU-13 | C 运行 | 沙箱内文件读写 | 正向 | **是** | 写入读回一致 |
| GPU-14 | D 存储 | 挂载存储到 GPU 实例 | 正向 | **是** | 挂载可见 + 配置回查 |
| GPU-15 | D 存储 | 存储跨实例一致 | 正向 | **是** | 新实例读到相同内容 |
| GPU-16 | D 存储 | 挂载场景下 GPU 仍可用 | 正向 | **是** | CUDA 计算仍正确 |
| GPU-17 | D 存储 | 只读挂载写入被拒 | **负例** | **是** | 写入被阻断 |
| GPU-18 | D 存储 | GPU 计算结果落盘 | 正向 | **是** | 结果文件含正确校验值 |
| GPU-19 | E 访问 | AcquireSandboxInstanceToken | 正向 | **是** | Token/ExpiresAt/TrafficToken |
| GPU-20 | E 访问 | 用 Token 访问 envd | 正向+负例 | 复用 | 204 / 401 / 401 |

---

## 4. 判定标准

### 4.1 通用判定

| 结果 | 含义 | 与本轮无关的说明 |
|---|---|---|
| **PASS** | 实际符合预期 | — |
| **FAIL** | 实际不符合预期，且是**产品缺陷** | 需附最小复现 |
| **BLOCKED** | 前置条件不满足（资源/依赖缺失），**无法判定** | 不算产品缺陷 |
| **SKIP** | 按设计主动跳过 | 需说明理由 |

> **关键原则**：资源不足（如 `ResourceUnavailable`）一律记 BLOCKED，**不记 FAIL**，
> 避免把环境问题算成产品缺陷。

### 4.2 硬性指标（必须全部满足）

| 指标 | 判定 |
|---|---|
| `nvidia-smi -L` | 输出恰好 1 行 `GPU 0: ...` |
| `gpu_check.py` 退出码 | = 0 |
| `calculation.backend` | = `cuda`（不能是 none/cpu） |
| `calculation.correct` | = `true` |
| `calculation.checksum` | = `130560.0` |
| `X-Access-Token` 正确 | HTTP 204 |
| `X-Access-Token` 错误/缺失 | HTTP ≠ 204（实测 401） |

---
---

# 第二部分：测试步骤

> 每组给出：前置条件 → 操作步骤 → 断言 → 本轮实测结果。
> 完整可执行版本见 [`scripts/tc_gpu.py`](../scripts/tc_gpu.py)，按 `--group` 分组运行。

## 统一前置

```bash
# 工具创建参数（所有 GPU 用例共用）
ToolType            = custom
NetworkConfiguration= {"NetworkMode": "PUBLIC"}
Image               = ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-test:v1.0
ImageRegistryType   = personal
Command             = ["/usr/bin/envd"]
Ports               = [{Name: envd, Port: 49983, Protocol: TCP}]
Probe               = HTTP GET /health @49983, ReadyTimeout 30000ms, FailureThreshold 10
Resources.GPUResourceGroupId = gpug-74340129-a690-4e99-86d2-bcb85ddbe747
Resources.Storage            = 100Gi
```

---

## A 组：镜像（GPU-01 ~ 03）

### GPU-01 Dockerfile 静态合规检查

| 项 | 内容 |
|---|---|
| **目的** | 确认自建镜像遵循 `GPU/gpu-image.md` 原则，可安全注册 |
| **前置** | `GPU/image/Dockerfile` 存在 |
| **步骤** | 1. 读取 Dockerfile<br>2. 逐条匹配 6 项规则 |

**断言（6 条）**

| # | 断言 | 期望 |
|---|---|---|
| 1 | 文件存在 | 非空 |
| 2 | **未安装 NVIDIA 驱动** | 不匹配 `apt-get install.*nvidia-(driver|dkms)` |
| 3 | **从官方镜像复制 envd** | 含 `COPY --from=envd` |
| 4 | **启动命令为 envd** | 含 `CMD ["/usr/bin/envd"]` |
| 5 | 暴露端口 | 含 `EXPOSE 49983` |
| 6 | 基础镜像为 CUDA | 含 `nvidia/cuda:` |

**实测**：✅ 6/6 PASS

```
✅ 未安装 NVIDIA 驱动 — 未出现 nvidia driver 安装指令
✅ 从官方镜像复制 envd
✅ 启动命令为 envd
✅ 暴露 49983 端口
✅ 基础镜像是 CUDA 镜像
```

> 设计说明：驱动必须由平台注入，镜像只需 CUDA 用户态库。烤驱动进镜像会导致版本冲突。

---

### GPU-02 gpu_check.py 校验逻辑自检

| 项 | 内容 |
|---|---|
| **目的** | 确认校验脚本语法正确，且在无 GPU 环境**正确失败**（不能假装成功） |
| **前置** | 本地有 python3，无 GPU |
| **步骤** | 1. 存在性检查<br>2. `compile()` 语法检查<br>3. 期望值算术校验<br>4. 本地执行，观察是否非零退出且提示缺 `libcuda` |

**断言**

| # | 断言 | 实测 |
|---|---|---|
| 1 | 文件存在 | ✅ |
| 2 | 语法可编译 | ✅ |
| 3 | 期望值与官方 kernel 一致 | ✅ 130560.0 |
| 4 | **无 GPU 时退出码 ≠ 0 且报 `libcuda` 缺失** | ✅ exit=1 |

> **这条是本组最有价值的检查**：如果一个 GPU 校验脚本在没有 GPU 时也返回 0，
> 那它在 V 组之外毫无意义。必须验证「失败时确实失败」。

---

### GPU-03 官方示例镜像可用性

| 项 | 内容 |
|---|---|
| **目的** | 确认镜像地址格式与仓库类型正确 |
| **步骤** | 正则匹配完整镜像地址；校验 registry type |
| **断言** | 地址匹配 `^[\w.\-]+/[\w/\-.]+:[\w.\-]+$`；type = personal |
| **实测** | ✅ `ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-test:v1.0` / personal |

> 实际拉取能力由 C 组实例 RUNNING 间接证明（Tool ACTIVE 还不够，必须实例起来）。

---

## B 组：工具（GPU-04 ~ 08）

### GPU-04 创建单卡 GPU Custom Tool

| 项 | 内容 |
|---|---|
| **目的** | 验证 `GPUResourceGroupId` 生效、工具可激活 |
| **步骤** | 1. `CreateSandboxTool`<br>2. 轮询至 ACTIVE |
| **断言** | 返回 ToolId；Status = ACTIVE |

**实测**：✅

```
✅ CreateSandboxTool 返回 ToolId — sdt-4rk1qsum
✅ 工具达到 ACTIVE — 耗时 5.3s
```

> Tool 创建不占 GPU，5 秒级完成，适合高频回归。

---

### GPU-05 负例：缺少 GPUResourceGroupId

| 项 | 内容 |
|---|---|
| **目的** | 确认 GPU 工具必须绑定资源组 |
| **步骤** | 构造不含 `GPUResourceGroupId` 的请求并提交 |
| **期望** | 被服务端拒绝 |

**实测**：✅ 被拒，但**错误信息不准确**：

```
[InvalidParameter] Resources: CPU is required; Memory is required
```

> ⚠️ **体验问题**：真正缺的是 GPU 资源组，服务端却先把 Resources 当 CPU 配置校验，
> 报「CPU/Memory 必填」。使用者容易误以为要补 CPU 参数，而实际应补 `GPUResourceGroupId`。

---

### GPU-06 负例：无效 GPUResourceGroupId

| 项 | 内容 |
|---|---|
| **步骤** | 传 `gpug-00000000-0000-0000-0000-000000000000` |
| **期望** | 被拒 |

**实测**：✅ 被拒

```
[ResourceNotFound] GPU resource group or resource not found
```

> 这条错误信息准确，与 GPU-05 形成对比。

---

### GPU-07 负例：Probe 指向错误端口

| 项 | 内容 |
|---|---|
| **设计意图** | Probe 指向 9999 等无服务端口时，工具可 ACTIVE 但实例永远不就绪 |
| **本轮处理** | ⏭ **SKIP** |

**跳过理由**：GPU 实例按小时计费，且就绪失败需等待 30s × 10 次 ≈ 5 分钟才判失败，
成本高。同类「配置错误应被发现」的校验已由 GPU-06 覆盖。

---

### GPU-08 回查 Tool 配置一致性

| 项 | 内容 |
|---|---|
| **目的** | 确认关键配置按请求固化，未被平台改写 |
| **步骤** | `DescribeSandboxTool` 取详情，逐字段比对 |

**断言与实测（5/5 PASS）**

| 字段 | 期望 | 实测 |
|---|---|---|
| `Resources.GPUResourceGroupId` | gpug-74340129-... | ✅ 一致 |
| `CustomConfiguration.Image` | gpu-sandbox-test:v1.0 | ✅ 一致 |
| `CustomConfiguration.Command` | `["/usr/bin/envd"]` | ✅ 一致 |
| 端口 | 含 49983 | ✅ |
| `Resources.Storage` | 100Gi | ✅ |

---

## C 组：运行（GPU-09 ~ 13）

> 本组是整个测试的核心。**必须看到真实 CUDA 计算成功，否则一切「GPU 可用」都是臆测。**

### GPU-09 启动实例并等待 RUNNING

| 项 | 内容 |
|---|---|
| **目的** | 验证 GPU 资源可分配、实例可启动 |
| **步骤** | 1. `StartSandboxInstance`<br>2. 轮询至 RUNNING<br>3. 记录耗时 |
| **断言** | 返回 InstanceId；Status = RUNNING |

**实测**：✅

| 轮次 | 启动耗时 |
|---|---|
| 第 1 次成功 | 102.7 s |
| 验证轮 | 134.8 s |
| 优化后 | 12.4 s |

> **耗时波动大**：单卡资源池竞争激烈，启动前常需重试 1–4 次 `ResourceUnavailable`。
> 脚本已内置 30s × 12 次重试。

---

### GPU-10 nvidia-smi -L 可见 GPU

| 项 | 内容 |
|---|---|
| **目的** | 确认设备与驱动可访问 |
| **断言** | 退出码 0；输出**恰好 1 行** |

**实测**：✅

```
GPU 0: NVIDIA GeForce RTX 5090 D v2 (UUID: GPU-82baf24e-0a4f-daba-c3b0-5ba5758d0fc4)
```

> 卡数严格等于 1：资源组是单卡规格，多卡说明调度异常。

---

### GPU-11 驱动版本与显存

| 项 | 内容 |
|---|---|
| **目的** | 记录 GPU 型号、驱动、显存、CUDA 版本，作为基线存档 |
| **步骤** | `nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader` |

**实测**：✅

```
NVIDIA GeForce RTX 5090 D v2, 590.48.01, 24455 MiB

| NVIDIA-SMI 590.48.01   Driver Version: 590.48.01   CUDA Version: 13.1 |
```

> **注意区分**：`CUDA Version: 13.1` 是**驱动支持**的最高版本，
> 不等于镜像内实际安装的 runtime（实测 12080 = CUDA 12.8）。

---

### GPU-12 CUDA 实际计算校验（核心用例）

| 项 | 内容 |
|---|---|
| **目的** | 执行**真实 GPU 计算**，确认不是 CPU 回退 |
| **前置** | GPU-09 实例 RUNNING |
| **步骤** | 1. 执行 `python3 /opt/ags-gpu/gpu_check.py`<br>2. 解析 JSON<br>3. 逐项断言 |

**断言（5 条，必须全过）**

| # | 断言 | 实测 |
|---|---|---|
| 1 | 退出码 = 0 | ✅ exit=0 |
| 2 | `gpu.count > 0` | ✅ 1 |
| 3 | `calculation.backend == "cuda"` | ✅ cuda |
| 4 | `calculation.correct == true` | ✅ true |
| 5 | `calculation.checksum == 130560.0` | ✅ 130560.0 |

**原始输出**

```json
{
  "cuda_runtime_version": 12080,
  "gpu": {
    "count": 1,
    "devices": [
      { "name": "NVIDIA GeForce RTX 5090 D v2", "memory_bytes": 25141116928 }
    ]
  },
  "calculation": {
    "backend": "cuda",
    "elements": 256,
    "checksum": 130560.0,
    "correct": true
  }
}
```

> **为什么不能只看 nvidia-smi**：`nvidia-smi` 能列出设备只说明驱动可见，
> 不证明 CUDA 运行时能跑通。必须实际做一次计算并校验结果。
> `backend=cuda` 同时排除了「CPU 回退」这种假成功。

---

### GPU-13 沙箱内文件读写

| 项 | 内容 |
|---|---|
| **步骤** | `mkdir -p /root/gpu-demo && echo <marker> > .../hello.txt && cat .../hello.txt` |
| **断言** | 读回内容与写入完全一致 |

**实测**：✅ `hello-gpu-sandbox-1796017901`

---

## D 组：存储（GPU-14 ~ 18）

> **本组暴露了本次测试最重要的缺陷**。设计上覆盖三种后端，实测发现
> GPU 与任何 `StorageMounts` 组合都无法启动实例。

### GPU-14 挂载存储到 GPU 实例

| 项 | 内容 |
|---|---|
| **目的** | 验证工具级 `StorageMounts` 在 GPU 实例上生效 |
| **设计覆盖** | Image / AgentBucket / CFS 三种后端 |

**三种后端的实测结果**

| 后端 | 工具创建 | 实例启动 | 结论 |
|---|---|---|---|
| **无挂载** | ✅ ACTIVE | ✅ RUNNING | 基线正常 |
| **AgentBucket** | ❌ **FAILED** | — | 缺陷 |
| **Image** | ✅ ACTIVE | ❌ **500** | 缺陷 |
| **CFS** | ❌ `FileSystemNotFound` | — | 环境问题（账号无 CFS） |

**错��原文**

AgentBucket：
```
[FAILED] 工具 sdt-2z8b3zfs 进入终态 FAILED:
ResourceUnavailable.Provider: Internal server error
```

Image：
```
[InternalError.Unknown] Internal server error
(RequestId: 9f23f1bc-0524-4816-bd72-d2e7b959d6f6)
```

CFS：
```
[InvalidParameterValue.StorageMount] failed to describe CFS mount targets for cfs-45a313f3e:
Code=ResourceNotFound.FileSystemNotFound, Message=资源不存在: 该文件系统不存在
```

**对照实验（确认是 GPU 特有）**

| 组合 | 结果 |
|---|---|
| CPU 工具 + Image 挂载 | ✅ **实例正常启动** |
| CPU 工具 + AgentBucket 挂载 | ✅ **正常**（TC-02 已验） |
| **GPU 工具 + Image 挂载** | ❌ 500 |
| **GPU 工具 + AgentBucket 挂载** | ❌ FAILED |

**最小复现配置**

```python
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
# CreateSandboxTool → ACTIVE
# StartSandboxInstance → 500 InternalError.Unknown
```

### GPU-15 ~ 18（因 GPU-14 失败而 BLOCKED）

| ID | 用例 | 状态 | 说明 |
|---|---|---|---|
| GPU-15 | 存储跨实例一致 | ⛔ BLOCKED | 依赖 GPU-14 实例 |
| GPU-16 | 挂载场景下 GPU 仍可用 | ⛔ BLOCKED | 依赖 GPU-14 实例 |
| GPU-17 | 只读挂载写入被拒 | ⛔ BLOCKED | 无法创建只读挂载实例 |
| GPU-18 | GPU 计算结果落盘 | ⛔ BLOCKED | 无可用挂载点 |

> 这四项的**测试逻辑已实现**在 `scripts/tc_gpu.py` 中，待缺陷修复后可直接跑通。

---

## E 组：访问（GPU-19 ~ 20）

### GPU-19 AcquireSandboxInstanceToken

| 项 | 内容 |
|---|---|
| **步骤** | 启动实例 → `AcquireSandboxInstanceToken(InstanceId)` |
| **断言** | 返回 Token；含 ExpiresAt；含 TrafficToken |

**实测**：✅

| 字段 | 实测 |
|---|---|
| Token | 47 字符（`sit_` 前缀） |
| ExpiresAt | `2026-12-01T06:06:44Z` |
| TrafficToken | 有 |

---

### GPU-20 用 Token 访问 envd

| 项 | 内容 |
|---|---|
| **目的** | 验证鉴权边界真实生效 |
| **步骤** | 对 `https://49983-{instanceId}.ap-beijing.tencentags.com/health` 发三种请求 |

**断言与实测（3/3 PASS）**

| 请求 | 期望 | 实测 |
|---|---|---|
| `X-Access-Token: <正确>` | 204 | ✅ **204**（38 ms） |
| `X-Access-Token: invalid` | ≠ 204 | ✅ **401** |
| 不带 Token | ≠ 204 | ✅ **401** |

**发现：数据面就绪有延迟，会返回 425**

实例刚 RUNNING 时立即访问返回 **HTTP 425（Too Early）**，约 1 分钟后变 204。

> `425 Too Early` 是 envd 数据面尚未完全就绪的中间态。
> **建议调用方对 425 做重试**，不要当作失败。脚本已在访问前做探活重试。

---
---

# 第三部分：测试结论

## 1. 通过率汇总

| 组 | 用例范围 | 结论 | 通过 / 总数 |
|---|---|---|---|
| **A 镜像** | GPU-01 ~ 03 | ✅ **PASS** | 11 / 11 检查点 |
| **B 工具** | GPU-04 ~ 08 | ✅ **PASS** | 9 / 9（GPU-07 按设计 SKIP） |
| **C 运行** | GPU-09 ~ 13 | ✅ **PASS** | 11 / 11 |
| **D 存储** | GPU-14 ~ 18 | ❌ **FAIL** | 0 / 5（GPU-14 缺陷，其余 BLOCKED） |
| **E 访问** | GPU-19 ~ 20 | ✅ **PASS** | 4 / 4 |
| **合计** | **20 用例** | **4 组通过 / 1 组失败** | **35 / 40 检查点** |

### 一句话结论

> **GPU 沙箱的核心链路（镜像 → 工具 → 实例 → GPU 计算 → Token 访问）全部可用且已实测通过；
> 但 GPU 与存储挂载的组合不可用，这是本账号命名下必须修复的阻塞缺陷。**

---

## 2. 关键实测数据

### 2.1 硬件与软件

| 项 | 值 |
|---|---|
| GPU 型号 | **NVIDIA GeForce RTX 5090 D v2** |
| 显存 | **24455 MiB**（25141116928 bytes） |
| 驱动版本 | **590.48.01** |
| 驱动支持 CUDA | **13.1** |
| 镜像内 CUDA runtime | **12080**（12.8） |
| 卡数 | 1（单卡资源组） |

### 2.2 CUDA 计算

```
backend   = cuda     ✅
correct   = true     ✅
checksum  = 130560.0 ✅
elements  = 256
```

### 2.3 耗时

| 操作 | 耗时 |
|---|---|
| Tool 创建 → ACTIVE | **5.3 s** |
| 实例启动 → RUNNING | **102 ~ 135 s**（含资源排队） |
| envd `/health` 响应 | **38 ms** |

---

## 3. 缺陷清单

### DEFECT-GPU-01：GPU 与存储挂载组合不可用（高）

| 项 | 内容 |
|---|---|
| **严重度** | **高** |
| **现象** | GPU 工具配任何 `StorageMounts` 都无法启动实例 |
| **细分** | AgentBucket → 工具创建 FAILED；Image → 实例启动 500 |
| **对照** | CPU 工具配同样后端全部正常 |
| **影响** | 模型权重/数据集无法放外部存储，只能打进镜像或运行时下载 |
| **状态** | 待平台修复 |

### ISSUE-GPU-01：缺 GPUResourceGroupId 的错误信息误导（低）

| 项 | 内容 |
|---|---|
| **现象** | 报 `Resources: CPU is required; Memory is required` |
| **期望** | 明确提示缺少 `GPUResourceGroupId` |
| **影响** | 使用者补错参数 |

### ISSUE-GPU-02：数据面就绪延迟返回 425（中）

| 项 | 内容 |
|---|---|
| **现象** | 实例 RUNNING 后立即访问返回 HTTP 425 Too Early |
| **建议** | 文档标注 425 语义；调用方对 425 重试 |

### ISSUE-GPU-03：单卡资源池排队较久（中）

| 项 | 内容 |
|---|---|
| **现象** | 启动常需重试 1–4 次 `ResourceUnavailable` |
| **建议** | 增加资源池容量，或提供排队队列语义 |

---

## 4. 建议与后续

### 4.1 给平台

1. **优先修复 DEFECT-GPU-01** —— 这是 GPU 沙箱能否用于真实训练/推理的关键
2. 修正 GPU-05 的错误提示，直接在报错里点名 `GPUResourceGroupId`
3. 文档补充 425 语义与重试建议
4. 评估单卡资源池容量

### 4.2 后续可扩展用例

| 方向 | 说明 |
|---|---|
| 多卡 | 换多卡资源组验证 `nvidia-smi -L` 卡数与卡间通信 |
| GPU 性能基准 | 矩阵乘法 / 显存带宽基线 |
| 模型真实推理 | 加载小模型（如 resnet18）跑通前向 |
| Pause/Resume | GPU 实例暂停恢复后 CUDA context 是否保持 |
| VPC 模式 GPU | GPU + 私有网络组合 |

### 4.3 复现方式

```bash
# 全量
python3 scripts/tc_gpu.py --all

# 分组
python3 scripts/tc_gpu.py --group image     # A 组，零成本，可反复跑
python3 scripts/tc_gpu.py --group tool      # B 组，只建 Tool 不占卡
python3 scripts/tc_gpu.py --group runtime   # C 组，占 1 张 GPU
python3 scripts/tc_gpu.py --group storage   # D 组，当前会失败
python3 scripts/tc_gpu.py --group access    # E 组
```

> **执行顺序建议**：A → B → C → E → D。
> 单卡资源组同一时刻只能跑一个实例，D 组放最后可避免占用卡导致 E 组失败。

---

## 附录：文件索引

| 文件 | 说明 |
|---|---|
| [`scripts/tc_gpu.py`](../scripts/tc_gpu.py) | 全部 20 用例的可执行实现 |
| [`GPU/image/Dockerfile`](../GPU/image/Dockerfile) | GPU 业务镜像定义 |
| [`GPU/image/gpu_check.py`](../GPU/image/gpu_check.py) | CUDA 计算校验脚本 |
| [`GPU/image/build.sh`](../GPU/image/build.sh) | 镜像构建脚本（默认 DRY_RUN） |
| [`GPU/image/README.md`](../GPU/image/README.md) | 构建与注册 Tool 指南 |
| [`reports/TC-GPU-SUMMARY.md`](TC-GPU-SUMMARY.md) | 执行报告（含证据原文） |
| [`testcases/gpu/`](../testcases/gpu/) | 各用例独立明细文档 |
