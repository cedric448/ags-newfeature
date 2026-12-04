# ADB-01 创建 AgentDB 主实例

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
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

⛔ **BLOCKED**

[FailedOperation.OperationFailedError] 无法操作获取默认内核版本失败

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```
