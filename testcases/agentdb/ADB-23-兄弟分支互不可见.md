# ADB-23 兄弟分支互不可见

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | D 隔离性 |
| 被测接口 | `mysql` |
| 执行时间 | 2026-12-04 |

## 测试目的

branch1 写入 branch2 读不到

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

s1 写 → s2 查同一表

## 断言

s2 查询为空

## 执行结果

✅ **PASS**

新建 branch-d 读不到 branch-c 写入 sib_*

> 兄弟分支互不可见，共享共同快照

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group isolation
```