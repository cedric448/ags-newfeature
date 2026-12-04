# ADB-26 网络隔离

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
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

✅ **PASS**

沙箱内公网全超时（ifconfig.me/ip.sb/baidu 均 timeout）

> DB 172.16.80.17 可达 5.8ms；Vip 为 RFC1918 私网、WanIP 为空

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group acl
```