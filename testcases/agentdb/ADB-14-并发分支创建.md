# ADB-14 并发分支创建

| 项 | 值 |
|---|---|
| 结论 | ❌ **FAIL** |
| 分组 | B 性能 |
| 被测接口 | `CreateWorkspaceBranch` |
| 执行时间 | 2026-12-04 |

## 测试目的

并行创建多分支耗时与成功率

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

并行发起 3 个 CreateWorkspaceBranch

## 断言

记录总耗时与成功数

## 执行结果

❌ **FAIL**

3 并发仅 1 成功（16.6s）

> 其余立即 UserResourceTaskConflictError——同一 workspace 不支持并发建分支

## 复现

### 前置条件

```
- 主实例 Family 内活跃分支 ≤ 3（留出并发空间）
- 3 个线程同时对同一个 source workspace(WorkspaceId=28) 调 CreateWorkspaceBranch
```

### 步骤

```python
import sys, threading, time
sys.path.insert(0, "scripts/agentdb")
from adb_client import AgentDB, AgentDBError

a = AgentDB(); results = []

def mk(i):
    t0 = time.time()
    try:
        r = a.create_branch(source_workspace_id=28, name=f"conc-{i}")
        res = a.wait_operation(r["OperationId"], timeout=900)
        results.append((i, "OK", (res.get("Result") or {}).get("WorkspaceId"), time.time()-t0))
    except AgentDBError as exc:
        results.append((i, str(exc)[:100], None, time.time()-t0))

ths = [threading.Thread(target=mk, args=(i,)) for i in range(3)]
[t.start() for t in ths]; [t.join() for t in ths]
for r in sorted(results): print(r)
```

### 实际结果

```
== 并发 3 个 CreateWorkspaceBranch（source=28）==
  #0 ERR    0.2s  [OperationDenied.UserResourceTaskConflictError] 用户资源 28 处于CreateBranch中无法进行CreateBranch的操作
  #1 OK    16.6s  wid=59
  #2 ERR    0.2s  [OperationDenied.UserResourceTaskConflictError] 用户资源 28 处于CreateBranch中无法进行CreateBranch的操作

  墙钟 16.6s，成功 1/3
```

抢到锁的线程是随机的，但**每次只有 1 个成功**，其余在 0.2s 内直接报错（不排队）。

### 一键复现

```bash
python3 scripts/agentdb/repro_concurrent_branch.py --n 3
```
