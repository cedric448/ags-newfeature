# ADB-12 冷启动唤醒耗时

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | B 性能 |
| 被测接口 | `umount/mount` |
| 执行时间 | 2026-12-04 |

## 测试目的

umount 后重新 mount 耗时

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

umount → 等待 → mount -d

## 断言

记录唤醒耗时

## 执行结果

⛔ **BLOCKED**

依赖 ADB-04

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group perf
```
