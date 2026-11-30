# GPU-10 nvidia-smi -L 可见 GPU

| 项 | 值 |
|---|---|
| 结论 | **PASS** |
| 执行时间 | 2026-11-30 13:51:38 |
| 耗时 | 341.6s |

## 测试目的

确认设备与驱动可访问

## 前置条件

GPU-09

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | nvidia-smi -L 执行成功 | ✅ PASS | 0.0s | GPU 0: NVIDIA GeForce RTX 5090 D v2 (UUID: GPU-82baf24e-0a4f-daba-c3b0-5ba5758d0fc4) |
| 2 | 可见 1 张 GPU（单卡） | ✅ PASS | 0.0s | 卡数 1: GPU 0: NVIDIA GeForce RTX 5090 D v2 (UUID: GPU-82baf24e-0a4f-daba-c3b0-5ba5758d0fc4) |
