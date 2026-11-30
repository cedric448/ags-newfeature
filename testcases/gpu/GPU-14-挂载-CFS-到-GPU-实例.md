# GPU-14 挂载 CFS 到 GPU 实例

| 项 | 值 |
|---|---|
| 结论 | **FAIL** |
| 执行时间 | 2026-11-30 13:20:22 |
| 耗时 | 181.5s |

## 测试目的

验证工具级 StorageMounts.Cfs 在 GPU 实例上生效

## 前置条件

CFS cfs-45a313f3e 可用

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | 创建带 CFS 挂载的 GPU 工具 | ❌ FAIL | 0.0s | [InvalidParameterValue.StorageMount] [TencentCloudSDKException] code:InvalidParameterValue.StorageMount message:failed to describe CFS mount targets for cfs-45a313f3e: failed to describe mount targets: [TencentCloudSDKError] Code=ResourceNotFound.FileSystemNotFound, Message=资源不存在: 该文件系统不存在, RequestI |
