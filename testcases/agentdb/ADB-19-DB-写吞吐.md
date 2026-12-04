# ADB-19 DB 写吞吐

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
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

✅ **PASS**

AGS 沙箱内 16 线程 30s 写 4,191 TPS

> 同上

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group io
```