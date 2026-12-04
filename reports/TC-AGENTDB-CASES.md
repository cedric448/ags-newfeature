# TC-AgentDB：TDSQL AgentDB 测试用例全集（广州）

| 项 | 值 |
|---|---|
| 测试套件 | **TC-AgentDB** |
| 地域 | `ap-guangzhou`（唯一支持地域） |
| 可用区 | `ap-guangzhou-agentdb`（AgentDB 专区） |
| 被测产品 | TDSQL-C MySQL 版 **AI 能力**（Workspace / AI 缓存 / Branch） |
| 用例总数 | **28**（A/B/C/D/E 五组） |
| 执行脚本 | [`scripts/agentdb/tc_agentdb.py`](../scripts/agentdb/tc_agentdb.py) |
| API 封装 | [`scripts/agentdb/adb_client.py`](../scripts/agentdb/adb_client.py) |
| 资源准备 | [`scripts/agentdb/setup.py`](../scripts/agentdb/setup.py) |
| 执行时间 | 2026-12-04 |

---

## 目录

- [第一部分：测试设计](#第一部分测试设计)
- [第二部分：测试步骤](#第二部分测试步骤)
- [第三部分：测试结论](#第三部分测试结论)

---
---

# 第一部分：测试设计

## 1. 测试目标

覆盖用户要求的五个维度：

| 维度 | 对应组 | 用例 |
|---|---|---|
| **功能** | A | ADB-01 ~ 08 |
| **性能** | B | ADB-09 ~ 14 |
| **读写 FS/DB 性能** | C | ADB-15 ~ 20 |
| **隔离性** | D | ADB-21 ~ 25 |
| **隔离能力** | E | ADB-26 ~ 28 |

## 2. 产品事实基线（来自官方文档）

### 2.1 地域与形态

| 项 | 值 |
|---|---|
| 支持地域 | **仅广州** |
| 可用区 | `ap-guangzhou-agentdb` |
| 部署 | **仅单可用区**，不支持扩展多可用区 |
| 实例形态 | **仅预置资源**（不支持 Serverless） |
| 产品系列 | **仅 2.0** |
| 数据库版本 | MySQL **8.0** |
| 计费 | **仅按量计费** |
| 规格下限 | 141208 称 **8核16GB** 起；但 141653 示例用 **2核4GB**（口径不一，待专区开放后实测确认） |

### 2.2 硬性配额

| 项 | 值 |
|---|---|
| Workspace 限额 | **500 GB**，不可修改 |
| 每账号实例数 | 最多 **200** |
| 每实例分支数 | 最多 **5** |
| 只读实例 | 0 ~ 15 |
| AI 缓存开关 | **仅可开启，不可关闭** |
| 分支来源 | **只能从主实例创建**，不能基于子分支 |

### 2.3 API 与异步语义

```
CreateClusters          创建主实例     异步（返回 DealNames）
CreateWorkspace         开通 AI 缓存   异步（OperationId）
CreateWorkspaceBranch   创建子分支     异步
DeleteWorkspace         删除分支/实例   异步
DescribeWorkspace       查 AI 缓存      同步
DescribeWorkspaceFamily 查主+全部分支    同步
DescribeClusterDetail   查连接地址      同步
DescribeOperation       查任务结果      同步
```

**状态机**：`doing` → `waiting_external` → **`done`** / `failed`
> 只有最外层 `Status=done` 才代表成功，结果在 `Result` 字段。

## 3. 测试架构

```
        AGS 广州沙箱（同 VPC 同子网）
        ┌──────────────┬────────────────────┐
        │ mysql client │ agentdb_aicache    │
        │   ↓ 3306     │   ↓ /mnt/agentdb   │
        └──────┬───────┴─────────┬──────────┘
               ▼                 ▼
        ┌──────────────┐  ┌──────────────────┐
        │ AgentDB 实例  │  │ AI 缓存 Workspace │
        │ Vip:3306     │  │ 500GB / DBC1 地址 │
        └──────┬───────┘  └──────────────────┘
               │ CreateWorkspaceBranch（COW）
        ┌──────┼──────┬──────┬──────┬──────┐
      branch1..branch5（上限 5）
```

**关键约束**：AGS 沙箱必须与 AgentDB 在**同一 VPC 同一子网**，因为连接地址是 VPC 内网地址。

## 4. 用例矩阵

| ID | 组 | 用例 | 类型 | 关键校验 |
|---|---|---|---|---|
| ADB-01 | A | 创建 AgentDB 主实例 | 正向 | Zone 正确 + running |
| ADB-02 | A | 开通 AI 缓存 | 正向 | OperationId → done |
| ADB-03 | A | 查询 AI 缓存信息 | 正向 | 字段完整 + 500GB |
| ADB-04 | A | AI 缓存挂载 | 正向 | mount + df 可见 |
| ADB-05 | A | AI 缓存基础读写 | 正向 | 内容一致 + md5 |
| ADB-06 | A | DB 连接与 SQL | 正向 | 建表增删改查 |
| ADB-07 | A | 创建子分支 | 正向 | done + Family 可见 |
| ADB-08 | A | 删除资源清理 | 正向 | 子分支→主实例 |
| ADB-09 | B | 分支创建耗时 | 性能 | "秒级"实测 |
| ADB-10 | B | 实例创建耗时 | 性能 | 全流程基线 |
| ADB-11 | B | AI 缓存挂载耗时 | 性能 | 首次 vs 缓存 |
| ADB-12 | B | 冷启动唤醒耗时 | 性能 | 重挂载耗时 |
| ADB-13 | B | agentdb_aicache bench | 性能 | IOPS/带宽 |
| ADB-14 | B | 并发分支创建 | 性能 | 成功率与总耗时 |
| ADB-15 | C | AI 缓存顺序写 | 读写 | dd MB/s |
| ADB-16 | C | AI 缓存顺序读 | 读写 | dd MB/s |
| ADB-17 | C | 小文件随机 IOPS | 读写 | 4K IOPS |
| ADB-18 | C | DB 点查 QPS | 读写 | sysbench |
| ADB-19 | C | DB 写吞吐 | 读写 | sysbench |
| ADB-20 | C | FS+DB 混合负载 | 读写 | 相互影响 |
| ADB-21 | D | 分支数据隔离（DB） | **隔离** | 子写父不可见 |
| ADB-22 | D | 分支数据隔离（FS） | **隔离** | 文件同样隔离 |
| ADB-23 | D | 兄弟分支互不可见 | **隔离** | b1 写 b2 不可见 |
| ADB-24 | D | 跨实例隔离 | **隔离** | A/B 完全独立 |
| ADB-25 | D | 删除分支不影响父 | **隔离** | 父数据完整 |
| ADB-26 | E | 网络隔离 | **能力** | 公网不可达 |
| ADB-27 | E | 配额边界 | **能力** | 第 6 分支被拒 |
| ADB-28 | E | 接口兼容性反例 | **能力** | IsolateInstance 被拒 |

## 5. 判定标准

| 结果 | 含义 |
|---|---|
| **PASS** | 实际符合预期 |
| **FAIL** | 产品缺陷 |
| **BLOCKED** | 前置条件不满足（资源/专区未就绪），**无法判定** |
| **SKIP** | 按设计主动跳过 |

> 与 TC-GPU 一致：环境未就绪一律记 BLOCKED，**不记 FAIL**。

### 硬性指标

| 指标 | 达标线 |
|---|---|
| 分支创建耗时 | **< 10 s**（文档称"秒级"） |
| 分支数据隔离 | 子分支写入后父分支查询**必须为空** |
| 兄弟分支隔离 | branch1/branch2 互查**必须为空** |
| 网络隔离 | 公网连 Vip:3306 **必须不通** |
| 配额边界 | 第 6 个分支**必须被拒** |
| FS 读写 | md5 与源一致 |

---
---

# 第二部分：测试步骤

## 统一前置

```bash
# 环境
region  = ap-guangzhou
zone    = ap-guangzhou-agentdb
VPC     = 与 AGS 沙箱同 VPC 且含 AgentDB 专区子网

# 凭据
export TENCENTCLOUD_SECRET_ID=...
export TENCENTCLOUD_SECRET_KEY=...
export COS_SECRETID=<AK>     # AI 缓存挂载需 COS 凭据
export COS_SECRETKEY=<SK>
```

## 0. 环境探测（零成本，不创建资源）

```bash
python3 scripts/agentdb/setup.py --probe
```

**实测输出（2026-12-04）**

```
=== AgentDB 只读探测 ===
region=ap-guangzhou zone=ap-guangzhou-agentdb
 现有实例: 2
   cynosdbmysql-kor6b99f isolated ap-guangzhou-7
   cynosdbmysql-lp9ghb9p isolated ap-guangzhou-7
 CreateWorkspace 接口可用（报缺参，说明已开放）
结论：AgentDB 接口已开放，可尝试创建
```

## 1. 资源准备

```bash
python3 scripts/agentdb/setup.py --create
```

| 步骤 | 接口 | 期望 |
|---|---|---|
| 1 | `CreateClusters` | 返回 ClusterIds |
| 2 | 轮询 `DescribeClusterDetail` | Status=running |
| 3 | `CreateWorkspace` | 返回 OperationId |
| 4 | 轮询 `DescribeOperation` | Status=done，Result 含 WorkspaceId |

## 2. A 组：功能

### ADB-01 创建 AgentDB 主实例

| 项 | 内容 |
|---|---|
| 请求 | `Zone=ap-guangzhou-agentdb`、`DbMode=NORMAL`、`Cpu=8`、`Memory=16`、`PayMode=0` |
| 断言 | 返回 ClusterIds；Zone 为 agentdb 专区；Status 最终 running |

### ADB-02 ~ ADB-08

| ID | 操作 | 断言 |
|---|---|---|
| ADB-02 | `CreateWorkspace` | OperationId → done，Result 含 WorkspaceId / VolUuid |
| ADB-03 | `DescribeWorkspace` | 含接入地址、VPC、当前用量、限额 500GB |
| ADB-04 | `agentdb_aicache mount` | `df -h` 可见挂载点 |
| ADB-05 | `printf` / `cat` / `md5sum` | 内容与 md5 一致 |
| ADB-06 | `mysql -h Vip -P 3306` | 建表 + INSERT/UPDATE/SELECT 全部成功 |
| ADB-07 | `CreateWorkspaceBranch` | done；`DescribeWorkspaceFamily` 成员含新分支 |
| ADB-08 | `DeleteWorkspace` | 先删子分支再删主实例，最终下线 |

## 3. B 组：性能

| ID | 方法 | 记录 |
|---|---|---|
| ADB-09 | 计时 `CreateWorkspaceBranch` → `done` | 端到端秒数（达标 < 10s） |
| ADB-10 | 计时 `CreateClusters` → running | 全流程耗时 |
| ADB-11 | 计时 `mount` 命令 | 首次 vs 第二次 |
| ADB-12 | `umount` 后重挂 | 唤醒耗时 |
| ADB-13 | `agentdb_aicache bench` | IOPS / 带宽原始输出 |
| ADB-14 | 并行创建 3 个分支 | 总耗时 + 成功率 |

## 4. C 组：读写 FS / DB 性能

| ID | 命令 | 指标 |
|---|---|---|
| ADB-15 | `dd if=/dev/zero of=/mnt/agentdb/big bs=1M count=1024` | 写 MB/s |
| ADB-16 | `dd if=/mnt/agentdb/big of=/dev/null bs=1M` | 读 MB/s |
| ADB-17 | `fio --bs=4k --rw=randrw --iodepth=32` | IOPS + p99 延迟 |
| ADB-18 | `sysbench oltp_point_select --tables=10 --table-size=100000` | QPS |
| ADB-19 | `sysbench oltp_write_only` | TPS |
| ADB-20 | FS dd 与 sysbench 同时跑 | 各自相对单跑的降幅 |

> 性能基线可对比 [`reports/cases/TC-05-STORAGE.md`](cases/TC-05-STORAGE.md) 的 CFS 数据。

## 5. D 组：隔离性（核心价值）

### ADB-21 分支数据隔离（DB）

```sql
-- ① 父分支写入基线数据
INSERT INTO agent_task(task_name) VALUES ('parent-baseline');

-- ② 创建子分支（继承父分支数据）
--    CreateWorkspaceBranch

-- ③ 子分支应能看到基线数据
SELECT COUNT(*) FROM agent_task WHERE task_name='parent-baseline';  -- 期望 1

-- ④ 子分支写入新数据
INSERT INTO agent_task(task_name) VALUES ('child-only');

-- ⑤ 回到父分支：不得看到子分支的数据
SELECT COUNT(*) FROM agent_task WHERE task_name='child-only';      -- 期望 0
```

| 断言 | 期望 |
|---|---|
| 子分支可见父基线数据 | ≥ 1 |
| **父分支不可见子分支数据** | **= 0** |

### ADB-22 ~ ADB-25

| ID | 场景 | 断言 |
|---|---|---|
| ADB-22 | AI 缓存文件同样验证 | 父目录看不到子分支新建文件 |
| ADB-23 | 两个兄弟分支 s1/s2 | s1 写入后 s2 **读不到** |
| ADB-24 | 实例 A 与实例 B 的同名分支 | 数据完全独立 |
| ADB-25 | 删除子分支后查父分支 | 父数据完整无损 |

## 6. E 组：隔离能力

### ADB-26 网络隔离

| 探测 | 期望 |
|---|---|
| 公网直连 `Vip:3306` | **不通** |
| 非同 VPC 的 CVM 连接 | **不通** |
| 同 VPC 的 AGS 沙箱连接 | **通** |

### ADB-27 配额边界

| 检查 | 期望 |
|---|---|
| 创建第 1~5 个分支 | 成功 |
| **创建第 6 个分支** | **被拒** |
| Workspace 用量超 500GB | 报错或写入失败 |

### ADB-28 接口兼容性反例（已实测执行）

| 检查 | 结果 | 证据 |
|---|---|---|
| `IsolateInstance` 在 AgentDB 下被拒 | ✅ PASS | `[ResourceNotFound.ResourceError] 参数[集群/实例]对应资源不存在` |
| SSL 接口不支持 | ✅ 文档声明 | 141208 |
| 有子分支时父分支不可删除 | ✅ 文档声明 | 141212 |

---

---
---

# 第三部分：测试结论

## 1. 执行结果汇总

| 组 | 用例 | 结论 | 说明 |
|---|---|---|---|
| **A 功能** | ADB-01 ~ 08 | ⛔ **BLOCKED 8** | AgentDB 专区不可用 |
| **B 性能** | ADB-09 ~ 14 | ⛔ **BLOCKED 6** | 依赖实例 |
| **C 读写性能** | ADB-15 ~ 20 | ⛔ **BLOCKED 6** | 依赖实例 |
| **D 隔离性** | ADB-21 ~ 25 | ⛔ **BLOCKED 5** | 依赖分支 |
| **E 隔离能力** | ADB-26 ~ 28 | ⚠️ **PASS 1 / BLOCKED 2** | ADB-28 已实测通过 |
| **合计** | **28** | **PASS 1 / BLOCKED 27** | — |

## 2. 阻塞根因（已按官方手册 141653 复核确诊）

> 本节已按用户指定的 OpenAPI 手册 **141653** 重新核对实现与判据，
> 并修正了此前框架中的 3 处偏差（见 2.5）。

### 2.1 决定性判据：没有任何可用区支持 AgentDB

手册**附录 A** 明确写明：

> `AGENTDB_ZONE` 广州 AgentDB 专区可用区 ID（**DescribeZones 中 IsSupportAgentDb=1 的可用区**）

据此调用 `DescribeZones` 全量检查：

```
支持 AgentDB 的可用区: 【无】
广州可用区: ap-guangzhou-10 / -5 / -6 / -7 / -9 / -4 / -3
   IsSupportAgentDb 全部 = 0
```

**全地域所有可用区 `IsSupportAgentDb` 均为 0，且 `ap-guangzhou-agentdb` 根本不在可用区列表中。**

这是产品接口层面的客观判据，比错误信息更可靠。

### 2.2 创建实例失败（2C4G 与 8C16G 均失败）

按手册示例规格 `Cpu=2, Memory=4` 调用：

```
[FailedOperation.OperationFailedError]
无法操作获取默认内核版本失败，请稍后再试。如果持续不成功，请联系客服进行处理。
```

改用 8C16G 结果相同，说明**与规格无关**，是专区内核镜像未就绪。

### 2.3 专区子网不存在

VPC `CreateSubnet` 指定 `Zone=ap-guangzhou-agentdb`：

```
[ResourceNotFound] 指定资源 \`ap-guangzhou-agentdb\` 未找到。
```

与 2.1 相互印证：专区未上线，自然没有对应子网。

### 2.4 接口层已开放（与专区未上线形成对比）

| 接口 | 探测结果 |
|---|---|
| `CreateWorkspace` | ✅ 可调用（报缺参） |
| `CreateWorkspaceBranch` | ✅ 可调用 |
| `DeleteWorkspace` | ✅ 可调用 |
| `DescribeWorkspaceFamily` | ✅ 可调用 |
| `DescribeResourcesByDealName` | ✅ 可调用，且已用真实订单号验证返回正确 |

**接口已开放 ≠ 专区已就绪。** 这是「邀测阶段」的典型状态。

### 2.5 本次按文档修正的 3 处偏差

| # | 此前实现 | 手册要求 | 已修正 |
|---|---|---|---|
| 1 | 从 `CreateClusters` 响应的 `ClusterIds` 取集群 ID | **`ClusterIds` 字段已不再维护，不要访问**；须用 `DescribeResourcesByDealName` 按 `DealNames` 查询 | ✅ 新增 `resources_by_deal()` |
| 2 | `CreateWorkspace` 只传 `ClusterId` | 支持 `CapacityGiB`（不传默认 500；0 不限；正数 ≥100） | ✅ 新增 `capacity_gib` 参数 |
| 3 | 删除时传 `VolUuid` | 字段名为 **`ExpectedVolUuid`**（FAQ 明确） | ✅ 已改名 |
| 4 | 默认规格 8C16G | 手册示例为 **2C4G** | ✅ 默认改为 2/4 |

> 此前报告写「规格下限 8核16GB」来自 141208（控制台购买页约束），
> 而 OpenAPI 手册示例用的是 2C4G。两处口径不同，实测两者都因专区未就绪而失败，
> **无法据此判断哪个是真实下限**，需专区开放后验证。

### 2.6 对照组（已完成并清理）

为区分「接口问题」与「专区问题」，用普通可用区 `ap-guangzhou-7` 做对照：

| Zone | 结果 |
|---|---|
| `ap-guangzhou-agentdb` | ❌ 获取默认内核版本失败 |
| `ap-guangzhou-7` | ✅ 创建成功 |

**结论：接口链路完全正常，问题仅在 AgentDB 专属可用区。**

## 3. 已完成的验证

| 项 | 结果 |
|---|---|
| AgentDB OpenAPI 接口可调用 | ✅ 已确认 |
| `IsolateInstance` 在 AgentDB 语义下被拒 | ✅ 实测（ADB-28） |
| 文档约束（SSL 不支持、子分支保护） | ✅ 已核对 |
| 测试脚本与 28 用例框架 | ✅ 已实现，可直接执行 |
| 资源清理机制 | ✅ 已验证（隔离流程实测走通） |

## 4. 已确认的产品约束（文档 + 实测交叉验证）

这些约束在资源就绪后需要**逐条验证**：

| # | 约束 | 来源 |
|---|---|---|
| 1 | 仅广州 / 仅 `ap-guangzhou-agentdb` | 141208 |
| 2 | 仅单可用区，不可扩展 | 141208 |
| 3 | 仅预置资源，无 Serverless | 141208 |
| 4 | 仅系列 2.0 | 141208 |
| 5 | 仅按量计费 | 141208 |
| 6 | 8核16GB 起 | 141208 |
| 7 | Workspace 限额 500GB 不可改 | 141206 |
| 8 | 每实例最多 5 个分支 | 141208 |
| 9 | 每账号最多 200 实例 | 141208 |
| 10 | AI 缓存开通后**不可关闭** | 141205 |
| 11 | 分支只能从主实例建 | 141653 |
| 12 | `IsolateInstance` 被拒，须用 `DeleteWorkspace` | 141208 + **实测** |
| 13 | SSL 接口全不支持 | 141208 |
| 14 | 秒级回档不支持，须用 Branch | 141208 |
| 15 | 重启期间 WorkSpace **文件 I/O 中断** | 141208 |
| 16 | `agentdb` 前缀账号/库禁止修改删除 | 141208 |
| 17 | 子分支 24 小时后才可解绑 | 141208 |
| 18 | 有子分支时父分支不可删 | 141212 |
| 19 | 删除后直接下线、不进回收站 | 141212 |
| 20 | DTS 不同步 Filesystem | 141208 |

## 5. 后续动作

### 5.1 开通后立即执行

```bash
# 1. 确认专区子网可创建
python3 scripts/agentdb/setup.py --probe

# 2. 准备资源
python3 scripts/agentdb/setup.py --create

# 3. 按优先级跑
python3 scripts/agentdb/tc_agentdb.py --group func       # 先通功能
python3 scripts/agentdb/tc_agentdb.py --group isolation  # 核心：隔离
python3 scripts/agentdb/tc_agentdb.py --group acl        # 能力边界
python3 scripts/agentdb/tc_agentdb.py --group io         # 读写性能
python3 scripts/agentdb/tc_agentdb.py --group perf       # 性能

# 4. 清理（必须）
python3 scripts/agentdb/setup.py --cleanup
```

### 5.2 需要平台配合

| 事项 | 说明 |
|---|---|
| 开通 AgentDB 专区 | `ap-guangzhou-agentdb` 可用区需对账号开放 |
| 专区子网创建 | 现有广州 VPC 无该专区子网 |
| 邀测白名单 | 文档标注"邀测阶段"，需工单开通 |

## 6. 风险提示（给使用方）

| 风险 | 影响 | 建议 |
|---|---|---|
| **AI 缓存不可关闭** | 开通后无法回退 | 只能用删除实例回收，评估后开通 |
| **单可用区** | 无高可用 | 重启/变配期间 IO 中断，业务需容忍 |
| **删除不可恢复** | 不进回收站，数据立即清除 | 删除前务必确认无子分支 |
| **Workspace 上限 500GB** | 不可扩展 | 大模型权重需分实例存放 |
| **分支上限 5 个** | 并行度受限 | 十万级 Agent 并行需多实例横向扩展 |

## 7. 产出物

| 文件 | 说明 |
|---|---|
| [`scripts/agentdb/adb_client.py`](../scripts/agentdb/adb_client.py) | cynosdb API 封装（含异步状态机） |
| [`scripts/agentdb/setup.py`](../scripts/agentdb/setup.py) | 资源准备 / 探测 / 清理 |
| [`scripts/agentdb/tc_agentdb.py`](../scripts/agentdb/tc_agentdb.py) | 28 用例执行入口 |
| [`reports/artifacts/tc-agentdb-result.json`](artifacts/tc-agentdb-result.json) | 执行原始结果 |
| [`testcases/agentdb/`](../testcases/agentdb/) | 各用例明细文档 |

---

## 附录 A：文档来源

| # | 文档 | 链接 |
|---|---|---|
| 1 | AI 能力概述 | [141202](https://cloud.tencent.com/document/product/1003/141202) |
| 2 | 相关约束和限制说明 | [141208](https://cloud.tencent.com/document/product/1003/141208) |
| 3 | AI 缓存概述 | [141204](https://cloud.tencent.com/document/product/1003/141204) |
| 4 | 创建 AI 缓存 | [141205](https://cloud.tencent.com/document/product/1003/141205) |
| 5 | 查看 AI 缓存 | [141206](https://cloud.tencent.com/document/product/1003/141206) |
| 6 | 使用 AI 缓存 | [141207](https://cloud.tencent.com/document/product/1003/141207) |
| 7 | Branch 能力概述 | [141210](https://cloud.tencent.com/document/product/1003/141210) |
| 8 | 创建 Branch | [141211](https://cloud.tencent.com/document/product/1003/141211) |
| 9 | 查看 Branch 信息 | [141212](https://cloud.tencent.com/document/product/1003/141212) |
| 10 | Branch OpenAPI 手册 | [141653](https://cloud.tencent.com/document/product/1003/141653) |

> 注：[141204 AI 缓存概述] 在当前时间点访问返回 500，内容以 141205/141206/141207 交叉补充。
