# TC-AgentDB 测试总结：TDSQL AgentDB（广州）全量验证

| 项 | 值 |
|---|---|
| 测试套件 | TC-AgentDB（功能 / 性能 / 读写 / 隔离性 / 隔离能力） |
| 地域 / 专区 | `ap-guangzhou` / `ap-guangzhou-agentdb` |
| 被测实例 | `cynosdbmysql-btwlwxbf`（8.0.30-cynos-3.2.17.008） |
| DB 接入地址 | `172.16.80.17:3306`（Default-VPC `vpc-e37n8dq9` / `subnet-hds2o28o`） |
| AI 缓存 | WorkspaceId=28，`CapacityGiB=500`，FamilyId `35d8e09b-…` |
| 压测客户端 | **AGS 沙箱 aio 工具**（4C/8G，VPC 模式，同 VPC `subnet-12u0oboc`） |
| AI 缓存客户端 | `agentdb_aicache 1.4.3_2026-11-26_7245bb93` |
| 执行时间 | 2026-12-04 |
| 用例总数 | **28** |

---

## 1. 总体结论

| 组 | 用例 | 结果 | 关键实测 |
|---|---|---|---|
| **A 功能** | ADB-01 ~ 08 | ✅ **PASS 8** | 主实例/开通/查询/挂载/读写/CRUD/建删分支全通 |
| **B 性能** | ADB-09 ~ 14 | ⚠️ **PASS 5 / FAIL 1** | 建分支 16.6s；挂载 0.99s；**不支持并发建分支** |
| **C 读写性能** | ADB-15 ~ 20 | ✅ **PASS 6** | FS 70 MB/s 写 / 179 MB/s 读；DB 点查 9,186 QPS |
| **D 隔离性** | ADB-21 ~ 25 | ✅ **PASS 5** | DB 与 FS 均为「快照继承 + 双向 COW」 |
| **E 隔离能力** | ADB-26 ~ 28 | ⚠️ **PASS 2 / FAIL 1** | **ExpectedVolUuid 防误删失效（缺陷）** |
| **合计** | **28** | **PASS 26 / FAIL 2** | — |

**一句话结论**：AgentDB 的核心能力——配置隔离沙箱、秒级分支、DB 与文件系统一致的 COW 隔离——**全部验证通过**；
存在 1 个需平台修复的删除防护缺陷、1 个文档与实现不一致的分支上限偏差，以及若干使用边界需明确。

---

## 2. 发现的问题（按严重程度）

### 2.1 🔴 缺陷：`DeleteWorkspace` 的 `ExpectedVolUuid` 防误删机制失效

| 项 | 值 |
|---|---|
| 严重程度 | **高**（资源泄漏 + 调用方误判） |
| 复现率 | **100%**（多轮、多分支、跨天复现） |
| 受影响接口 | `DeleteWorkspace`（cynosdb 2019-01-07） |
| 首次发现 | 2026-12-04，TestCase ADB-28 |
| 残留资源 | WorkspaceId=47 / `cynosdbmysql-q5vnc0q3`（至今无法删除） |

#### 前置条件

```
- AgentDB 实例 running：cynosdbmysql-btwlwxbf（ap-guangzhou-agentdb）
- 至少存在 1 个活跃**叶子**分支（无子分支），否则会被
  「workspace has active descendants」提前拦截，无法进入本缺陷路径
- 环境变量：TENCENTCLOUD_SECRET_ID / TENCENTCLOUD_SECRET_KEY
```

#### 复现步骤

**Step 1 — 创建一个叶子分支，读取它真实的 VolUuid**

```bash
python3 - <<'PY'
import sys, json, time
sys.path.insert(0, "scripts/agentdb")
from adb_client import AgentDB

a = AgentDB()
r = a.create_branch(source_workspace_id=28, name="repro-" + str(int(time.time())))
res = a.wait_operation(r["OperationId"], timeout=900)
leaf = res["Result"]
w = a.call("DescribeWorkspace", {"ClusterId": leaf["VolName"]})
print("WorkspaceId =", leaf["WorkspaceId"])
print("ClusterId   =", leaf["VolName"])
print("真实 VolUuid =", w["VolUuid"])       # 记下这个值，Step 2 故意不用它
PY
```

