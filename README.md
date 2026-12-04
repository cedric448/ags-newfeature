# AGS 新功能测试

腾讯云 Agent Runtime / Agent Sandbox（AGS）新功能的测试工程：测试方案、可复现脚本、逐用例测试文档与缺陷记录。

- 主地域：`ap-beijing`（弹性部署因地域限制使用 `ap-shanghai`）
- AGS API 版本：`2025-09-20`
- 测试日期：2026-09-19

---

## 测试结果总览

| 测试例 | 名称 | 结论 | 检查点 | 报告 |
|---|---|---|---|---|
| TC-01 | 沙箱基线：TCR 镜像创建工具并启动实例 | ✅ PASS | 10/10 | [报告](reports/cases/TC-01-BASELINE.md) |
| TC-02 | AgentBucket 持久化存储 | ✅ PASS | 17/17 | [报告](reports/cases/TC-02-AGENTBUCKET.md) |
| TC-03 | Agent Engine（弹性部署 Deployment） | ✅ PASS | 17/17 | [报告](reports/cases/TC-03-AGENT-ENGINE.md) |
| TC-04 | AgentCFS 共享存储 | ⚠️ PASS | 13/14 | [报告](reports/cases/TC-04-AGENTCFS.md) |
| TC-05 | 存储模板挂载与读写性能（CFS/COS/CBS） | ✅ 已打通 | 5/5 | [报告](reports/cases/TC-05-STORAGE.md) |
| TC-06 | auto-snapshot 启动速度对照 | ⚠️ 无差异 | 4/4 | [报告](reports/cases/TC-06-AUTO-SNAPSHOT.md) |
| TC-07 | 快照创建实例的真实加速验证 | ⚠️ 无收益 | 5/5 | [报告](reports/cases/TC-07-SNAPSHOT-START.md) |
| TC-08 | 带内存快照与 Pause/Resume 延迟 | ⚠️ 能力受限 | 6/6 | [报告](reports/cases/TC-08-PAUSE-RESUME.md) |
| TC-09 | 数据面文件上传上限（413 / 分片） | ✅ 已定位 | 5/5 | [报告](reports/cases/TC-09-UPLOAD-LIMIT.md) |
| TC-10 | 系统盘真实生效验证（含存量工具更新与特殊档位） | ✅ PASS | 15/15 | [报告](reports/cases/TC-10-SYSTEM-DISK.md) |
| TC-11 | 镜像预热 PreCacheImage 接口 | ✅ PASS | 14/14 | [报告](reports/cases/TC-11-PRECACHE.md) |
| TC-12 | VPC 代理出网 + NetworkPolicy 禁网/放行 | ✅ PASS | 11/11 | [报告](reports/cases/TC-12-NETPOLICY.md) |
| TC-GPU | GPU 沙箱全链路（镜像/工具/运行/存储/访问） | ⚠️ 4 组通过 / 1 组缺陷 | 35/40 | [用例全集](reports/TC-GPU-CASES.md) |
| TC-AgentDB | TDSQL AgentDB（广州）功能/性能/隔离 | ⛔ 1 PASS / 27 BLOCKED | 1/28 | [用例全集](reports/TC-AGENTDB-CASES.md) |

**合计：12 个测试例，147 个检查点；累计 3 个缺陷（BUG-01/02、DEFECT-GPU-01）。**

> TC-GPU 为 20 个用例的独立套件，详见 [reports/TC-GPU-CASES.md](reports/TC-GPU-CASES.md)。

完整结论、关键发现与文档偏差清单见 **[reports/SUMMARY.md](reports/SUMMARY.md)**。

### 暂缓项

WAA 沙箱、OSWorld 沙箱因依赖较重暂缓；快照相关能力已在 TC-06～TC-08 中实测完成。

---

## 目录结构

