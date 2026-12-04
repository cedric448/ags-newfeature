# ADB-03 查询 AI 缓存信息

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | A 功能 |
| 被测接口 | `DescribeWorkspace` |
| 执行时间 | 2026-12-04 |

## 测试目的

DescribeWorkspace 字段完整

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

DescribeWorkspace(ClusterId)

## 断言

含接入地址(DBC1开头)、所属VPC、当前用量、限额500GB

## 执行结果

✅ **PASS**

VolUuid/FamilyId/MountCredential 字段齐全，UsedGiB=0

> MountCredential 以 DBC1 开头，API 可直接获取（无需控制台）

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```