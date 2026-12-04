# ADB-03 查询 AI 缓存信息

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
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

⛔ **BLOCKED**

依赖 ADB-02

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```
