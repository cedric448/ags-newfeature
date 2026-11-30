# GPU-06 负例：无效 GPUResourceGroupId

| 项 | 值 |
|---|---|
| 结论 | **PASS** |
| 执行时间 | 2026-11-30 13:49:12 |
| 耗时 | 487.2s |

## 测试目的

确认非法资源组不会真正可用

## 前置条件

无

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | 按预期被拒绝 | ✅ PASS | 0.0s | [ResourceNotFound] [TencentCloudSDKException] code:ResourceNotFound message:GPU resource group or resource not found requestId:997837a1-f364-4262-98eb-077c4f766e36 (RequestId: 997837a1-f364-4262-98eb- |
