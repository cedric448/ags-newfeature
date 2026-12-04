# ADB-16 AI 缓存顺序读吞吐

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | C 读写性能 |
| 被测接口 | `dd` |
| 执行时间 | 2026-12-04 |

## 测试目的

dd 读 1GB MB/s

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

dd if=/mnt/agentdb/big of=/dev/null bs=1M

## 断言

记录 MB/s

## 执行结果

✅ **PASS**

AGS 沙箱内 1GB 顺序读 179 MB/s

> iflag=direct

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group io
```