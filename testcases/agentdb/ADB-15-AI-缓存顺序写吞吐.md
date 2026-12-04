# ADB-15 AI 缓存顺序写吞吐

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | C 读写性能 |
| 被测接口 | `dd` |
| 执行时间 | 2026-12-04 |

## 测试目的

dd 1GB 顺序写 MB/s

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

dd if=/dev/zero of=/mnt/agentdb/big bs=1M count=1024 oflag=direct

## 断言

记录 MB/s

## 执行结果

✅ **PASS**

AGS 沙箱内 1GB 顺序写 76.9/70.4 MB/s

> 沙箱出口 RTT 8.3ms；同 VPC CVM 可到 312 MB/s

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group io
```