```
.
├── README.md
├── .env.example                    # 环境变量模板
├── .gitignore
│
├── docs/
│   ├── requirements/               # 原始需求文档
│   │   ├── p.md                    # 测试目标与用例清单
│   │   └── agentbucket.md          # AgentBucket 官方手册（存档）
│   ├── design/
│   │   ├── test-plan.md            # 测试方案（环境摸底、踩坑、用例设计）
│   │   └── decisions.md            # 与用户确认的决策记录
│   └── references/                 # 外部参考资料（产品文档存档）
│       ├── agscbs-disk.md          # AgentCBS 数据盘接入
│       ├── agscbs-sys.md           # AgentCBS 系统盘开关
│       ├── auto-snapshot.md        # 暂停恢复 / Snapshot / Fork 性能报告
│       ├── agentbucket-agentcfs-setup.md
│       └── aio-sandbox-image-investigation.md
│
├── lib/                            # 公共库
│   ├── config.py                   # 配置与环境变量
│   ├── ags_api.py                  # AGS 控制面封装
│   ├── e2b_api.py                  # E2B 数据面封装
│   ├── recorder.py                 # 测试记录与文档生成
│   └── cleanup.py                  # 资源自动回收
│
├── scripts/                        # 测试脚本，编号与测试例一一对应
│   ├── tc01_baseline.py            # TC-01
│   ├── tc02_agentbucket.py         # TC-02
│   ├── tc03_agent_engine.py        # TC-03
│   ├── tc04_agentcfs.py            # TC-04
│   ├── tc05_storage_template.py    # TC-05 存储模板挂载与基准
│   ├── tc05_cbs_volume.py          # TC-05 AgentCBS 卷管理
│   ├── tc06_auto_snapshot.py       # TC-06
│   ├── tc07_snapshot_start.py      # TC-07
│   ├── tc08_pause_resume.py        # TC-08
│   ├── tc09_probe_upload_limit.py  # TC-09 上传上限探测
│   ├── tc09_probe_upload_edge.py   # TC-09 阈值精确定位
│   ├── tc10_system_disk.py         # TC-10 系统盘真实生效
│   ├── tc10_5_update_disk.py       # TC-10-5 存量工具更新容量
│   ├── tc11_precache.py            # TC-11 镜像预热接口
│   ├── tc12_netpolicy.py           # TC-12 代理 + NetworkPolicy
│   ├── bug02_clock_vdso.py         # BUG-02 vDSO 时钟回退复现
│   └── tools/                      # 通用工具脚本
│       ├── check_readiness.py      # 环境就绪检查
│       └── chunked_upload.py       # 客户端分片上传实现
│
├── reports/
│   ├── SUMMARY.md                  # 总报告（结论 / 缺陷 / 偏差汇总）
│   ├── cases/                      # 每个测试例一份报告
│   │   ├── TC-01-BASELINE.md
│   │   ├── TC-02-AGENTBUCKET.md
│   │   ├── TC-03-AGENT-ENGINE.md
│   │   ├── TC-04-AGENTCFS.md
│   │   ├── TC-05-STORAGE.md
│   │   ├── TC-06-AUTO-SNAPSHOT.md
│   │   ├── TC-07-SNAPSHOT-START.md
│   │   ├── TC-08-PAUSE-RESUME.md
│   │   ├── TC-09-UPLOAD-LIMIT.md
│   │   ├── TC-10-SYSTEM-DISK.md
│   │   ├── TC-11-PRECACHE.md
│   │   ├── TC-12-NETPOLICY.md
│   └── artifacts/                  # 原始测量数据（不入库）
│
├── testcase-details/               # 逐用例明细（自动生成，25 份）
│
├── image/
│   └── dsh/                        # DeepSeek Harness 自定义镜像
│
└── data/references/                # 大体积参考数据（预留）
```

### 三层文档关系

