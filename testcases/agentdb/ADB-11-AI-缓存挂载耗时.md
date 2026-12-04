# ADB-11 AI 缓存挂载耗时

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | B 性能 |
| 被测接口 | `mount` |
| 执行时间 | 2026-12-04 |

## 测试目的

mount 首次与缓存后耗时对比

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

分别计时首次 mount 与 umount 后第二次 mount

## 断言

记录两次耗时

## 执行结果

✅ **PASS**

AGS 沙箱内 3 次挂载 0.84/1.34/0.78s

> aio 4C8G，VPC 模式；无 latency 告警

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group perf
```