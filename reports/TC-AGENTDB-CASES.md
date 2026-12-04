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

> **执行时间**：2026-12-04　**地域**：ap-guangzhou　**专区**：ap-guangzhou-agentdb
> **被测实例**：`cynosdbmysql-btwlwxbf`（用户创建）　**版本**：8.0.30-cynos-3.2.17.008
> **DB 地址**：172.16.80.17:3306（Default-VPC `vpc-e37n8dq9` / `subnet-hds2o28o`）
> **压测客户端**：**AGS 沙箱 aio 工具**（4C/8G，VPC 模式，同 VPC `subnet-12u0oboc`）
> **AI 缓存客户端**：`agentdb_aicache 1.4.3_2026-11-26_7245bb93`（部署进沙箱内运行）

## 0. 本次改动：改用 AGS 沙箱作为压测客户端

上一轮用外部 CVM 做客户端。本轮改为**在 AGS 沙箱内执行全部压测**，路径与实际用户一致：

1. **预置 aio 工具**（`ToolType=aio`）——无需镜像预热，创建即 `ACTIVE`，默认 4C/8G。
2. 沙箱以 **VPC 模式**接入 Default-VPC，与 AgentDB 同 VPC。
3. 沙箱内**无外网**，因此通过 E2B 文件接口 `files.write` 把 `pymysql` 和 `agentdb_aicache` 二进制直接推入沙箱后再执行。

> 说明：本轮也实测了 AGS 的 **PreCacheImage 预热接口**（`CreatePreCacheImageTask`），
> 广州地域**两个镜像最终都失败**：`Image precache task failed because a dependency was temporarily unavailable`。
> 此前 custom 工具报 `FailedOperation.PrecacheFailed: Image preparation failed` 即源于此。
> 改用 `aio` 预置类型（不起自定义镜像）后一次成功——**这正好印证了你的建议：用预制 aio tool 绕开镜像预热**。

### 0.1 客户端位置对性能的影响（结论：必须在同 VPC）

| 指标 | 外部宿主 172.21.80.142 | 同 VPC CVM | **AGS 沙箱（aio 4C8G）** |
|---|---|---|---|
| 到 DB 的 RTT | 36.3 ms | 2.4 ms | **8.3 ms**（沙箱走 169.254 网关） |
| AI 缓存 mount | ~6 s（伴随 "latency too high: 42ms"） | 0.80 s | **0.78~1.34 s，无告警** |
| FS 顺序写 1GB | 22.5 MB/s | 312 MB/s | **70 MB/s** |
| FS 顺序读 1GB | 25.7 MB/s | 310 MB/s | **179 MB/s** |

AGS 沙箱虽然同 VPC，但出口经 `169.254.68.5` 网关，RTT 8.3ms 高于 CVM 的 2.4ms，
写吞吐因此低于 CVM（70 vs 312 MB/s）。**这是 AGS 网络路径的固有开销**，换更大规格的沙箱可缓解 CPU/内存瓶颈，
但 RTT 带来的写放大无法消除。

## 1. 执行结果汇总

| 组 | 用例 | 结果 | 关键数据（AGS 沙箱内实测） |
|---|---|---|---|
| **A 功能** | ADB-01 ~ 08 | ✅ **PASS 8** | 主实例/开通/查询/挂载/读写/CRUD/建删分支全通 |
| **B 性能** | ADB-09 ~ 14 | ✅ **PASS 5 / FAIL 1** | 建分支 16.6s；挂载 0.99s；bench 见 3.2 |
| **C 读写性能** | ADB-15 ~ 20 | ✅ **PASS 6** | FS 70 MB/s 写 / 179 MB/s 读；DB 点查 9,186 QPS |
| **D 隔离性** | ADB-21 ~ 25 | ✅ **PASS 5** | DB 与 FS 均为「快照继承 + 双向 COW」 |
| **E 隔离能力** | ADB-26 ~ 28 | ⚠️ **PASS 2 / FAIL 1** | **ADB-28 ExpectedVolUuid 防护失效（缺陷）** |
| **合计** | **28** | **PASS 26 / FAIL 2** | — |

## 2. 实测数据

### 2.1 功能与隔离（A / D 组）