| 层级 | 位置 | 粒度 | 用途 |
|---|---|---|---|
| 总报告 | reports/SUMMARY.md | 全部测试例 | 一页看全貌：结论、缺陷、文档偏差 |
| 用例报告 | reports/cases/TC-XX-*.md | 一个测试例 | 测试设计、完整数据、结论 |
| 用例明细 | testcase-details/TC-XX-N-*.md | 一个检查点 | 单用例的环境、步骤、实际输出 |

---

## 快速开始

### 1. 准备环境

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install tencentcloud-sdk-python 'e2b-code-interpreter==2.6.2' 'e2b==2.21.0' requests
```

### 2. 配置凭证

```bash
cp .env.example .env
# 编辑 .env，填入腾讯云 AK/SK、E2B API Key、被测资源 ID
```

关键变量：

| 变量 | 说明 |
|---|---|
| `TENCENTCLOUD_SECRET_ID` / `_SECRET_KEY` | 腾讯云 API 密钥 |
| `TENCENTCLOUD_REGION` | 默认 `ap-beijing` |
| `E2B_API_KEY` / `E2B_DOMAIN` | E2B 数据面 |
| `AGS_ROLE_ARN` | CAM 角色（拉镜像 / 访问存储） |
| `AGS_VPC_ID` / `AGS_SUBNET_ID` / `AGS_SECURITY_GROUP_ID` | VPC 模式必需 |
| `AGT_IMAGE` / `AGT_ENVD_PATH` | 被测沙箱镜像及其 envd 路径 |
| `AGENTBUCKET_LIBRARY_ID` / `_SPACE_ID` / `_LIBRARY_SECRET` | AgentBucket |
| `AGENTCFS_FILE_SYSTEM_ID` / `AGENTCFS_PATH` | AgentCFS |

### 3. 就绪检查

```bash
python3 scripts/tools/check_readiness.py        # 检查镜像 tag、envd、CFS 挂载点
python3 scripts/tools/check_readiness.py --e2e  # 额外做端到端冒烟
```

### 4. 执行测试

```bash
python3 scripts/tc01_baseline.py                                    # TC-01 北京，VPC
python3 scripts/tc02_agentbucket.py                                 # TC-02 北京，VPC
python3 scripts/tc03_agent_engine.py                                # TC-03 上海，PUBLIC
python3 scripts/tc04_agentcfs.py                                    # TC-04 北京，VPC
python3 scripts/tc05_storage_template.py --small                    # TC-05 存储模板基准
python3 scripts/tc05_cbs_volume.py --status                         # TC-05 CBS 卷管理
python3 scripts/tc06_auto_snapshot.py                               # TC-06 auto-snapshot 对照
python3 scripts/tc07_snapshot_start.py --probe-ms 500               # TC-07 快照启动
python3 scripts/tc08_pause_resume.py --verify-memory                # TC-08 Pause/Resume
python3 scripts/tc09_probe_upload_limit.py --hi 256                 # TC-09 上传上限探测
python3 scripts/tc10_system_disk.py                                 # TC-10 系统盘生效验证
python3 scripts/tc10_5_update_disk.py                               # TC-10-5 存量工具改容量
python3 scripts/tc11_precache.py                                    # TC-11 镜像预热接口
python3 scripts/tc12_netpolicy.py --probe-only                      # TC-12 代理链路验证
```

> **重要**：测量启动/恢复延迟时务必把 `ProbePeriodMs` 压到 500ms，
> 默认 2000ms 会让冷启动虚高约 1.5 倍，掩盖真实差异（详见 TC-07）。

> 所有脚本内置 `CleanupRegistry`，测试结束自动回收实例与工具。
> 排障时设 `AGS_KEEP_RESOURCES=1` 保留资源；`AGS_TEST_PREFIX` 可改资源名前缀。

---

## 关键发现

### 1. 沙箱启动失败的根因（5 个配置问题叠加）

原始失败现象是 `FailedOperation.Timeout`，容易被误判为地域故障。逐项定位后：

| # | 报错 | 根因 | 解法 |
|---|---|---|---|
| 1 | `MissingParameter.RoleArn` | `ToolType=custom` 且 `ImageRegistryType` 为 `enterprise`/`personal` 时 `RoleArn` 必填 | 配置 CAM 角色 |
| 2 | `MissingParameter.VPCParameters` | **VPC 模式强制要求 `SecurityGroupIds`**，不只是 `SubnetIds` | 补安全组 |
| 3 | `ResourceNotFound.Image` | TCR 镜像地址必须用**实例域名**而非实例 ID | 用 `<name>.tencentcloudcr.com` |
| 4 | `FailedOperation.ContainerStart` | 启动命令指向的 envd 路径不存在（镜像内已有 `/usr/bin/envd`） | 修正启动命令 |
| 5 | `InvalidParameter: InstanceIds.0 类型错误` | `StartSandboxInstance` 返回 `{"Instance":{"InstanceId":...}}` 嵌套结构 | 解析嵌套字段 |

### 2. 缺陷 BUG-02：沙箱内高精度计时回退系统调用（高）

AGS 沙箱内 `clock_gettime(CLOCK_MONOTONIC)` **不走 vDSO 快路径**，每次陷入内核：

| 指标 | AGS 沙箱 | 正常 KVM 虚机 |
|---|---|---|
| `clock_gettime(MONOTONIC)` | **240–297 ns** | 26–29 ns |
| `clock_gettime(MONOTONIC_COARSE)` | 3.9 ns | 5.8 ns |
| `via_glibc` vs `via_syscall` | 240.0 vs 240.2 ns（**相等 = 未走 vDSO**） | 显著分离 |

5 个 Tool（custom / code-interpreter）、两种网络模式（SANDBOX / VPC）**全部复现**。
根因指向 PVM（`kvm_pvm_guest`）下 kvm-clock 初始化日志完全缺失，pvclock 页未建立。

业务影响：KV 基准吞吐 69 万 req/s（AGS）vs 185 万（Docker）。

详见 **[reports/cases/BUG-02-VDSO-CLOCK.md](reports/cases/BUG-02-VDSO-CLOCK.md)**，
复现脚本 `scripts/bug02_clock_vdso.py`。

### 3. 缺陷 BUG-01：CFS 实例级只读收紧不生效（中高）

- **复现**：工具级 `ReadOnly=false`，实例级 `MountOptions.ReadOnly=true`
- **实际**：控制面接受并原样回读 `true`，但沙箱内挂载仍是 `rw`，写入成功
- **期望**：挂载只读，写入被拒绝
- **对照**：AgentBucket 的同类能力**正常**，问题限定在 CFS 路径
- **影响**：依赖只读保护隔离多租户数据的场景存在数据误写风险

详见 [reports/cases/TC-04-AGENTCFS.md](reports/cases/TC-04-AGENTCFS.md) 与 `testcase-details/TC-04-6-*.md`。

### 3. 其他值得注意的行为

- **弹性部署仅支持 `ap-shanghai` / `ap-hongkong`**；`ap-beijing`、`ap-guangzhou`、`ap-singapore` 返回 `UnsupportedRegion`
- **Persistent 工具有类型限制**：仅 `custom` / `mobile` / `android-world` / `osworld` / `waa` 支持，`code-interpreter` 会被拒
- **Deployment 数据面域名含 `.agents.` 段**：`https://{port}-{dpl-id}.{region}.agents.tencentags.com`，写错会得到 `400 invalid sandbox id`
- **CFS `Path` 校验延迟**：`Path` 不存在时 `CreateSandboxTool` 仍返回 ACTIVE，直到 `StartSandboxInstance` 才报错
- **envd `/health` 返回 204**（非 200），AGS 探针判定为成功
- **普通 NFS 型 CFS 可用于 AGS**：文档要求「Agent 文件系统」，但实测普通 NFS 也能正常挂载读写

