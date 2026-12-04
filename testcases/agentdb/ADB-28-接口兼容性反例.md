# ADB-28 接口兼容性反例

| 项 | 值 |
|---|---|
| 结论 | ❌ **FAIL** |
| 分组 | E 隔离能力 |
| 被测接口 | `IsolateInstance` |
| 执行时间 | 2026-12-04 |

## 测试目的

IsolateInstance 被拒等

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

调用 IsolateInstance 观察是否被拒

## 断言

被拒并提示需用 DeleteWorkspace

## 执行结果

❌ **FAIL**

IsolateInstance 被拒 ✅；缺参数被拒 ✅；有子分支删父被拒 ✅

> 缺陷：ExpectedVolUuid 错误值未被拒绝，操作挂起 paused(InputAlreadyFixed)，workspace 残留且此后无法删除

## 复现

### 前置条件

```
- AgentDB 实例 running：cynosdbmysql-btwlwxbf（ap-guangzhou-agentdb）
- 存在至少 1 个无子分支的**叶子**分支（否则会被 active descendants 提前拦截）
- 环境变量 TENCENTCLOUD_SECRET_ID / TENCENTCLOUD_SECRET_KEY
```

### 步骤

**1. 建叶子分支并读取真实 VolUuid**

```python
import sys, time
sys.path.insert(0, "scripts/agentdb")
from adb_client import AgentDB

a = AgentDB()
r = a.create_branch(source_workspace_id=28, name="repro-" + str(int(time.time())))
res = a.wait_operation(r["OperationId"], timeout=900)
leaf = res["Result"]
w = a.call("DescribeWorkspace", {"ClusterId": leaf["VolName"]})
print(leaf["WorkspaceId"], leaf["VolName"], w["VolUuid"])
```

**2. 用错误的 ExpectedVolUuid 删除**

```python
d = a.call("DeleteWorkspace", {
    "ClusterId": "<step1 ClusterId>",
    "WorkspaceId": <step1 WorkspaceId>,
    "DeleteMetaInstance": True, "Force": True,
    "ExpectedVolUuid": "WRONG-uuid-0000",     # 不一致
})
print(d)   # {"Status": "destroying", ...}  ← 未报错
```

**3. 轮询 Operation**

```python
for _ in range(6):
    op = a.describe_operation(d["OperationId"])
    print(op["Status"], op.get("ErrorMessage"))
    time.sleep(8)
```

**4. 确认 workspace 仍存活**

```python
print(a.call("DescribeWorkspace", {"ClusterId": "<step1 ClusterId>"})["Status"])   # active
```

**5. 用正确 uuid 重删（验证已无法回收）**

```python
w = a.call("DescribeWorkspace", {"ClusterId": "<step1 ClusterId>"})
a.call("DeleteWorkspace", {"ClusterId": w["ClusterId"], "WorkspaceId": <wid>,
                           "DeleteMetaInstance": True, "Force": True,
                           "ExpectedVolUuid": w["VolUuid"]})
```

### 预期 vs 实际

| 步骤 | 预期 | 实际 |
|---|---|---|
| 2 | `InvalidParameterValue`（uuid 不一致） | ⚠️ 返回 `Status=destroying` |
| 3 | `done` | ❌ 永久 `paused`：`InputAlreadyFixed` |
| 4 | `destroyed` | ❌ `active` |
| 5 | 可正常删除 | ❌ `UserResourceTaskConflictError`（处于 DeleteAgentFS） |

### 对照

正确 uuid + 叶子分支 → `status=done`（正常）。

### 一键复现

```bash
python3 scripts/agentdb/repro_uuid_guard.py
```

> ⚠️ 该脚本会创建一个**永久无法删除**的分支，请在测试实例上执行。

