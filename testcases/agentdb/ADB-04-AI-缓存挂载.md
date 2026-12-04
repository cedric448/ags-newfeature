# ADB-04 AI 缓存挂载

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | A 功能 |
| 被测接口 | `mount` |
| 执行时间 | 2026-12-04 |

## 测试目的

agentdb_aicache mount 后 df 可见

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

下载 client → COS_SECRETID/KEY → mount '<接入地址>' /mnt/agentdb_aicache

## 断言

df -h 显示挂载点

## 执行结果

⛔ **BLOCKED**

依赖 ADB-03

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```
