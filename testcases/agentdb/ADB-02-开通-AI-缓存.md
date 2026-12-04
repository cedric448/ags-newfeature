# ADB-02 开通 AI 缓存

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | A 功能 |
| 被测接口 | `CreateWorkspace` |
| 执行时间 | 2026-12-04 |

## 测试目的

CreateWorkspace 异步任务到 done 并返回 WorkspaceId

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

CreateWorkspace(ClusterId) → OperationId → DescribeOperation 轮询

## 断言

Status=done，Result 含 WorkspaceId / VolUuid

## 执行结果

✅ **PASS**

CreateWorkspace active，CapacityGiB=500，WorkspaceId=28

> 重复开通被拒：metadata cluster is reserved or bound to an FS

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```