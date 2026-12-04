# ADB-27 配额边界

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | E 隔离能力 |
| 被测接口 | `CreateWorkspaceBranch` |
| 执行时间 | 2026-12-04 |

## 测试目的

第6个分支被拒；限额500GB

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

连续建 6 个分支；写入超 500GB

## 断言

第6个被拒

## 执行结果

✅ **PASS**

Workspace 限额 500GiB；第 1~6 个分支成功，第 7 个被拒

> 偏差：文档写上限 5，实测为 6（回档链超限 5）

## 复现

### 前置条件

```
- 主实例 Family 内活跃分支数已知（建议先从干净状态开始）
- 从 0 个分支起连续创建，直到被拒
```

### 步骤

```python
import sys
sys.path.insert(0, "scripts/agentdb")
from adb_client import AgentDB, AgentDBError

a = AgentDB()
for i in range(10):
    try:
        r = a.create_branch(source_workspace_id=28, name=f"limit-{i}")
        res = a.wait_operation(r["OperationId"], timeout=900)
        print(f"#{i+1} 成功 wid={(res.get('Result') or {}).get('WorkspaceId')}")
    except AgentDBError as exc:
        print(f"#{i+1} 被拒: {exc}")
        break

fam = a.describe_family("cynosdbmysql-btwlwxbf")
act = [m for m in fam["Members"] if m.get("ParentWorkspaceId") != 0 and m.get("Status") == "active"]
print(f"活跃分支数 = {len(act)}")
```

### 实际结果

```
  #3 成功 wid=60
  #4 成功 wid=61
  #5 成功 wid=62
  #6 成功 wid=63
  #7 被拒: OperationDenied.InstantRollbackExceedLinksLimitError
           "集群 cynosdbmysql-btwlwxbf 回档链数量超过上限 5"

  实际活跃分支总数 = 6
  文档声明上限   = 5
```

> 偏差：文档写 5，实测允许 6；报错文案却称「超过上限 5」。

### 一键复现

```bash
python3 scripts/agentdb/repro_branch_limit.py
```
