# ADB-26 网络隔离

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | E 隔离能力 |
| 被测接口 | `tcp probe` |
| 执行时间 | 2026-12-04 |

## 测试目的

公网不可达 Vip:3306

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

从公网/非同VPC/同VPC 三处探测 Vip:3306

## 断言

公网不通；同VPC通

## 执行结果

⛔ **BLOCKED**

文档：仅VPC内网地址

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group acl
```
