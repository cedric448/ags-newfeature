# ADB-21 分支数据隔离 DB

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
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

⛔ **BLOCKED**

依赖 ADB-07

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group isolation
```
