# ADB-07 创建子分支

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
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

⛔ **BLOCKED**

依赖 ADB-01

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```