完整的上传踩坑（413 上限、分片绕过、并发失败）见 **[reports/cases/TC-09-UPLOAD-LIMIT.md](reports/cases/TC-09-UPLOAD-LIMIT.md)**。

### 4. 存储模板（VolumeTemplate）挂载与性能

`StorageMounts` 支持三种来源：旧版 `StorageSource`、数据卷 `Volume`、存储模板 `VolumeTemplate`。
实测（`scripts/tc05_storage_template.py`，详见 **[reports/cases/TC-05-STORAGE.md](reports/cases/TC-05-STORAGE.md)**）：

- **CFS / COS 存储模板可正常挂载**（SANDBOX 网络模式 + 4C8Gi 自定义镜像）
- **AgentCBS 可用但路径不同**：不走 `VolumeTemplate`，而是 `CreateVolume` 建数据卷 + 实例级挂载
  - 启动实例时**必须**同时传 `Metadata: x-ags-agent-cbs-system-disk="true"` 开启 AgentCBS 系统盘，否则报
    `AgentCBS Volume requires an AgentCBS SystemDisk instance`
  - E2B 侧用 `x-storage`（JSON 字符串，字段为小驼峰 `volumeId` / `mountPath`）
  - **ReadWriteOnce 独占**：卷被占用时二次挂载报 `409 ResourceInUse`，换实例前须先停原实例并等卷释放
