# ADB-21 分支数据隔离 DB

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | D 隔离性 |
| 被测接口 | `CreateWorkspaceBranch+mysql` |
| 执行时间 | 2026-12-04 |

## 测试目的

子分支写入后父分支不可见

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

父写基线 → 建分支 → 子可见基线 → 子写新数据 → 父查不到

## 断言

子见父≥1；父见子=0

## 执行结果

✅ **PASS**

父写 parent_* 子不可见；子写 child_* 父不可见

> 分支=创建时刻快照 + 双向 COW

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group isolation
```