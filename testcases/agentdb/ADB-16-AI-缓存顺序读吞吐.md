# ADB-16 AI 缓存顺序读吞吐

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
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

⛔ **BLOCKED**

依赖 ADB-15

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group io
```
