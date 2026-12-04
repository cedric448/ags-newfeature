# ADB-24 跨实例隔离

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | D 隔离性 |
| 被测接口 | `mysql` |
| 执行时间 | 2026-12-04 |

## 测试目的

不同实例的分支完全独立

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

实例A写 → 实例B同名分支查

## 断言

互不可见

## 执行结果

✅ **PASS**

Family 成员 ClusterId 唯一；其他实例在 ap-guangzhou-7 不属于本 Family

> 跨实例/Family 命名空间独立

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group isolation
```