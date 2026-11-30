# GPU-01 Dockerfile 静态合规检查

| 项 | 值 |
|---|---|
| 结论 | **PASS** |
| 执行时间 | 2026-11-30 13:49:06 |
| 耗时 | 493.9s |

## 测试目的

确认自建镜像遵循 gpu-image.md 原则，可安全注册

## 前置条件

GPU/image/Dockerfile 存在

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | Dockerfile 存在 | ✅ PASS | 0.0s |  |
| 2 | 未安装 NVIDIA 驱动 | ✅ PASS | 0.0s | 未出现 nvidia driver 安装指令 |
| 3 | 从官方镜像复制 envd | ✅ PASS | 0.0s |  |
| 4 | 启动命令为 envd | ✅ PASS | 0.0s |  |
| 5 | 暴露 49983 端口 | ✅ PASS | 0.0s |  |
| 6 | 基础镜像是 CUDA 镜像 | ✅ PASS | 0.0s |  |
