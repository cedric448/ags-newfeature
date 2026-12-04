# ADB-25 删除分支不影响父

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | D 隔离性 |
| 被测接口 | `DeleteWorkspace` |
| 执行时间 | 2026-12-04 |

## 测试目的

删子分支后父数据完整

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

父写 → 建分支 → 删分支 → 父查

## 断言

父数据完整

## 执行结果

⛔ **BLOCKED**

依赖 ADB-07

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group isolation
```
