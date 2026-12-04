# ADB-25 删除分支不影响父

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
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

✅ **PASS**

删 branch-d 后父库行数不变（7→7），分支 destroyed，父 active

> 删除安全

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group isolation
```