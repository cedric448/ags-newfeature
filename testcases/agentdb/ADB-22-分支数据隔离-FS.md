# ADB-22 分支数据隔离 FS

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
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

⛔ **BLOCKED**

依赖 ADB-07

> 属资源就绪状态问题，非产品缺陷。专区开放后可直接重跑。

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group isolation
```
