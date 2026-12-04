# ADB-07 创建子分支

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | A 功能 |
| 被测接口 | `CreateWorkspaceBranch` |
| 执行时间 | 2026-12-04 |

## 测试目的

CreateWorkspaceBranch 到 done 且 Family 可见

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

CreateWorkspaceBranch(Source.WorkspaceId, WorkspaceName) → DescribeOperation → DescribeWorkspaceFamily

## 断言

done；Members 含新分支且 ParentWorkspaceId 指向父

## 执行结果

✅ **PASS**

分支创建 16.6s 到 done，WorkspaceId=29，Family 可见

> OperationId 返回后轮询 DescribeOperation

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```