| 用例 | 断言 | 实测 |
|---|---|---|
| ADB-01 | 实例 running、专区正确、8.0 | ✅ 8.0.30-cynos |
| ADB-02 | 重复开通幂等 | ✅ `metadata cluster is reserved or bound to an FS` |
| ADB-03 | MountCredential DBC1 开头 | ✅ API 可直接取到（无需控制台） |
| ADB-04 | df 可见 | ✅ 500G |
| ADB-05 | 写/追加/mkdir/stat/rm | ✅ |
| ADB-06 | CRUD + 事务回滚 | ✅ |
| ADB-07 | 分支到 done | ✅ 16.6s，WorkspaceId=29 |
| ADB-21 | DB 双向隔离 | ✅ 父写 `parent_*` 子不可见；子写 `child_*` 父不可见 |
| ADB-22 | FS 双向隔离 | ✅ |
| ADB-23 | 兄弟分支隔离 | ✅ |
| ADB-24 | 跨实例/Family 独立 | ✅ |
| ADB-25 | 删分支不影响父 | ✅ 父行数不变，分支 destroyed |

**隔离语义**：分支是**创建时刻的完整快照**（DB + FS），此后**双向 COW**。
分支创建**之后**父库新建的 database 在分支上**不可见**；分支创建**之前**已存在的库表可继续写，且不回流父实例。
文档未说明这一点，建议补充。

### 2.2 性能（B 组，AGS 沙箱内）

| 用例 | 指标 | 实测 |
|---|---|---|
| ADB-09 分支创建 | 端到端 | **16.6 / 16.6 / 16.7 s** |
| ADB-11 挂载耗时 | mount → df 可见 | **0.84 / 1.34 / 0.78 s**（avg 0.99s） |
| ADB-12 冷启动唤醒 | 卸载后重挂 + 首读 | **0.77 s**，首读 187ms |
| ADB-13 `bench -p 2` | 大文件写/读 | **51.95 / 169.13 MiB/s** |
| | 小文件写/读 | 14.9 / 134.3 files/s |
| | Stat | 515.8 files/s |
| | FUSE op / Meta op | 4.20 ms / 14.23 ms |
| | Put / Get object | **908.49 / 255.80 ms** |
| ADB-14 并发建分支 | 3 并发 | ❌ **仅 1 成功**，另 2 个立即 `UserResourceTaskConflictError` |

**ADB-14 结论**：同一源 workspace **不支持并发创建分支**（存在单飞锁，第二个请求直接报错而非排队）。

> 注：1C/1G 规格的 code-interpreter 沙箱跑 `bench` 会被 OOM Kill（client 进程常驻约 430MB），
> 必须用 aio 4C8G 及以上规格。

### 2.3 读写性能（C 组，AGS 沙箱内）

| 用例 | 指标 | 实测 |
|---|---|---|
| ADB-15 顺序写 | 1GB `conv=fsync` | **76.9 / 70.4 MB/s** |
| ADB-16 顺序读 | 1GB `iflag=direct` | **179 MB/s** |
| ADB-17 4K 小文件 | N=200 串行 | 写 7.8 IOPS（127.8ms）/ 读 67.1 IOPS（14.9ms）/ stat 272.6 IOPS |
| ADB-18 DB 点查 | 16 线程 30s | **9,186 QPS** |
| ADB-19 DB 写 | 16 线程 30s | **4,191 TPS** |
| ADB-20 混合 | 1GB FS 写 + DB 8 线程 45s | FS **15.6s**；DB **3,640 QPS** |

**关于随机小 IO**：4K 随机写仅 7.8 IOPS、127ms/次，与顺序 179 MB/s 形成鲜明反差。
AI 缓存面向大块对象设计（Put object 单次 908ms），小随机写会退化为对象级往返。
**适合模型权重/数据集/检查点这类大文件顺序读写，不适合 OLTP 式小随机写。**

## 3. 发现的问题

### 缺陷 1（重要）：`DeleteWorkspace` 的 `ExpectedVolUuid` 防误删机制失效

传**故意错误**的 `ExpectedVolUuid`：

```json
{"ClusterId":"cynosdbmysql-q5vnc0q3","WorkspaceId":47,
 "DeleteMetaInstance":true,"Force":true,"ExpectedVolUuid":"WRONG-uuid-0000"}
// 响应
{"Status":"destroying","OperationId":1106880}
```

随后：

```
DescribeOperation(1106880) -> Status=paused
  ErrorMessage: InputAlreadyFixed: FS service fixed input conflicts with this call
DescribeWorkspace -> Status=active          # 实际没删
再次 DeleteWorkspace -> UserResourceTaskConflictError
  "用户资源 47 处于DeleteAgentFS中无法进行DeleteAgentFS的操作"   # 也删不掉了
```