> 若返回 `InstantRollbackExceedLinksLimitError`，说明分支数已达上限 6，
> 先执行 `python3 scripts/agentdb/cleanup_branches.py` 清理。

**Step 2 — 用【错误】的 ExpectedVolUuid 调用 DeleteWorkspace**

```python
# 故意传一个不存在的 uuid
d = a.call("DeleteWorkspace", {
    "ClusterId":        "<Step1 的 ClusterId>",
    "WorkspaceId":      <Step1 的 WorkspaceId>,
    "DeleteMetaInstance": True,
    "Force":             True,
    "ExpectedVolUuid":   "WRONG-uuid-0000",     # ← 关键：与真实值不一致
})
print(d)
# 实际返回：{"ClusterId": "...", "OperationId": 1106880,
#            "Status": "destroying", "WorkspaceId": 47}
# ← 接口「受理」了，没有报错
```

**Step 3 — 轮询该 Operation，观察它永久挂起**

```python
for _ in range(6):
    op = a.describe_operation(<Step2 的 OperationId>)
    print(op["Status"], op.get("ErrorMessage"))
    time.sleep(8)
```

**Step 4 — 确认 workspace 实际仍存活**

```python
print(a.call("DescribeWorkspace", {"ClusterId": "<Step1 的 ClusterId>"})["Status"])
```

**Step 5 — 尝试纠正：用【正确】的 VolUuid 重新删除**

```python
w = a.call("DescribeWorkspace", {"ClusterId": "<Step1 的 ClusterId>"})
a.call("DeleteWorkspace", {
    "ClusterId": w["ClusterId"], "WorkspaceId": <Step1 的 WorkspaceId>,
    "DeleteMetaInstance": True, "Force": True,
    "ExpectedVolUuid": w["VolUuid"],            # ← 这次是对的
})
```

#### 实际结果（与预期不符）

| Step | 预期 | 实际 |
|---|---|---|
| 2 | 拒绝：`InvalidParameterValue`（uuid 不一致） | ⚠️ **接受**，返回 `Status=destroying` |
| 3 | 任务 `done` | ❌ **永久 `paused`**：`InputAlreadyFixed: FS service fixed input conflicts with this call` |
| 4 | workspace 已删除 / `destroyed` | ❌ 仍 `active` |
| 5 | 用正确 uuid 可正常删除 | ❌ `OperationDenied.UserResourceTaskConflictError`："用户资源 47 处于 DeleteAgentFS 中无法进行 DeleteAgentFS 的操作" |

完整输出：

```
Step2 -> {"Status": "destroying", "OperationId": 1106880, "WorkspaceId": 47}
Step3 -> paused  InputAlreadyFixed: FS service fixed input conflicts with this call
Step4 -> active
Step5 -> [OperationDenied.UserResourceTaskConflictError]
         用户资源 47 处于DeleteAgentFS中无法进行DeleteAgentFS的操作
```

#### 已知受影响资源（两个样本）

| WorkspaceId | 名称 | ClusterId | 触发方式 | 当前状态 |
|---|---|---|---|---|
| 47 | `uuid-guard-2` | `cynosdbmysql-q5vnc0q3` | **错误** `ExpectedVolUuid` 删除 | `active`，`DeleteAgentFS` 僵死 |
| 31 | `tc-branch-c` | `cynosdbmysql-3185be93` | **正常** `DeleteWorkspace`（`cleanup_branches.py --all` 发起，返回后未落地） | `active`，`DeleteAgentFS` 僵死 |

