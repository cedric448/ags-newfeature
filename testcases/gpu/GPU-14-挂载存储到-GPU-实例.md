# GPU-14 挂载存储到 GPU 实例

| 项 | 值 |
|---|---|
| 结论 | **BLOCKED** |
| 执行时间 | 2026-11-30 14:01:07 |
| 耗时 | 7.4s |

## 测试目的

验证工具级 StorageMounts 在 GPU 实例上生效

## 前置条件

GPU 资源组 + Image 挂载

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | 创建带存储挂载的 GPU 工具 | ✅ PASS | 0.0s | sdt-05tffmlc |
| 2 | 回查挂载配置存在 | ✅ PASS | 0.0s | 1 |
| 3 | 启动带挂载的 GPU 实例 | ⛔ BLOCKED | 0.0s | 500: [InternalError.Unknown] Internal server error (RequestId: 043d2735-2ed7-472d-9d38-6d09c06019c6) |
