# ADB-14 并发分支创建

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | B 性能 |
| 被测接口 | `CreateWorkspaceBranch` |
| 执行时间 | 2026-12-04 |

## 测试目的

并行创建多分支耗时与成功率

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

并行发起 3 个 CreateWorkspaceBranch

## 断言

记录总耗时与成功数

## 执行结果

⛔ **BLOCKED**

依赖 ADB-07

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group perf
```