- 单机顺序（256 MiB）：**CBS 写 128 / 冷读 79 MB/s**；CFS 写 58 / 读 87；COS 写 54 / 读 146
- 单机小文件（4K×2000 写）：**CBS 4.8s（最快）**；CFS 22.5s；**COS 513s（差 107 倍，基本不可用）**
- 跨实例持久化：CBS / CFS / COS 均验证通过（sha256 一致）
- 性能离散度大（同配置实例间可达 11 倍），单次测量不宜作绝对基准

完整的 12 条文档与实现偏差见 [reports/SUMMARY.md](reports/SUMMARY.md)。

---

## GPU 沙箱测试（TC-GPU）

20 个用例，五组递进，覆盖 `GPU/p.md` 的三项要求。完整文档见 **[reports/TC-GPU-CASES.md](reports/TC-GPU-CASES.md)**
（测试设计 / 测试步骤 / 测试结论三部分）。

| 组 | 用例 | 结论 | 说明 |
|---|---|---|---|
| **A 镜像** | GPU-01 ~ 03 | ✅ PASS | Dockerfile 合规、校验脚本自检、官方镜像 |
| **B 工具** | GPU-04 ~ 08 | ✅ PASS | 创建/回查 + 2 个负例 |
| **C 运行** | GPU-09 ~ 13 | ✅ PASS | 单卡识别、CUDA 真实计算 |
| **D 存储** | GPU-14 ~ 18 | ❌ **FAIL** | GPU + StorageMounts 组合缺陷 |
| **E 访问** | GPU-19 ~ 20 | ✅ PASS | Token 鉴权 204 / 401 |

### 实测基线

| 项 | 值 |
|---|---|
| GPU | NVIDIA GeForce RTX 5090 D v2 |
| 显存 | 24455 MiB |
| 驱动 / CUDA | 590.48.01 / 13.1（驱动支持） |
| 镜像 runtime | 12080（CUDA 12.8） |
| Tool 创建耗时 | 5.3 s |
| 实例启动耗时 | 102 ~ 135 s（含排队） |

### CUDA 计算校验结果

```json
{ "backend": "cuda", "correct": true, "checksum": 130560.0, "elements": 256 }
```

### 缺陷

| ID | 严重度 | 摘要 |
|---|---|---|
| **DEFECT-GPU-01** | 高 | GPU 工具 + 任何 StorageMounts 都无法启动实例（Image→500，AgentBucket→FAILED） |
| ISSUE-GPU-01 | 低 | 缺 `GPUResourceGroupId` 时报「CPU/Memory 必填」，信息误导 |
| ISSUE-GPU-02 | 中 | 实例刚 RUNNING 时 envd 返回 425 Too Early，建议调用方重试 |

