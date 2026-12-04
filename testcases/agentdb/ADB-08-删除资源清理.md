# ADB-08 删除资源清理

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | A 功能 |
| 被测接口 | `DeleteWorkspace` |
| 执行时间 | 2026-12-04 |

## 测试目的

DeleteWorkspace 先删分支再删主实例

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

DeleteWorkspace(子分支) → DeleteWorkspace(主实例, IsMainWorkspace=true)

## 断言

最终下线

## 执行结果

✅ **PASS**

DeleteWorkspace 删分支到 destroyed，主实例仍 active

> 须传 ClusterId/WorkspaceId/DeleteMetaInstance=true/Force=true/ExpectedVolUuid

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```