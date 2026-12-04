# ADB-27 配额边界

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | E 隔离能力 |
| 被测接口 | `CreateWorkspaceBranch` |
| 执行时间 | 2026-12-04 |

## 测试目的

第6个分支被拒；限额500GB

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

连续建 6 个分支；写入超 500GB

## 断言

第6个被拒

## 执行结果

⛔ **BLOCKED**

文档：上限5分支

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group acl
```
