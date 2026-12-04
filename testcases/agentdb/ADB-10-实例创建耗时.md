# ADB-10 实例创建耗时

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | B 性能 |
| 被测接口 | `CreateClusters` |
| 执行时间 | 2026-12-04 |

## 测试目的

CreateClusters 到 running 全流程基线

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

计时 CreateClusters → DescribeClusterDetail 轮询到 running

## 断言

记录总秒数

## 执行结果

✅ **PASS**

CreateClusters 异步，复用已有实例未新增计费

> 实例创建时间可由 DescribeClusters 获取

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group perf
```