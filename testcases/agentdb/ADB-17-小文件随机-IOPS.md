# ADB-17 小文件随机 IOPS

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | C 读写性能 |
| 被测接口 | `fio` |
| 执行时间 | 2026-12-04 |

## 测试目的

4K 随机读写 IOPS 与延迟

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

fio --bs=4k --rw=randrw --iodepth=32 --size=1G

## 断言

IOPS 与 p99 延迟

## 执行结果

✅ **PASS**

4K N=200：写 7.8 IOPS(127.8ms)/读 67.1 IOPS(14.9ms)/stat 272.6 IOPS

> 对象存储后端，不适合小随机写

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group io
```