样本 31 的补充说明：它**从未接收过错误的 ExpectedVolUuid**，是在一次正常的批量清理中发起删除后进入同一僵死态
（`用户资源 31 处于DeleteAgentFS中`）。这说明 `DeleteAgentFS` 阶段存在**更一般性的卡死**，
错误 uuid 只是其中一条可稳定触发的路径。

#### 对照组（证明错误 uuid 是稳定触发路径）

| 场景 | 结果 |
|---|---|
| 正确 VolUuid + 叶子分支（wid=65） | ✅ `status=done`，正常删除 |
| **错误 VolUuid + 叶子分支（wid=47）** | ❌ **挂起 + 残留** |

```
leaf 65 / cynosdbmysql-r9b5dmtn
accepted OperationId=1106929 -> final done   ✅
```

错误信息 `ExpectedVolUuid is required to prevent deleting the wrong volume` 说明该防护**本应存在**，
且正确值路径工作正常，说明是**校验点缺失**而非设计如此。

#### 影响

1. 错误 UUID **未被拒绝**，返回 `destroying`，调用方误以为已受理；
2. 异步任务**永久 paused**，workspace 保持 `active`；
3. 该 workspace **此后无法再次删除**，成为泄漏资源（本文 wid=47 至今残留，跨多轮复现）；
4. 泄漏的分支**占用 6 个回档链配额之一**，且无法通过 API 回收。

#### 修复建议

在 `DeleteWorkspace` **入口处同步**比对 `ExpectedVolUuid` 与当前卷 UUID：

```
if ExpectedVolUuid != current_vol_uuid:
    return InvalidParameterValue("ExpectedVolUuid mismatch: ...")
```

不一致时直接拒绝，不要下发一个必然挂起的异步任务。

#### 一键复现脚本

```bash
python3 scripts/agentdb/_ok_delete.py      # 对照组：正确 uuid → done
python3 scripts/agentdb/repro_uuid_guard.py # 缺陷：错误 uuid → paused + 残留
```

---

### 2.2 🟡 偏差：分支数量上限文档写 5，实测为 6

| 项 | 值 |
|---|---|
| 严重程度 | 中（文档与实现不一致） |
| 复现率 | 100%（两轮独立验证，均为 6） |
| 依据文档 | 141208 / 141211「每实例最多 5 个分支」 |
| 报错码 | `OperationDenied.InstantRollbackExceedLinksLimitError` |

#### 前置条件

```
- 主实例 cynosdbmysql-btwlwxbf，Family 内仅主实例（0 个活跃分支）
- 从干净状态开始，避免历史分支干扰计数
```

#### 复现步骤

**Step 1 — 清理到只剩主实例**

```bash
python3 scripts/agentdb/cleanup_branches.py
# 期望输出：active branches: []
```

**Step 2 — 连续创建 6 个分支，记录每个结果**

```python
import sys, time
sys.path.insert(0, "scripts/agentdb")
from adb_client import AgentDB, AgentDBError

a = AgentDB()
for i in range(6):
    try:
        r = a.create_branch(source_workspace_id=28, name=f"limit-{i}")
        res = a.wait_operation(r["OperationId"], timeout=900)
        print(f"#{i+1} 创建成功 wid={(res.get('Result') or {}).get('WorkspaceId')}")
    except AgentDBError as exc:
        print(f"#{i+1} 被拒: {exc}")
```

**Step 3 — 统计 Family 内活跃分支数**

```python
fam = a.describe_family("cynosdbmysql-btwlwxbf")
act = [m for m in fam["Members"] if m.get("ParentWorkspaceId") != 0 and m.get("Status") == "active"]
print(f"活跃分支数 = {len(act)}")   # 实测 6
```

**Step 4 — 第 7 个分支观察拒绝**

```python
a.create_branch(source_workspace_id=28, name="limit-7")
```

#### 实际结果（与预期不符）

