# ADB-20 FS 与 DB 混合负载

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | C 读写性能 |
| 被测接口 | `dd+sysbench` |
| 执行时间 | 2026-12-04 |

## 测试目的

同时读写观察相互影响

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

FS dd 与 sysbench 并发执行

## 断言

记录相对单跑降幅

## 执行结果

✅ **PASS**

混合期 FS 1GB 写 15.6s，DB 3,640 QPS

> FS 重负载会挤压 DB 吞吐

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group io
```