### 目录

| 路径 | 说明 |
|---|---|
| [`reports/TC-GPU-CASES.md`](reports/TC-GPU-CASES.md) | **用例全集**（设计/步骤/结论） |
| [`reports/TC-GPU-SUMMARY.md`](reports/TC-GPU-SUMMARY.md) | 执行报告（证据原文） |
| [`scripts/tc_gpu.py`](scripts/tc_gpu.py) | 20 用例可执行实现 |
| [`testcases/gpu/`](testcases/gpu/) | 每个用例独立明细文档 |
| [`GPU/image/`](GPU/image/) | 镜像资产（Dockerfile / gpu_check.py / build.sh） |

### 执行

```bash
python3 scripts/tc_gpu.py --all

# 或分组（推荐顺序 A → B → C → E → D）
python3 scripts/tc_gpu.py --group image
python3 scripts/tc_gpu.py --group tool
python3 scripts/tc_gpu.py --group runtime
python3 scripts/tc_gpu.py --group access
python3 scripts/tc_gpu.py --group storage
```

---

## AgentDB 测试（TC-AgentDB）

TDSQL-C MySQL AI 能力（Workspace / AI 缓存 / Branch）测试，**地域限定广州**
（`ap-guangzhou-agentdb` 专区）。28 个用例覆盖功能、性能、读写 FS/DB、隔离性、隔离能力。
完整文档见 **[reports/TC-AGENTDB-CASES.md](reports/TC-AGENTDB-CASES.md)**。

| 组 | 用例 | 结论 | 说明 |
|---|---|---|---|
| **A 功能** | ADB-01 ~ 08 | ⛔ BLOCKED | 专区未就绪 |
| **B 性能** | ADB-09 ~ 14 | ⛔ BLOCKED | 依赖实例 |
| **C 读写性能** | ADB-15 ~ 20 | ⛔ BLOCKED | 依赖实例 |
| **D 隔离性** | ADB-21 ~ 25 | ⛔ BLOCKED | 依赖分支 |
| **E 隔离能力** | ADB-26 ~ 28 | ⚠️ 1 PASS / 2 BLOCKED | ADB-28 已实测 |

### 阻塞根因

| 检查 | 结果 |
|---|---|
| `CreateWorkspace` 接口 | ✅ 已开放 |
| `ap-guangzhou-agentdb` 可用区 | ❌ **不存在** |
| 专区子网（`CreateSubnet` 指定该 Zone） | ❌ `ResourceNotFound` |
| 对照：普通可用区 `ap-guangzhou-7` 创建实例 | ✅ 成功（但无 AgentDB 能力） |

**结论：API 已开放，但 AgentDB 专属可用区资源未就绪** —— 文档亦标注「邀测阶段」。

### 产品关键约束（文档交叉核对）

| 约束 | 值 |
|---|---|
| 地域 / 可用区 | 仅广州 / 仅 `ap-guangzhou-agentdb` |
| 部署 | 仅单可用区，不可扩展 |
| 实例形态 | 仅预置资源，无 Serverless |
| 产品系列 | 仅 2.0 |
| 计费 | 仅按量 |
| 规格下限 | 8核16GB |
| Workspace 限额 | **500GB**，不可修改 |
| 分支上限 | **每实例 5 个** |
| AI 缓存 | **开通后不可关闭** |
| 隔离方式 | `IsolateInstance` 被拒，须用 `DeleteWorkspace` |
| SSL 接口 | 全部不支持 |

### 目录

| 路径 | 说明 |
|---|---|
| [`reports/TC-AGENTDB-CASES.md`](reports/TC-AGENTDB-CASES.md) | **用例全集**（设计/步骤/结论） |
| [`scripts/agentdb/adb_client.py`](scripts/agentdb/adb_client.py) | cynosdb API 封装（含异步状态机） |
| [`scripts/agentdb/setup.py`](scripts/agentdb/setup.py) | 探测 / 资源准备 / 清理 |
| [`scripts/agentdb/tc_agentdb.py`](scripts/agentdb/tc_agentdb.py) | 28 用例执行入口 |
| [`testcases/agentdb/`](testcases/agentdb/) | 28 个用例明细 |