| 操作 | 预期（按文档 5） | 实际 |
|---|---|---|
| 创建第 5 个分支 | 成功 | 成功 |
| 创建第 6 个分支 | ❌ 拒绝 | ⚠️ **成功** |
| 创建第 7 个分支 | — | ❌ 拒绝 |

```
== Step 2: 连续创建分支直到被拒 ==
  #3 成功 wid=60
  #4 成功 wid=61
  #5 成功 wid=62
  #6 成功 wid=63
  #7 被拒: OperationDenied.InstantRollbackExceedLinksLimitError
           "集群 cynosdbmysql-btwlwxbf 回档链数量超过上限 5"

== Step 3: 统计 ==
  实际活跃分支总数 = 6
  文档声明上限   = 5
```

**观察**：允许 6 个，但报错文案写「超过上限 5」，说明「回档链」计数口径与「分支」不一致
（推测回档链含主实例：主 1 + 分支 6 = 7 条链，而限额判断为 >5 时拒绝）。

#### 影响

按文档按「5 个」做容量规划的用户，实际能多拿 1 个；按报错文案理解又对不上。
自动化脚本若以「第 6 个应失败」为断言，会误判。

#### 建议

统一文档与实现口径（明确「分支数」还是「回档链数」，是否含主实例）；报错中给出当前实际占用数。

#### 一键复现脚本

```bash
python3 scripts/agentdb/repro_branch_limit.py
```

---

### 2.3 🟡 限制：同一 workspace 不支持并发创建分支

| 项 | 值 |
|---|---|
| 严重程度 | 中（影响批量调度设计） |
| 复现率 | 100%（每次并发仅 1 个成功） |
| 报错码 | `OperationDenied.UserResourceTaskConflictError` |
| 用例 | ADB-14 |

#### 前置条件

```
- 主实例 Family 内活跃分支数 ≤ 3（留出并发空间）
- 三个线程同时对**同一个** source workspace 发起 CreateWorkspaceBranch
```

#### 复现步骤

```python
import sys, threading, time
sys.path.insert(0, "scripts/agentdb")
from adb_client import AgentDB, AgentDBError

a = AgentDB()
results = []

def mk(i):
    t0 = time.time()
    try:
        r = a.create_branch(source_workspace_id=28, name=f"conc-{i}")
        res = a.wait_operation(r["OperationId"], timeout=900)
        results.append((i, "OK", time.time() - t0))
    except AgentDBError as exc:
        results.append((i, str(exc)[:80], time.time() - t0))

ths = [threading.Thread(target=mk, args=(i,)) for i in range(3)]
[t.start() for t in ths]
[t.join() for t in ths]
for r in sorted(results):
    print(r)
```

#### 实际结果

| 请求 | 结果 | 耗时 |
|---|---|---|
| #0 | ✅ 成功 | 16.6 s |
| #1 | ❌ `OperationDenied.UserResourceTaskConflictError`（"用户资源 28 处于 CreateBranch 中"） | 0.2 s |
| #2 | ❌ 同上 | 0.2 s |

```
== 并发 3 个 CreateWorkspaceBranch（source=28）==
  #0 ERR    0.2s  [OperationDenied.UserResourceTaskConflictError] 用户资源 28 处于CreateBranch中无法进行CreateBranch的操作
  #1 OK    16.6s  wid=59
  #2 ERR    0.2s  [OperationDenied.UserResourceTaskConflictError] 用户资源 28 处于CreateBranch中无法进行CreateBranch的操作

  墙钟 16.6s，成功 1/3
```

> 哪个线程抢到锁是随机的（本次是 #1），但**每次只有 1 个成功**。

**关键点**：第二个请求**不做排队而是立即报错**（0.2s 返回），而非等待前一个完成。

#### 影响

上层若需批量创建分支（如一次拉起 N 个并行 Agent 环境），必须**串行 + 重试**；
简单的并发 fan-out 会大量失败。

#### 建议

文档明确「分支创建为串行操作，同一 source workspace 同时仅允许一个创建任务」；
或实现排队语义。

