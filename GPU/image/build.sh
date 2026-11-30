#!/usr/bin/env bash
# 构建并推送 GPU 沙箱业务镜像。
#
# 默认只做前置检查并打印命令（DRY_RUN=1），确认无误后执行：
#   DRY_RUN=0 ./build.sh
#
# 前置要求：构建机有 docker + buildx，能访问 ccr.ccs.tencentyun.com
set -euo pipefail

cd "$(dirname "$0")"

REGISTRY="${REGISTRY:-ccr.ccs.tencentyun.com}"
NAMESPACE="${NAMESPACE:-ags_test}"
REPO="${REPO:-gpu-sandbox-custom}"
TAG="${TAG:-v1}"
BASE_IMAGE="${BASE_IMAGE:-nvidia/cuda:12.8.1-base-ubuntu22.04}"
TARGET_IMAGE="${REGISTRY}/${NAMESPACE}/${REPO}:${TAG}"
DRY_RUN="${DRY_RUN:-1}"

echo "== 前置检查 =="
command -v docker >/dev/null || { echo "FAIL: 未找到 docker"; exit 1; }
echo "  docker: $(docker --version)"

if grep -qiE 'apt-get install.*nvidia-(driver|dkms)|nvidia-driver-' Dockerfile; then
  echo "FAIL: Dockerfile 中出现 NVIDIA 驱动安装，驱动应由平台注入"
  exit 1
fi
echo "  Dockerfile 未安装 NVIDIA 驱动：OK"

grep -q 'COPY --from=envd' Dockerfile \
  || { echo "FAIL: Dockerfile 缺少 envd 复制"; exit 1; }
echo "  Dockerfile 含 envd 复制：OK"

python3 -c "import ast,sys;ast.parse(open('gpu_check.py').read())" \
  || { echo "FAIL: gpu_check.py 语法错误"; exit 1; }
echo "  gpu_check.py 语法：OK"

echo
echo "== 构建目标 =="
echo "  BASE   : ${BASE_IMAGE}"
echo "  TARGET : ${TARGET_IMAGE}"
echo

if [ "${DRY_RUN}" != "0" ]; then
  echo "DRY_RUN=1，仅打印命令。确认后执行：DRY_RUN=0 ./build.sh"
  echo
  echo "  export DOCKER_BUILDKIT=1"
  echo "  docker build --build-arg BASE_IMAGE=${BASE_IMAGE} -t ${TARGET_IMAGE} ."
  echo "  docker push ${TARGET_IMAGE}"
  echo "  docker image inspect ${TARGET_IMAGE} --format '{{.Id}} {{json .RepoDigests}}'"
  exit 0
fi

export DOCKER_BUILDKIT=1
docker build --build-arg BASE_IMAGE="${BASE_IMAGE}" -t "${TARGET_IMAGE}" .
docker push "${TARGET_IMAGE}"
docker image inspect "${TARGET_IMAGE}" --format 'ID={{.Id}} Digests={{json .RepoDigests}}'

echo
echo "完成。注册 Tool 时的关键配置："
echo "  Image              : ${TARGET_IMAGE}"
echo "  ImageRegistryType  : personal"
echo "  Command            : [\"/usr/bin/envd\"]"
echo "  Ports              : 49983/TCP (envd)"
echo "  Probe              : HTTP GET /health @49983"
echo "  Resources          : {\"GPUResourceGroupId\": \"<资源组ID>\", \"Storage\": \"100Gi\"}"
