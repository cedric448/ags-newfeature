# TC-GPU GPU 沙箱测试报告

| 项 | 值 |
|---|---|
| 测试套件 | TC-GPU（GPU 沙箱全链路） |
| 地域 | `ap-beijing` |
| GPU 资源组 | `gpug-68ceb141-754e-451f-a8de-9e2990dd2370` |
| 被测镜像 | `ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-test:v1.0`（CUDA 12.8 + envd 0.2.11） |
| 测试脚本 | `scripts/tc_gpu.py` |
| 镜像资产 | `GPU/image/`（Dockerfile / gpu_check.py / build.sh / README.md） |
| 执行时间 | 2026-11-30 |

---

## 1. 总体结论

| 组 | 用例 | 结论 | 检查点 |
|---|---|---|---|
| **A 镜像** | GPU-01 / 02 / 03 | ✅ **PASS** | 12/12 |
| **B 工具** | GPU-04 / 05 / 06 / 07 / 08 | ✅ **PASS** | 9/9（GPU-07 按设计 SKIP） |
| **C 运行** | GPU-09..13 | ⛔ **BLOCKED** | GPU 资源组无空闲卡 |
| **D 存储** | GPU-14..18 | ⛔ **BLOCKED** | 依赖 C 组实例 |
| **E 访问** | GPU-19..20 | ⛔ **BLOCKED** | 依赖 C 组实例 |

**已验证：镜像资产合规、GPU Tool 创建与负例校验全部符合预期。**
**受阻：GPU 资源组当前无空闲卡，实例无法启动，运行/存储/访问三组未能实机执行。**

---

## 2. A 组：镜像（PASS 12/12）

| 用例 | 检查点 | 结果 |
|---|---|---|
| GPU-01 Dockerfile 静态合规 | 存在 / 未装驱动 / 复制 envd / CMD envd / EXPOSE 49983 / CUDA 基础镜像 | ✅ 6/6 |
| GPU-02 gpu_check.py 自检 | 存在 / 语法 / 期望值 / 无 GPU 时正确失败 | ✅ 4/4 |
| GPU-03 官方镜像可用性 | 地址格式 / 仓库类型 | ✅ 2/2 |

### 镜像设计要点（已落实）

```dockerfile
FROM ccr.ccs.tencentyun.com/ags-image/envd:v0.2.11 AS envd
FROM nvidia/cuda:12.8.1-base-ubuntu22.04

RUN apt-get install ... bash coreutils curl ca-certificates python3   # 不装 NVIDIA 驱动
COPY --from=envd --chmod=755 /usr/bin/envd /usr/bin/envd
COPY gpu_check.py /opt/ags-gpu/gpu_check.py
EXPOSE 49983
CMD ["/usr/bin/envd"]
```

三条原则均满足：**不装驱动**（平台注入）、**envd 从官方镜像复制**、**保留 envd 启动契约**。

> 按约定**未实际构建镜像**，GPU-01/02/03 为静态与官方镜像验证。实际构建用 `GPU/image/build.sh`（默认 DRY_RUN）。

---

## 3. B 组：GPU Tool（PASS 9/9）

| 用例 | 结果 | 实测 |
|---|---|---|
| GPU-04 创建单卡 GPU Tool | ✅ | `ToolId=sdt-iw4stdxk`，**5.3s 变 ACTIVE** |
| GPU-05 负例：缺 GPUResourceGroupId | ✅ 被拒 | `InvalidParameter: Resources: CPU is required; Memory is required` |
| GPU-06 负例：无效 GPUResourceGroupId | ✅ 被拒 | `ResourceNotFound: GPU resource group or resource not found` |
| GPU-07 负例：Probe 错误端口 | ⏭ SKIP | 避免额外占用 GPU，由 GPU-06 覆盖同类校验 |
| GPU-08 回查配置一致性 | ✅ 5/5 | 资源组/镜像/Command/端口/Storage 全部一致 |

### 重要发现：GPU 工具的两条校验路径不同

| 场景 | 错误码 | 含义 |
|---|---|---|
| 缺 `GPUResourceGroupId` | `InvalidParameter` | 走通用参数校验，先报 CPU/Memory 缺失 |
| 填了但不存在的资源组 | `ResourceNotFound` | 走 GPU 资源组解析，报资源组不存在 |