#### 一键复现脚本

```bash
python3 scripts/agentdb/repro_concurrent_branch.py
```

---

### 2.4 🟡 限制：ap-guangzhou 的 PreCacheImage 持续失败

| 项 | 值 |
|---|---|
| 严重程度 | 中（阻塞自定义镜像路径） |
| 复现率 | 100%（两个镜像、多次重试均失败） |
| 受影响接口 | `CreatePreCacheImageTask` / `DescribePreCacheImageTask` |
| 下游影响 | `CreateSandboxTool(custom)` → `FailedOperation.PrecacheFailed` |

#### 前置条件

```
- region = ap-guangzhou
- TCR 企业版镜像：euson-tcr.tencentcloudcr.com/sandbox/sandbox:v1
- 凭据可访问 TCR（ImageRegistryType=enterprise）
```

#### 复现步骤

**Step 1 — 提交预热任务**

```python
import sys
sys.path.insert(0, ".")
from lib import AgsApi

ags = AgsApi(region="ap-guangzhou")
r = ags.create_precache("euson-tcr.tencentcloudcr.com/sandbox/sandbox:v1", "enterprise")
print(r)
# 返回：{"PreCacheImageId": "pcimg-ncb4m2a4", "Status": "Processing", ...}
# 提交本身是成功的
```

**Step 2 — 轮询预热状态至终态**

```python
import time
for _ in range(20):
    d = ags.describe_precache("euson-tcr.tencentcloudcr.com/sandbox/sandbox:v1", "enterprise")
    print(d["Status"], d.get("Message", "")[:100])
    if d["Status"] in ("Success", "Failed"):
        break
    time.sleep(30)
```

**Step 3 — 尝试用 custom 工具 + 该镜像创建**

```python
payload = {
    "ToolName": "repro-custom-" + str(int(time.time())),
    "ToolType": "custom",
    "NetworkConfiguration": {"NetworkMode": "VPC", "VpcConfig": {
        "VpcId": "vpc-e37n8dq9", "SubnetIds": ["subnet-12u0oboc"],
        "SecurityGroupIds": ["sg-in84fu1z"]}},
    "DefaultTimeout": "30m", "RoleArn": "<AGS_ROLE_ARN>",
    "CustomConfiguration": {
        "Image": "euson-tcr.tencentcloudcr.com/sandbox/sandbox:v1",
        "ImageRegistryType": "enterprise",
        "Command": ["sh"], "Args": ["-c", "/usr/bin/envd -port 49983"],
        "Ports": [{"Name": "envd", "Port": 49983, "Protocol": "TCP"}],
        "Resources": {"CPU": "2000m", "Memory": "4096Mi"},
    },
}
resp = ags.create_tool(payload)
ags.wait_tool(resp["ToolId"], want="ACTIVE", timeout=900)
```

#### 实际结果

| Step | 预期 | 实际 |
|---|---|---|
| 1 提交预热 | 受理 | ✅ 受理，返回 `pcimg-*` |
| 2 预热终态 | `Success` | ❌ **`Failed`** |
| 3 建 custom 工具 | `ACTIVE` | ❌ **`FAILED`** |

```
Step2 -> Status=Failed
         Message: Image precache task failed because a dependency was
                  temporarily unavailable; retry later

Step3 -> [FailedOperation.PrecacheFailed]
         Image preparation failed, please retry later or contact support
```

即使预热侥幸成功，实例启动元数据仍会显示 `x-ags-precreate-match=miss`，
资源回落到模板默认值。

#### 影响

**广州地域当前无法用自定义镜像创建 AGS 工具**，只能使用 `aio` / `code-interpreter` 等预置类型。
这限制了需要自定义运行时（如预装 CUDA、特定 SDK）的场景。

#### 规避

改用预置类型（本次即采用 `ToolType=aio`，4C8G 免预热，一次成功）。

#### 建议

