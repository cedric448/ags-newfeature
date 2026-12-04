# ADB-22 分支数据隔离 FS

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | D 隔离性 |
| 被测接口 | `mount+ls` |
| 执行时间 | 2026-12-04 |

## 测试目的

AI 缓存文件同样隔离

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

父写文件 → 建分支 → 子可见 → 子在父目录写新文件 → 父看不到

## 断言

父目录看不到子新建文件

## 执行结果

✅ **PASS**

父写文件子不可见；子写文件父不可见

> FS 与 DB 隔离语义一致

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group isolation
```