### 执行

```bash
python3 scripts/agentdb/setup.py --probe                              # 零成本探测
python3 scripts/agentdb/setup.py --create                             # 创建资源
python3 scripts/agentdb/tc_agentdb.py --all                           # 全量 28 用例
python3 scripts/agentdb/setup.py --cleanup                            # 清理
```

---

## 自定义镜像：DeepSeek Harness

已把 DeepSeek Harness（DSH）打包成 AGS 可用的自定义沙箱镜像并推送到 TCR：

| 项 | 值 |
|---|---|
| 镜像 | `euson-tcr.tencentcloudcr.com/cedricbwang/test:v1` |
| digest | `sha256:e11a842a86142ee7003613c90c25e8b5d70a625a16b843ed43627371495a9d9e` |
| 基础镜像 | AGS 公共 code 沙箱 `ccr.ccs.tencentyun.com/ags-image/sandbox-code:latest` |
| DSH 版本 | `0.1.1-rc.2` |
| Node | 24.8.0（基础镜像自带 Node 20 跑不了 DSH，已在镜像内升级） |
| 端口 | `3080` Web UI / `49983` envd（AGS 探针） |
| 自定义 base URL | 支持，通过 `DSH_LLM_BASE_URL` 等环境变量配置 |

构建文件与完整说明见 **[`image/dsh/`](image/dsh/)**。

**已验证链路**：AGS 拉取镜像 → 工具 ACTIVE → 实例 RUNNING → 容器内 Web UI 200 →
**AGS 公网数据面 `https://3080-<instanceId>.ap-beijing.tencentags.com` 返回 200**。

---

## 已配置的被测资源

| 资源 | 值 | 状态 |
|---|---|---|
| AgentBucket 媒体库 | `smh3qv6cmcoscm4i`（`cedricbwang-agentbucket`，多空间） | ✅ TC-02 已通过 |
| AgentBucket 空间 | `space3ly9r9ni7fhju` | ✅ |
| AgentCFS | `cfs-45a313f3e`（AgentSandbox TURBO 型，`vpc-ovochv3a` 接入点 `cfss3endpoint-316d6f51`） | ✅ TC-04 已通过 |
| 被测镜像 | `euson-tcr.tencentcloudcr.com/cedricbwang/test:v1` | ⏸ 仓库为空 |
| 已验证镜像 | `euson-tcr.tencentcloudcr.com/sandbox/sandbox:v1` | ✅ TC-01 已通过 |
| 备用 CFS | `cfs-cunkkj23`（NFS） | ✅ 早期验证 |

### 待办

| 项 | 说明 |
|---|---|
| 推送被测镜像 | `cedricbwang/test:v1` 仓库当前 **0 个 tag**；该 namespace 为私有，还需确认 `ags-tcr-full` 角色有拉取权限。TC-01/TC-04 暂用已验证镜像 `sandbox/sandbox:v1`，镜像就绪后需复测 |

用 `scripts/tools/check_readiness.py` 可随时确认：

```bash
python3 scripts/tools/check_readiness.py        # 只检查
python3 scripts/tools/check_readiness.py --e2e  # 检查 + 端到端冒烟
```

---

## 说明

- 本仓库所有测试资源均已回收（北京 / 上海两地残留数为 0）。
- 敏感信息（AK/SK、TCR token、E2B API Key、SMH LibrarySecret）只存在于本地 `.env`，已在 `.gitignore` 中排除。
- 测试脚本使用 `call_json` 透传调用云 API，因为当前 `tencentcloud-sdk-python` 尚未发布
  `CreateDeployment` / `ScalingConfiguration` / `AgentBucketStorageSource` 等 typed model。
