# ADB-02 开通 AI 缓存

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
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

⛔ **BLOCKED**

依赖 ADB-01

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```
