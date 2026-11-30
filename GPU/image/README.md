# GPU 沙箱业务镜像

按 `GPU/gpu-image.md` 的方法论，在官方 CUDA 基础镜像上加一层业务内容，
组成可直接注册为 AGS GPU Custom Tool 的镜像。

## 文件

| 文件 | 作用 |
|---|---|
| `Dockerfile` | 基于 `nvidia/cuda:12.8.1-base-ubuntu22.04`，复制 envd，保留 `CMD ["/usr/bin/envd"]` |
| `gpu_check.py` | CUDA 计算校验，输出 `backend=cuda` / `correct=true` / `checksum=130560.0` |
| `build.sh` | 构建脚本，默认 DRY_RUN，只做前置检查并打印命令 |

## 设计原则

1. **不安装 NVIDIA 内核驱动** —— 平台在实例启动时注入驱动，镜像只保留 CUDA 用户态库
2. **envd 从官方镜像拷贝**（`ccr.ccs.tencentyun.com/ags-image/envd:v0.2.11`），不自行编译
3. **用派生层不重做基础镜像** —— 便于回滚、构建快、不破坏 CUDA 环境
4. **保留启动契约** —— `CMD ["/usr/bin/envd"]` 是沙箱命令服务的入口，不可改成 `sh`

## 构建与推送

```bash
# 1. 默认干跑，检查 Dockerfile 合规性并打印命令
./build.sh

# 2. 确认后真实构建并推送
DRY_RUN=0 \
  REGISTRY=ccr.ccs.tencentyun.com \
  NAMESPACE=ags_test \
  REPO=gpu-sandbox-custom \
  TAG=v1 \
  ./build.sh
```

构建机要求：有 docker（BuildKit），能访问目标镜像仓库。**不需要 GPU**——
构建成功只证明镜像能打包，真正的 GPU 能力必须在 GPU 沙箱里验证。

## 注册为 AGS GPU Custom Tool

```python
tool = {
    "ToolName": "gpu-custom-v1",
    "ToolType": "custom",
    "RoleArn": ROLE_ARN,
    "NetworkConfiguration": {"NetworkMode": "PUBLIC"},
    "CustomConfiguration": {
        "Image": "ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-custom:v1",
        "ImageRegistryType": "personal",
        "Command": ["/usr/bin/envd"],
        "Args": [],
        "Ports": [{"Name": "envd", "Port": 49983, "Protocol": "TCP"}],
        "Probe": {
            "HttpGet": {"Path": "/health", "Port": 49983, "Scheme": "HTTP"},
            "ReadyTimeoutMs": 30000,
            "ProbeTimeoutMs": 1000,
            "ProbePeriodMs": 1000,
            "SuccessThreshold": 1,
            "FailureThreshold": 10,
        },
        "Resources": {
            "GPUResourceGroupId": "gpug-xxxx",   # 已购资源组，决定 CPU/内存/卡数
            "Storage": "100Gi",
        },
    },
}
```

注意：

- `Resources.GPUResourceGroupId` 必填，GPU 卡数由资源组决定，不用单独写 `nvidia.com/gpu`
- GPU 工作盘上限 `1024Gi`，系统盘需容纳镜像解压后体积
- `Command` 必须是 `["/usr/bin/envd"]`，不要改成单独的 `sh`

## 镜像内验证

实例启动后在沙箱内执行：

```bash
nvidia-smi -L                          # 应列出 GPU
python3 /opt/ags-gpu/gpu_check.py      # 退出码 0，backend=cuda, checksum=130560.0
```