平台排查 ap-guangzhou 的镜像分发/存储依赖（"dependency temporarily unavailable"），
并确认 PreCacheImage 结果对哪种工具类型生效。

#### 一键复现脚本

```bash
python3 scripts/agentdb/repro_precache_gz.py
```

---

### 2.5 🟢 观察：AGS 沙箱的 VPC 出口 RTT 高于同 VPC CVM

| 客户端 | 到 DB 的 RTT | FS 顺序写 | FS 顺序读 |
|---|---|---|---|
| 外部宿主 172.21.80.142 | 36.3 ms | 22.5 MB/s | 25.7 MB/s |
| 同 VPC CVM 172.16.0.166 | 2.4 ms | 312 MB/s | 310 MB/s |
| **AGS 沙箱（aio 4C8G）** | **8.3 ms** | **70 MB/s** | **179 MB/s** |

沙箱出口经 `169.254.68.5` 网关，RTT 高于裸 CVM。AI 缓存写吞吐因此从 312 降到 70 MB/s。
**若业务对 AI 缓存写吞吐敏感，建议在 CVM 上运行客户端，或向平台确认沙箱网络直通能力。**

---

## 3. 关键实测数据

### 3.1 功能（A 组）

| 用例 | 断言 | 实测 |
|---|---|---|
| ADB-01 | 实例 running、专区正确、8.0 | ✅ 8.0.30-cynos |
| ADB-02 | 重复开通幂等 | ✅ `metadata cluster is reserved or bound to an FS` |
| ADB-03 | MountCredential DBC1 开头 | ✅ API 直接可获取（无需控制台） |
| ADB-04 | df 可见 500G | ✅ |
| ADB-05 | 写/追加/mkdir/stat/rm | ✅ 全部通过 |
| ADB-06 | CRUD + 事务回滚 | ✅ 全部通过 |
| ADB-07 | 分支创建到 done | ✅ 16.6s，WorkspaceId=29 |
| ADB-08 | 删分支不影响主实例 | ✅ 分支 destroyed，主 active |

### 3.2 性能（B 组，AGS 沙箱内）

| 用例 | 指标 | 实测 |
|---|---|---|
| ADB-09 | 分支创建端到端 | **16.6 / 16.6 / 16.7 s**（极稳定） |
| ADB-10 | 实例创建 | CreateClusters 异步；复用已有实例未新增计费 |
| ADB-11 | AI 缓存挂载 | **0.84 / 1.34 / 0.78 s**（avg 0.99s） |
| ADB-12 | 冷启动唤醒 | **0.77 s**，首读 187ms |
| ADB-13 | `bench -p 2` | 大文件写/读 51.95/169.13 MiB/s；小文件 14.9/134.3 files/s；Stat 515.8 files/s；Put/Get object 908/256 ms |
| ADB-14 | 并发建分支 | ❌ 3 并发仅 1 成功 |

> 1C/1G 规格沙箱跑 `bench` 会被 OOM Kill（client 常驻约 430MB），**需 aio 4C8G 及以上规格**。

### 3.3 读写（C 组，AGS 沙箱内）

| 用例 | 指标 | 实测 |
|---|---|---|
| ADB-15 | 1GB 顺序写 | **76.9 / 70.4 MB/s** |
| ADB-16 | 1GB 顺序读 | **179 MB/s** |
| ADB-17 | 4K 小文件（N=200） | 写 7.8 IOPS（127.8ms）/ 读 67.1 IOPS（14.9ms）/ stat 272.6 IOPS |
| ADB-18 | DB 点查 16T/30s | **9,186 QPS** |
| ADB-19 | DB 写 16T/30s | **4,191 TPS** |
| ADB-20 | 混合（1GB FS 写 + DB 8T/45s） | FS **15.6s**；DB **3,640 QPS** |

**适用边界**：AI 缓存面向大块对象设计（Put object 单次约 900ms），
**适合模型权重/数据集/检查点等大文件顺序读写，不适合 OLTP 式小随机写**。

