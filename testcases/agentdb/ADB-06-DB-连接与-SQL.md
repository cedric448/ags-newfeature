# ADB-06 DB 连接与 SQL

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | A 功能 |
| 被测接口 | `mysql` |
| 执行时间 | 2026-12-04 |

## 测试目的

mysql 连通并完成建表增删改查

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

mysql -h Vip -P 3306 -u root -p → CREATE TABLE / INSERT / UPDATE / SELECT

## 断言

全部语句成功

## 执行结果

✅ **PASS**

INSERT/UPDATE/DELETE/事务回滚全部通过

> server=8.0.30-cynos-3.2.17.008

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```