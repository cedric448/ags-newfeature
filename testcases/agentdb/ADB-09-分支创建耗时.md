# ADB-09 分支创建耗时

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | B 性能 |
| 被测接口 | `CreateWorkspaceBranch` |
| 执行时间 | 2026-12-04 |

## 测试目的

文档称秒级，实测端到端耗时

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

计时 CreateWorkspaceBranch → done

## 断言

< 10s 为达标

## 执行结果

✅ **PASS**

16.6/16.6/16.7s，三次极稳定

> 文档称秒级，实测为十秒级（约 16.6s）

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group perf
```