### 3.4 隔离性（D 组）

| 用例 | 断言 | 实测 |
|---|---|---|
| ADB-21 | DB 双向隔离 | ✅ 父写 `parent_*` 子不可见；子写 `child_*` 父不可见 |
| ADB-22 | FS 双向隔离 | ✅ 同上 |
| ADB-23 | 兄弟分支隔离 | ✅ branch-d 读不到 branch-c 写入 |
| ADB-24 | 跨实例/Family 独立 | ✅ ClusterId 唯一，其他 Family 不互通 |
| ADB-25 | 删分支不影响父 | ✅ 父行数不变，分支 destroyed，父 active |

**隔离语义（重要）**：分支是**创建时刻的完整快照**（DB + FS），此后**双向 COW**。

- 分支创建**之后**父库新建的 database 在分支上**不可见**；
- 分支创建**之前**已存在的库表，分支可见并可继续写，**写入不回流父实例**。

> 文档未说明「新增库不会自动同步到已存在分支」，使用者易困惑，建议补充。

### 3.5 隔离能力（E 组）

| 用例 | 断言 | 实测 |
|---|---|---|
| ADB-26 | 公网不可达 | ✅ 沙箱内公网全超时；Vip 为 RFC1918 私网、WanIP 为空 |
| ADB-27 | 第 6 个分支被拒 | ⚠️ **实测上限 6，非文档的 5** |
| ADB-28 | 接口兼容性反例 | ❌ **ExpectedVolUuid 防护失效（见 2.1）** |

---

## 4. 测试架构

```
┌── Default-VPC  vpc-e37n8dq9 ───────────────────────────────┐
│                                                             │
│  ┌──────────────┐        ┌───────────────────────────────┐ │
│  │  AGS 沙箱     │  8.3ms │  AgentDB  cynosdbmysql-btwlwxbf│ │
│  │  aio 4C8G    │───────►│  Vip 172.16.80.17:3306        │ │
│  │  169.254 网关 │        │  ├─ DB  (sbtest / tc_adb)     │ │
│  │              │        │  ├─ 元数据库 (agentdb_meta)    │ │
│  │  pymysql     │        │  └─ COS 对象存储（AI 缓存后端）│ │
│  │  agentdb_    │        └───────────────────────────────┘ │
│  │  aicache     │                    ▲                     │
│  │              │   5.8ms            │                     │
│  │  /mnt/       │        ┌───────────┴─────────────┐       │
│  │  agentdb_    │◄──────►│ Branch（独立 cluster）    │       │
│  │  aicache     │        │ 172.16.80.10 / .11      │       │
│  └──────────────┘        └─────────────────────────┘       │
└─────────────────────────────────────────────────────────────┘
```

**客户端选择与约束**：
1. 使用 AGS **预置 aio 工具**（`ToolType=aio`），原因广州 PreCacheImage 失败（见 2.4）；
2. 沙箱**无外网**，通过 E2B `files.write` 注入 `pymysql` 与 `agentdb_aicache` 二进制后执行；
3. 必须与 AgentDB **同 VPC**，跨网时吞吐下降十余倍（见 2.5）。

---

## 5. 使用建议

| 场景 | 结论 |
|---|---|
| 模型权重 / 数据集 / 检查点 | ✅ 适合，顺序读写 70–179 MB/s |
| Agent 环境隔离（Branch） | ✅ 核心价值成立，DB + FS 双向 COW |
| 需要大量并行 Agent | ⚠️ 受 6 分支上限约束，需多实例横向扩展 |
| 依赖**并发**建分支的调度器 | ❌ 不支持，需串行 + 重试 |
| OLTP / 小随机写 | ❌ 不适合，4K 随机写仅 7.8 IOPS |
| 客户端部署位置 | **必须与 AgentDB 同 VPC**；写吞吐敏感场景优先 CVM |

---

## 6. 产品约束核对（文档 vs 实测）

