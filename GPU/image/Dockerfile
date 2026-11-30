# syntax=docker/dockerfile:1.7
# GPU 沙箱业务镜像：CUDA 运行时 + envd 命令服务
#
# 原则（见 GPU/gpu-image.md）：
#   1. 不安装 NVIDIA 内核驱动 —— 驱动由平台在启动时注入
#   2. envd 从官方镜像复制，不自行编译
#   3. 用派生层，不重做基础镜像

ARG CUDA_IMAGE=nvidia/cuda:12.8.1-base-ubuntu22.04
ARG ENVD_IMAGE=ccr.ccs.tencentyun.com/ags-image/envd:v0.2.11

FROM ${ENVD_IMAGE} AS envd

FROM ${CUDA_IMAGE}

ENV DEBIAN_FRONTEND=noninteractive

# 只装最小运行时依赖。CUDA 用户态库由基础镜像提供（libcudart 等）。
RUN apt-get update && apt-get install -y --no-install-recommends \
        bash coreutils curl ca-certificates python3 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 user

# envd 提供远程执行、文件操作与健康检查（/health，端口 49983）
COPY --from=envd --chmod=755 /usr/bin/envd /usr/bin/envd

COPY gpu_check.py /opt/ags-gpu/gpu_check.py
RUN chmod 0755 /opt/ags-gpu/gpu_check.py

WORKDIR /workspace
USER root

EXPOSE 49983

# 启动契约：务必保持 envd 为前台进程，不要改成 sh
CMD ["/usr/bin/envd"]
