# ADB-13 agentdb_aicache bench

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | B 性能 |
| 被测接口 | `bench` |
| 执行时间 | 2026-12-04 |

## 测试目的

官方 bench 工具 IOPS/带宽基线

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

agentdb_aicache bench <path>

## 断言

记录原始输出

## 执行结果

⛔ **BLOCKED**

依赖 ADB-04

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group perf
```