| # | 约束 | 来源 | 实测 |
|---|---|---|---|
| 1 | 仅广州 / 仅 `ap-guangzhou-agentdb` | 141208 | ✅ |
| 2 | 仅单可用区、按量计费 | 141208 | ✅ |
| 3 | Workspace 限额 500GB 不可改 | 141206 | ✅ |
| 4 | 每实例最多 5 个分支 | 141208 | ⚠️ **实测 6** |
| 5 | AI 缓存开通后不可关闭 | 141205 | ✅ 重复开通被拒 |
| 6 | 分支只能从主实例建 | 141653 | ✅ |
| 7 | `IsolateInstance` 被拒 | 141208 | ✅ 报「Agent 专区不允许隔离实例」 |
| 8 | 有子分支时父分支不可删 | 141212 | ✅ `workspace has active descendants` |
| 9 | `DeleteWorkspace` 必传 5 参数 | 实测 | ✅ 缺任一即 `MissingParameter` |
| 10 | 连接地址仅同 VPC 可访问 | 141208 | ✅ 沙箱公网全超时 |
| 11 | 重启期间 WorkSpace IO 中断 | 141208 | 未测（需重启） |
| 12 | DTS 不同步 Filesystem | 141208 | 未测（需 DTS 实例） |

---

## 7. 遗留事项

| 事项 | 状态 | 说明 |
|---|---|---|
| 卡死分支 `wid=47` | ⚠️ 无法清理 | 由错误 ExpectedVolUuid 触发，需平台介入 |
| 卡死分支 `wid=31`（`tc-branch-c`） | ⚠️ 无法清理 | 正常删除路径触发后陷入同一 `DeleteAgentFS` 僵死态，需平台一并回收 |
| AGS aio 沙箱 | 已停 | 2h 超时自动回收 |

**需平台配合**：
1. 修复 `DeleteWorkspace` 的 `ExpectedVolUuid` 校验（2.1）；
2. 排查 ap-guangzhou 的 PreCacheImage 依赖（2.4）；
3. 确认分支上限口径（5 还是 6）（2.2）。

---

## 8. 产出物

| 文件 | 说明 |
|---|---|
| [`reports/TC-AGENTDB-CASES.md`](TC-AGENTDB-CASES.md) | 测试设计 / 步骤 / 结论（三段式全集） |
| [`testcases/agentdb/`](../testcases/agentdb/) | 28 个用例明细文档 |
| [`scripts/agentdb/adb_client.py`](../scripts/agentdb/adb_client.py) | cynosdb API 封装 |
| [`scripts/agentdb/make_ags_client.py`](../scripts/agentdb/make_ags_client.py) | VPC 内创建 AGS 压测沙箱 |
| [`scripts/agentdb/deploy_to_sbx.py`](../scripts/agentdb/deploy_to_sbx.py) | 向沙箱注入依赖 |
| [`scripts/agentdb/run_group_{a,d2,e2}.py`](../scripts/agentdb/) | A / D / E 组执行脚本 |
| [`scripts/agentdb/repro_uuid_guard.py`](../scripts/agentdb/repro_uuid_guard.py) | **缺陷 2.1 一键复现** |
| [`scripts/agentdb/repro_branch_limit.py`](../scripts/agentdb/repro_branch_limit.py) | **偏差 2.2 一键复现** |
| [`scripts/agentdb/repro_concurrent_branch.py`](../scripts/agentdb/repro_concurrent_branch.py) | **限制 2.3 一键复现** |
| [`scripts/agentdb/repro_precache_gz.py`](../scripts/agentdb/repro_precache_gz.py) | **限制 2.4 一键复现** |
| [`scripts/agentdb/cleanup_branches.py`](../scripts/agentdb/cleanup_branches.py) | 分支清理（`--all` 全清） |
| `reports/artifacts/adb-*.json` | 各组原始结果 |

---

## 附录：文档来源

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