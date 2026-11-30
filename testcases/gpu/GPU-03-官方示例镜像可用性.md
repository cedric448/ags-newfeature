# GPU-03 官方示例镜像可用性

| 项 | 值 |
|---|---|
| 结论 | **PASS** |
| 执行时间 | 2026-11-30 13:49:06 |
| 耗时 | 493.9s |
| 被测镜像 | `ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-test:v1.0` |

## 测试目的

确认官方 GPU 示例镜像地址与仓库类型正确

## 前置条件

已配 TCR 凭证

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | 镜像地址格式正确 | ✅ PASS | 0.0s | ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-test:v1.0 |
| 2 | 仓库类型为 personal | ✅ PASS | 0.0s |  |

## 备注

- 实际拉取能力由 C 组实例 RUNNING 间接验证
