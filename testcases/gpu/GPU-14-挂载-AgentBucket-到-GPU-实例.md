# GPU-14 挂载 AgentBucket 到 GPU 实例

| 项 | 值 |
|---|---|
| 结论 | **FAIL** |
| 执行时间 | 2026-11-30 13:57:54 |
| 耗时 | 421.6s |

## 测试目的

验证工具级 StorageMounts.AgentBucket 在 GPU 实例上生效

## 前置条件

AgentBucket space=space3ly9r9ni7fhju lib=smh3qv6cmcoscm4i

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | 创建带存储挂载的 GPU 工具 | ❌ FAIL | 0.0s | [FAILED] 工具 sdt-6dd1c7qe 进入终态 FAILED: ResourceUnavailable.Provider: Internal server error (RequestId: None) |