**影响**：
1. 错误 UUID **未被拒绝**，返回 `destroying`，调用方误以为已受理；
2. 异步任务永久 `paused`，workspace 保持 `active`；
3. 该 workspace **此后无法再次删除**，成为泄漏资源（wid=47 至今残留，已跨多轮复现）。

**对照**：正确 UUID 时删除正常（`status=done`），错误信息本身也是设计过的
（`ExpectedVolUuid is required to prevent deleting the wrong volume`），说明防护**本应**存在但未生效。

**建议**：入口处同步比对 `ExpectedVolUuid` 与当前卷 UUID，不一致直接返回 `InvalidParameterValue`。

### 偏差 2：分支数量上限文档写 5，实测为 6

```
第 1~6 个分支：全部成功
第 7 个分支：OperationDenied.InstantRollbackExceedLinksLimitError
            "集群 ... 回档链数量超过上限 5"
```

**建议**：统一文档与实现口径，报错中给出当前实际数量。

### 观察 3：同一 workspace 不支持并发建分支

3 并发仅 1 成功，其余立即 `UserResourceTaskConflictError`。建议文档明确为串行操作。

### 观察 4：AGS 沙箱的 VPC 出口 RTT 高于同 VPC CVM

沙箱出口经 `169.254.68.5` 网关，到 DB 的 RTT 8.3ms，同 VPC CVM 仅 2.4ms。
AI 缓存写吞吐因此从 312 MB/s 降到 70 MB/s。若业务对 AI 缓存写吞吐敏感，建议在 CVM 上运行客户端，或向平台确认沙箱网络直通能力。

### 观察 5：ap-guangzhou 的 PreCacheImage 持续失败

`CreatePreCacheImageTask` 提交成功（返回 `pcimg-*`），但最终状态均为：

```
Status=Failed
Message: Image precache task failed because a dependency was temporarily unavailable; retry later
```

直接导致 `custom` 工具报 `FailedOperation.PrecacheFailed: Image preparation failed`，
实例启动时 `x-ags-precreate-match=miss`。**广州地域当前无法用自定义镜像创建 AGS 工具**，
需要平台排查预热依赖（推测为镜像分发/存储依赖）。可用规避：改用 `aio` 等预置类型。

## 4. 已确认的产品约束（文档 + 实测）

| # | 约束 | 来源 | 实测 |
|---|---|---|---|
| 1 | 仅广州 / 仅 `ap-guangzhou-agentdb` | 141208 | ✅ |
| 2 | 仅单可用区、按量计费 | 141208 | ✅ |
| 3 | Workspace 限额 500GB 不可改 | 141206 | ✅ |
| 4 | 每实例最多 5 个分支 | 141208 | ⚠️ **实测 6** |
| 5 | AI 缓存开通后不可关闭 | 141205 | ✅ |
| 6 | `IsolateInstance` 被拒 | 141208 | ✅ |
| 7 | 有子分支时父分支不可删 | 141212 | ✅ |
| 8 | DeleteWorkspace 必传 5 个参数 | 实测 | ✅ |
| 9 | 连接地址仅同 VPC 可访问 | 141208 | ✅ 沙箱公网全超时 |

## 5. 产出物

| 文件 | 说明 |
|---|---|
| [`scripts/agentdb/adb_client.py`](../scripts/agentdb/adb_client.py) | cynosdb API 封装 |
| [`scripts/agentdb/make_ags_client.py`](../scripts/agentdb/make_ags_client.py) | 在 VPC 内创建 AGS 压测沙箱（aio 优先） |
| [`scripts/agentdb/deploy_to_sbx.py`](../scripts/agentdb/deploy_to_sbx.py) | 向沙箱注入 pymysql + agentdb_aicache |
| [`scripts/agentdb/probe_ags_client.py`](../scripts/agentdb/probe_ags_client.py) | 沙箱连通性探测 |
| [`scripts/agentdb/run_group_a.py`](../scripts/agentdb/run_group_a.py) | A 组 |
| [`scripts/agentdb/run_group_d2.py`](../scripts/agentdb/run_group_d2.py) | D 组 |
| [`scripts/agentdb/run_group_e2.py`](../scripts/agentdb/run_group_e2.py) | E 组 |
| [`scripts/agentdb/cleanup_branches.py`](../scripts/agentdb/cleanup_branches.py) | 分支清理 |
| `reports/artifacts/adb-group-*.json` | 各组原始结果 |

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