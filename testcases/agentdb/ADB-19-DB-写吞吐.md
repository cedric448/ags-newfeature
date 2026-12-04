# ADB-19 DB 写吞吐

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | C 读写性能 |
| 被测接口 | `sysbench` |
| 执行时间 | 2026-12-04 |

## 测试目的

sysbench oltp_write_only

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

sysbench oltp_write_only

## 断言

TPS

## 执行结果

⛔ **BLOCKED**

依赖 ADB-06

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group io
```
