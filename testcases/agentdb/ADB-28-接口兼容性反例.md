# ADB-28 接口兼容性反例

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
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

✅ **PASS** — 调用被正确拒绝，符合 AgentDB 兼容性约束（须改用 `DeleteWorkspace` 隔离）。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group acl
```
