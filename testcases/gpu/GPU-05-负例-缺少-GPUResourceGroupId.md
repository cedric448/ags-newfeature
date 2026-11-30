# GPU-05 负例：缺少 GPUResourceGroupId

| 项 | 值 |
|---|---|
| 结论 | **PASS** |
| 执行时间 | 2026-11-30 13:49:12 |
| 耗时 | 487.3s |

## 测试目的

确认 GPU 工具必须绑定资源组

## 前置条件

无

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | 按预期被拒绝 | ✅ PASS | 0.0s | [InvalidParameter] [TencentCloudSDKException] code:InvalidParameter message:Resources: CPU is required; Memory is required requestId:18e0e7fe-87bc-480f-bc10-013478f187b9 (RequestId: 18e0e7fe-87bc-480f |
