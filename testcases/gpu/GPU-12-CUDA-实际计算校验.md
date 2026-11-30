# GPU-12 CUDA 实际计算校验

| 项 | 值 |
|---|---|
| 结论 | **PASS** |
| 执行时间 | 2026-11-30 13:51:38 |
| 耗时 | 341.5s |

## 测试目的

执行真实 GPU 计算，确认 backend=cuda 且结果正确

## 前置条件

GPU-09

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | 退出码为 0 | ✅ PASS | 0.0s | exit=0 |
| 2 | gpu.count > 0 | ✅ PASS | 0.0s | 1 |
| 3 | backend 为 cuda | ✅ PASS | 0.0s | cuda |
| 4 | calculation.correct 为 true | ✅ PASS | 0.0s |  |
| 5 | checksum 为 130560.0 | ✅ PASS | 0.0s | 130560.0 |

## 附件

- `/root/ags/reports/artifacts/GPU-12-gpu_check.json` — gpu_check
