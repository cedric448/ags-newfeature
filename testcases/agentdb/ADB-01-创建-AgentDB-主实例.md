# ADB-01 创建 AgentDB 主实例

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | A 功能 |
| 被测接口 | `CreateClusters` |
| 执行时间 | 2026-12-04 |

## 测试目的

验证 CreateClusters 能在 AgentDB 专区创建 8核16GB 实例

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

Zone=ap-guangzhou-agentdb, DbMode=NORMAL, Cpu=8, Memory=16, PayMode=0, InstanceCount=1

## 断言

返回 ClusterIds；Zone 为专区；Status 最终 running

## 执行结果

✅ **PASS**

实例 running，Zone=ap-guangzhou-agentdb，版本 8.0.30-cynos-3.2.17.008

> 实例存在且 running；8.0 版本；专属可用区正确

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```