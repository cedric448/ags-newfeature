# GPU-08 回查 Tool 配置一致性

| 项 | 值 |
|---|---|
| 结论 | **PASS** |
| 执行时间 | 2026-11-30 13:49:12 |
| 耗时 | 487.2s |

## 测试目的

确认资源组/镜像/命令/端口按请求固化

## 前置条件

GPU-04

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | GPUResourceGroupId 一致 | ✅ PASS | 0.0s | gpug-74340129-a690-4e99-86d2-bcb85ddbe747 |
| 2 | 镜像一致 | ✅ PASS | 0.0s | ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-test:v1.0 |
| 3 | Command 为 envd | ✅ PASS | 0.0s | ['/usr/bin/envd'] |
| 4 | 端口含 49983 | ✅ PASS | 0.0s |  |
| 5 | Storage 为 100Gi | ✅ PASS | 0.0s | 100Gi |
