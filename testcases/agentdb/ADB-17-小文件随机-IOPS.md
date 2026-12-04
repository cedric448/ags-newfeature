# ADB-17 小文件随机 IOPS

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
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

⛔ **BLOCKED**

依赖 ADB-04

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group io
```
