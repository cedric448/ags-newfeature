# GPU-05 负例：缺少 GPUResourceGroupId

| 项 | 值 |
|---|---|
| 结论 | **PASS** |
| 执行时间 | 2026-11-30 12:38:31 |
| 耗时 | 0.2s |

## 测试目的

确认 GPU 工具必须绑定资源组

## 前置条件

无

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | 按预期被拒绝 | ✅ PASS | 0.0s | [InvalidParameter] [TencentCloudSDKException] code:InvalidParameter message:Resources: CPU is required; Memory is required requestId:ba7a9263-eda6-4a39-ac0e-525ccc2e3a4c (RequestId: ba7a9263-eda6-4a39 |