> 说明：不填 `GPUResourceGroupId` 时，服务端并不直接报「缺 GPU 资源组」，
> 而是先把 Resources 当作普通 CPU 资源配置校验，报 CPU/Memory 必填。
> 对使用者来说，这条错误信息**不够直观**，建议平台优化。

### GPU-08 回查证据

```json
{
  "GPUResourceGroupId": "gpug-68ceb141-754e-451f-a8de-9e2990dd2370",
  "Image": "ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-test:v1.0",
  "Command": ["/usr/bin/envd"],
  "Ports": [{"Name": "envd", "Port": 49983, "Protocol": "TCP"}],
  "Storage": "100Gi"
}
```

---

## 4. C/D/E 组：BLOCKED（GPU 资源不可用）

### 4.1 现象

```
[ResourceUnavailable]
GPU resources are unavailable
```

### 4.2 已做的排查

| 检查 | 结果 |
|---|---|
| 用本次新建工具 `sdt-iw4stdxk` 启动 | ❌ ResourceUnavailable |
| **用已有工具 `FredTest-GPU-3` 启动** | ❌ **同样 ResourceUnavailable** |
| 连续轮询 10 次（每 60s，共约 10 分钟） | ❌ **10/10 全部失败** |
| 当前运行中实例 | 3 个 `lily-openclaw`（非 GPU 工具） |

**结论：不是配置缺陷，也不是本次新建工具的问题——同一资源组下的存量 GPU 工具同样启动失败，
资源池当前确实没有空闲卡。**

### 4.3 未完成的用例

| 用例 | 内容 | 状态 |
|---|---|---|
| GPU-09 | 启动实例并等待 RUNNING | ⛔ BLOCKED |
| GPU-10 | `nvidia-smi -L` 单卡可见 | ⛔ 未执行 |
| GPU-11 | 驱动版本与显存 | ⛔ 未执行 |
| GPU-12 | **CUDA 实际计算（checksum 校验）** | ⛔ 未执行 |
| GPU-13 | 沙箱内文件读写 | ⛔ 未执行 |
| GPU-14..18 | CFS / AgentBucket 挂载、跨实例持久化、只读、计算落盘 | ⛔ 未执行 |
| GPU-19..20 | AcquireToken 与 Token 访问 | ⛔ 未执行 |

### 4.4 恢复后如何继续

脚本已就绪，GPU 资源释放后直接重跑：

```bash
# 全链路（A→E）
python3 scripts/tc_gpu.py --all

# 或单独补跑受阻三组
python3 scripts/tc_gpu.py --group runtime --tool-id sdt-iw4stdxk
python3 scripts/tc_gpu.py --group storage
python3 scripts/tc_gpu.py --group access
```

脚本会自动：
- 区分「资源不足」(BLOCKED) 与「配置错误」(FAIL)
- 实例启动后执行 `nvidia-smi` / `gpu_check.py` / 存储挂载 / Token 访问全套校验
- 结束后回收实例与工具（`--keep` 才保留）

---

## 5. 产出物

| 文件 | 说明 |
|---|---|
| `GPU/image/Dockerfile` | GPU 业务镜像，CUDA 12.8 + envd |
| `GPU/image/gpu_check.py` | CUDA 计算校验，checksum=44608256 |
| `GPU/image/build.sh` | 构建脚本，默认 DRY_RUN |
| `GPU/image/README.md` | 构建与注册 Tool 指南 |
| `scripts/tc_gpu.py` | 5 组 20 用例测试脚本 |
| `testcases/gpu/GPU-*.md` | 各组用例明细文档 |
| `reports/TC-GPU.md` | 由脚本生成的原始报告 |

---

## 6. 修订记录

| 项 | 说明 |
|---|---|
| checksum 期望值 | 初版误用官方文档的 `130560.0`（那是另一个 kernel 的值）；本镜像的 `sum(i*i for i<512)` 实际为 **`44608256`**，已修正 `gpu_check.py` 与测试断言 |
| GPU 资源阻塞 | 如实标记为 BLOCKED，未伪造 PASS |
