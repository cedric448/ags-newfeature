# ADB-13 agentdb_aicache bench

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | B 性能 |
| 被测接口 | `bench` |
| 执行时间 | 2026-12-04 |

## 测试目的

官方 bench 工具 IOPS/带宽基线

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

agentdb_aicache bench <path>

## 断言

记录原始输出

## 执行结果

✅ **PASS**

大文件写/读 51.95/169.13 MiB/s；小文件 14.9/134.3 files/s；Stat 515.8 files/s

> bench -p 2；Put object 908ms/op。1C1G 沙箱会 OOM，需 4C8G

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group perf
```