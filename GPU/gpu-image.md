适用范围：基于已有 Linux GPU／OSWorld 镜像增加软件、插件、脚本或配置，发布独立镜像并验证新实例。原始基线整理日期为 2026-09-23；仓库与来源于 2026-10-26 核对，镜像标签和模板当前可用性需另行确认。

---

## 1. 先明确：打镜像和创建沙盒是两件事

完整链路分为四步：

1. **制作 OCI 镜像**：在初始镜像上增加派生层。
2. **推送镜像**：推到运行环境可以访问的镜像仓库。
3. **注册运行环境**：

    - OpenKruise/E2B 集群：创建新的 `SandboxSet`，形成预热模板；
    - 腾讯 AGS 控制面：创建或更新 Custom Tool。
    
4. **创建沙盒并验收**：检查 GPU、桌面、OSWorld API、文件、截图和目标软件。

不要把「镜像推送成功」等同于「沙盒可用」。GPU 驱动注入、systemd、桌面会话、端口、探针、磁盘和仓库网络任何一项不满足，最终实例都会启动失败。

---

## 2. 推荐原则

### 2.1 优先增加派生层，不要重做基础镜像

初始镜像已经包含 GPU 图形栈、Ubuntu、GNOME、systemd、OSWorld Server、envd 等复杂组件时，推荐：

```dockerfile
ARG BASE_IMAGE
FROM ${BASE_IMAGE}

USER root

COPY assets/ /opt/my-extension/
COPY scripts/ /usr/local/bin/

RUN chmod 0755 /usr/local/bin/my-start-script.sh \
    && /opt/my-extension/install.sh
```

优势：

- 复用基础镜像层；
- 构建更快；
- 更新内容容易审计；
- 回滚只需要换回旧 tag；
- 不容易破坏 GPU 和桌面环境。

除非确实要替换基础系统，不要在派生镜像中重新安装 NVIDIA 驱动、Xorg、GNOME 或 systemd。

### 2.2 新建 tag 和模板名，不覆盖正在使用的版本

推荐命名：

```text
基础镜像：osworld-suite:3.0
派生镜像：osworld-suite:3.0-<feature>-v1
模板名：  osworld-suite-<feature>-v1
```

不要直接覆盖原 tag，也不要直接修改正在被其他人使用的 SandboxSet 镜像。修改现有模板会触发重建，可能影响存量预热池或正在使用的实例。

### 2.3 尽量保留原镜像启动契约

制作前先记录：

```bash
docker image inspect "$BASE_IMAGE"   --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} User={{json .Config.User}}'

docker history --no-trunc "$BASE_IMAGE"
```

重点确认：

- 原始 ENTRYPOINT / CMD；
- 默认用户；
- systemd 是否作为 PID 1；
- 桌面用户及 HOME；
- DISPLAY 和 XAUTHORITY；
- OSWorld、envd、noVNC 等服务的启动方式；
- 健康检查脚本。

如果初始镜像依赖 /sbin/init，派生镜像不要随意改成 bash 或自己的守护进程。否则镜像虽然能启动容器，但桌面和服务都不会起来。

---

## 3. 构建前盘点初始镜像

建议先运行一次基础镜像：

```bash
docker run --rm -it   --privileged   --gpus all   --shm-size=2g   "$BASE_IMAGE"   bash
```

如果基础镜像必须由 systemd 启动，可使用适合当前构建机的 systemd 容器参数，或直接在目标沙盒环境做运行时验收。

需要记录以下信息：

```bash
id
cat /etc/os-release
python3 --version
node --version || true
uv --version || true

command -v nvidia-smi || true
command -v blender || true
command -v /sbin/init || true

find /usr/local/bin -maxdepth 1 -type f | sort
systemctl list-unit-files --type=service 2>/dev/null | head

ss -lnt
df -h /
df -h /dev/shm
```

OSWorld 类基础镜像通常还要确认：

```text
49983  envd
5000   OSWorld API
5910   noVNC
8080   VLC HTTP
9222   Chrome CDP
32000  tunnel
```

端口是否真正有服务，以镜像实际情况为准，不要只看 Dockerfile 的 EXPOSE。

---

## 4. Dockerfile 模板

下面是一个保守的派生镜像模板：

```dockerfile
# syntax=docker/dockerfile:1.7

ARG BASE_IMAGE
FROM ${BASE_IMAGE}

USER root

ENV DEBIAN_FRONTEND=noninteractive

# 只复制本次新增内容。
COPY --chmod=0755 scripts/ /usr/local/bin/
COPY assets/ /opt/my-extension/

# 安装过程必须可重复执行，并清理临时文件。
RUN set -eux; \
    /opt/my-extension/install.sh; \
    rm -rf /tmp/* /var/tmp/*

# 如果 GUI 软件由 ga 用户使用，确保文件权限正确。
RUN set -eux; \
    if id ga >/dev/null 2>&1; then \
      chown -R ga:ga /opt/my-extension; \
    fi

# 不覆盖原镜像 ENTRYPOINT/CMD，除非已确认必须这样做。
```

构建目录示例：

```text
image/
├── Dockerfile
├── assets/
│   ├── README.md
│   └── ...
└── scripts/
    ├── install.sh
    ├── healthcheck-extension.sh
    └── start-my-service.sh
```

### GUI 应用注意事项

当前 Linux GPU 桌面镜像常见运行用户是 ga：

```bash
export HOME=/home/ga
export DISPLAY=:1
export XAUTHORITY=/home/ga/.Xauthority
```

GUI 程序、Blender addon、FreeCAD 配置等应安装到正确用户目录，并保持 uid/gid 一致。

不要只验证进程存在，还要验证窗口真的出现在桌面会话中。

---

## 5. 构建镜像

推荐启用 BuildKit：

```bash
export DOCKER_BUILDKIT=1

BASE_IMAGE='mirrors.tencent.com/linux-gpu/linux-gpu:osworld-suite-3.0'
TARGET_IMAGE='mirrors.tencent.com/linux-gpu/linux-gpu:osworld-suite-3.0-myfeature-v1'

docker build   --build-arg BASE_IMAGE="$BASE_IMAGE"   -t "$TARGET_IMAGE"   ./image
```

构建完成后记录：

```bash
docker image inspect "$TARGET_IMAGE"   --format 'ID={{.Id}} Size={{.Size}} RepoDigests={{json .RepoDigests}}'

docker history "$TARGET_IMAGE"
```

### 大镜像建议

- 不要无意义地 --squash，否则会失去基础层复用能力；
- 大文件尽量集中在稳定层，频繁变化的脚本放到最上层；
- 使用 .dockerignore 排除源码仓库、缓存、日志和产物；
- 不要在一层中先复制大文件、后删除，大文件仍会留在历史层；
- 构建机磁盘需要同时容纳基础层、解压层、构建缓存和目标层；
- 发布时记录完整 digest，不要只记录 tag。

---

## 6. 推送镜像与仓库选择

### 6.1 OpenKruise/E2B SandboxSet 路径

当前集群实测使用过：

```text
mirrors.tencent.com/linux-gpu/linux-gpu:<tag>
ccr.ccs.tencentyun.com/<namespace>/<repo>:<tag>
```

示例：

```bash
docker login mirrors.tencent.com
docker push "$TARGET_IMAGE"

docker pull "$TARGET_IMAGE"
docker image inspect "$TARGET_IMAGE"
```

企业版 TCR（*.tencentcloudcr.com）能否使用取决于目标 EKS/VPC 是否配置内网访问。没有 VPC 接入且沙盒无公网出口时，常见错误是拉 manifest 超时，而不是鉴权失败。

### 6.2 腾讯 AGS Custom Tool 路径

AGS Custom Tool 中镜像仓库类型需要和地址匹配：

- CCR：ImageRegistryType: personal
- 企业版 TCR：ImageRegistryType: enterprise
- 私有企业 TCR 通常还需要有拉取权限的 RoleArn

mirrors.tencent.com 不是 TCR 实例地址，不要把 TCR 的 RoleArn 和 registry type 直接套到该地址。

---

## 7. 镜像基础验收

### 7.1 静态检查

```bash
docker image inspect "$TARGET_IMAGE"
docker history "$TARGET_IMAGE"

docker run --rm "$TARGET_IMAGE"   bash -lc '
    set -e
    test -x /usr/local/bin/my-start-script.sh
    test -d /opt/my-extension
    python3 --version
  '
```

### 7.2 GPU 运行时检查

在有 NVIDIA Container Toolkit 的构建机上：

```bash
docker run --rm   --privileged   --gpus all   --shm-size=2g   "$TARGET_IMAGE"   bash -lc '
    nvidia-smi -L
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
  '
```

通常不要把宿主 NVIDIA 驱动烤进镜像；驱动由运行时注入，镜像保留所需用户态库。

### 7.3 服务检查

如果镜像由 systemd 启动，至少验证：

```bash
systemctl is-system-running || true
systemctl --failed
ss -lnt
journalctl -b --no-pager -n 200
```

OSWorld 镜像可验证：

```bash
curl -fsS http://127.0.0.1:5000/platform
curl -fsS http://127.0.0.1:5000/screenshot -o /tmp/screenshot.png

curl -fsS -X POST http://127.0.0.1:5000/execute   -H 'Content-Type: application/json'   -d '{"command":["bash","-lc","whoami; nvidia-smi -L"],"shell":false}'
```

判断 /execute 成败应看返回体的 returncode，不要只看 status。

### 7.4 GPU 图形渲染检查

```bash
cat /run/gym-anything/render-backend
# 期望 nvidia

DISPLAY=:1 XAUTHORITY=/home/ga/.Xauthority   glxinfo -B | grep -E 'OpenGL vendor|OpenGL renderer|OpenGL version'
```

必须确认 renderer 是 NVIDIA GPU，而不是 llvmpipe。

---

## 8. 注册为 OpenKruise/E2B 预热模板

这是当前 cls-redacted03 集群使用的方式。

### 8.1 为新镜像创建独立 SandboxSet

```yaml
apiVersion: agents.kruise.io/v1alpha1
kind: SandboxSet
metadata:
  name: osworld-suite-myfeature-v1
  namespace: default
  labels:
    app.kubernetes.io/name: osworld-suite-myfeature-v1
spec:
  replicas: 1
  scaleStrategy: {}
  template:
    metadata:
      annotations:
        eks.tke.cloud.tencent.com/eklet-version: nvidia-580-open
        eks.tke.cloud.tencent.com/gpu-type: t4
        eks.tke.cloud.tencent.com/pod-resource: '{"disk":{"size":200}}'
        eks.tke.cloud.tencent.com/recreate-timeout-pod: 'false'
        eks.tke.cloud.tencent.com/use-image-cache: auto
        eks.tke.cloud.tencent.com/resource-labels: '{"platform":"platform-redacted","planProductId":"product-redacted"}'
      labels:
        app.kubernetes.io/name: osworld-suite-myfeature-v1
        k8s-app: osworld-suite-myfeature-v1
        qcloud-app: osworld-suite-myfeature-v1
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
            - matchExpressions:
              - key: kubernetes.io/hostname
                operator: In
                values:
                - gpu-node-redacted-01
      automountServiceAccountToken: false
      containers:
      - name: demo
        image: mirrors.tencent.com/linux-gpu/linux-gpu:osworld-suite-3.0-myfeature-v1
        imagePullPolicy: IfNotPresent
        env:
        - name: RENDER_BACKEND
          value: auto
        - name: NVIDIA_VISIBLE_DEVICES
          value: all
        - name: NVIDIA_DRIVER_CAPABILITIES
          value: compute,utility,graphics,display,video
        ports:
        - {containerPort: 49983, name: envd,       protocol: TCP}
        - {containerPort: 5910,  name: novnc,      protocol: TCP}
        - {containerPort: 5000,  name: osworld,    protocol: TCP}
        - {containerPort: 32000, name: tunnel,     protocol: TCP}
        - {containerPort: 8080,  name: vlc-http,   protocol: TCP}
        - {containerPort: 9222,  name: chrome-cdp, protocol: TCP}
        readinessProbe:
          exec:
            command:
            - /bin/sh
            - -ec
            - |
              test "$(cat /run/gym-anything/render-backend)" = nvidia
              nvidia-smi -L >/dev/null
              /usr/local/bin/healthcheck-upstream-systemd-osworld.sh
          initialDelaySeconds: 5
          periodSeconds: 5
          timeoutSeconds: 4
          failureThreshold: 120
        resources:
          requests:
            cpu: '8'
            memory: 16Gi
            nvidia.com/gpu: '1'
          limits:
            cpu: '32'
            memory: 32Gi
            nvidia.com/gpu: '1'
        securityContext:
          privileged: true
          capabilities:
            add: [SYS_RESOURCE]
        volumeMounts:
        - mountPath: /dev/shm
          name: dshm
      restartPolicy: Always
      dnsPolicy: ClusterFirst
      tolerations:
      - effect: NoSchedule
        key: eks.tke.cloud.tencent.com/eklet
        operator: Exists
      volumes:
      - name: dshm
        emptyDir:
          medium: Memory
          sizeLimit: 2Gi
```

关键项：

- **磁盘 200 GiB**：大型桌面镜像解压后可能接近或超过 100 GB；
- **image cache**：避免每个预热实例重新拉几十 GB；
- **privileged**：systemd、桌面和部分嵌套能力依赖该配置；
- **GPU request/limit**：两边都要声明；
- /dev/shm：桌面和 3D 软件对共享内存敏感；
- **readiness**：同时检查渲染后端、GPU 和上游服务。

首次镜像拉取发生在容器启动前，Pod 通常处于 ContainerCreating；readiness probe 的失败预算主要覆盖容器和 systemd 启动阶段，不是镜像下载时间。

### 8.2 应用并观察

```bash
kubectl apply -f osworld-suite-myfeature-v1-sandboxset.yaml

kubectl get pods   -n default   -l app.kubernetes.io/name=osworld-suite-myfeature-v1   -w
```

查看事件：

```bash
kubectl get events -n default   --field-selector "involvedObject.name=${POD_NAME:?请配置本次目标 Pod 名称}"   --sort-by=.lastTimestamp
```

确认：

```bash
kubectl get sandboxset osworld-suite-myfeature-v1 -n default
# AVAILABLE 应达到预期值

curl -H "X-API-KEY: $E2B_API_KEY"   "$E2B_API_URL/templates"
# 应出现 osworld-suite-myfeature-v1，状态 ready
```

---

## 9. 注册为腾讯 AGS Custom Tool

如果不是使用 OpenKruise SandboxSet，而是让腾讯 AGS 控制面直接创建 Tool，可使用 Nexus 的 AGSRuntimeProvider。

示例：

```python
import os
from nexus.runtime.providers.ags import AGSRuntimeProvider

provider = AGSRuntimeProvider(
    secret_id=os.environ["AGS_SECRET_ID"],
    secret_key=os.environ["AGS_SECRET_KEY"],
    region="ap-guangzhou",
    domain="ap-guangzhou.tencentags.com",
    role_arn=os.environ["AGS_ROLE_ARN"],
    request_timeout=3600,
    tool_ready_timeout=3600,
    instance_ready_timeout=3600,
)

runtime = await provider.acquire(
    "main",
    provision_mode="control_plane",
    runtime_kind="osworld",
    launch_mode="native",
    interface_mode="nexus",
    tool_type="custom",
    tool_name="osworld-suite-myfeature-v1",
    tool_strategy="ensure_custom",
    delete_tool_on_release=False,
    custom_configuration={
        "Image": "hy-llm.tencentcloudcr.com/<namespace>/<repo>:<tag>",
        "ImageRegistryType": "enterprise",
        "Command": ["/sbin/init"],
        "Ports": [
            {"Name": "envd", "Port": 49983, "Protocol": "TCP"},
            {"Name": "novnc", "Port": 5910, "Protocol": "TCP"},
            {"Name": "osworld", "Port": 5000, "Protocol": "TCP"},
            {"Name": "tunnel", "Port": 32000, "Protocol": "TCP"},
            {"Name": "vlc-http", "Port": 8080, "Protocol": "TCP"},
            {"Name": "chrome-cdp", "Port": 9222, "Protocol": "TCP"},
        ],
        "Probe": {
            "HttpGet": {"Path": "/platform", "Port": 5000, "Scheme": "HTTP"},
            "ReadyTimeoutMs": 30000,
            "ProbeTimeoutMs": 3000,
            "ProbePeriodMs": 2000,
            "SuccessThreshold": 1,
            "FailureThreshold": 100,
        },
        "Resources": {
            "CPU": "8",
            "Memory": "16Gi",
            "Storage": "20Gi",
        },
    },
)
```

注意：

- Command 必须启动镜像真正需要的 init；systemd 镜像常见为 /sbin/init；
- 探针路径必须匹配镜像实际协议，OSWorld 可用 /platform 或镜像已验证的路径；
- ReadyTimeoutMs、FailureThreshold 等受 AGS API 上限约束；
- AGS 的 Storage 是 Tool 的可写存储配置，不等同于 SandboxSet 的 EKS 根盘注解，不能机械照抄；
- Tool 的镜像在创建时固化；同名 Tool 已存在但镜像不同，应换 Tool 名、删除旧 Tool，或显式复用已有 Tool；
- Tool 和实例的释放策略要分开考虑，避免测试失败后残留 Tool 或实例。

---

## 10. 最终沙盒验收

无论采用哪种注册路径，都建议执行以下验收。

### 10.1 基础信息

```bash
whoami
hostname
nproc
free -h
df -h /
df -h /dev/shm
cat /etc/os-release
```

### 10.2 GPU 与图形栈

```bash
nvidia-smi -L
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
cat /run/gym-anything/render-backend
DISPLAY=:1 XAUTHORITY=/home/ga/.Xauthority glxinfo -B
```

### 10.3 OSWorld API

```bash
curl -fsS http://127.0.0.1:5000/platform
curl -fsS http://127.0.0.1:5000/screenshot -o /tmp/screenshot.png
file /tmp/screenshot.png
```

### 10.4 目标软件

按镜像目标验证：

```bash
blender --version
/opt/node20/bin/node --version || true
test -d /opt/mcp || true
ss -lnt
```

对于 Blender，建议至少做一次真实出图：

```bash
export HOME=/home/ga
export DISPLAY=:1
export XAUTHORITY=/home/ga/.Xauthority

blender -b --python /tmp/render-smoke.py
file /tmp/render-smoke.png
```

不要只检查 blender --version；能够启动不代表材质、渲染后端和文件输出正常。

---

## 11. 发布与回滚

发布时记录：

```text
基础镜像及 digest：
目标镜像及 digest：
构建日期：
新增层大小：
模板/Tool 名称：
GPU 类型：
根盘或可写盘：
readiness 路径：
验收沙盒 ID：
验收结果：
回滚 tag：
```

回滚原则：

- 保留旧镜像 tag 和旧模板；
- 新模板先以 replicas: 1 小流量预热；
- 新模板验收完成后再扩大 replicas；
- 出问题时停止新模板，不要修改或删除仍在承载任务的旧模板；
- 清理前确认实例归属，避免删除其他人的沙盒。

---

## 12. 常见故障

| **现象** | **常见原因** | **处理** |
| - | - | - |
| Pod 长时间 ContainerCreating | 大镜像正在拉取或仓库不可达 | 查看 Pod events，区分 Pulling、超时和鉴权 |
| ImagePullBackOff | tag、凭证、registry 类型或网络错误 | 在目标网络验证 manifest，可检查 TCR VPC 内网接入 |
| 根盘不足 | 镜像解压体积远大于压缩体积 | SandboxSet 提高 pod-resource.disk.size |
| 容器启动但服务全没起来 | 覆盖了原 CMD / ENTRYPOINT | 恢复原启动契约，systemd 镜像用正确 PID 1 |
| readiness 一直失败 | 探针路径、用户、DISPLAY 或启动时间错误 | 容器内手工执行完整 readiness 命令 |
| nvidia-smi 不存在或无设备 | 未申请 GPU、运行时未注入驱动 | 检查 request/limit、GPU 类型和节点 |
| renderer 是 llvmpipe | 图形栈没有连接 NVIDIA | 检查 capabilities、Xorg、render backend |
| GUI 程序 Cannot open display | DISPLAY/XAUTHORITY/用户错误 | 使用桌面用户及 :1、正确 Xauthority |
| OSWorld 根路径返回 404 | 根路径没有路由，可能是正常现象 | 检查 /platform、/screenshot、/execute |
| envd 返回 401 | envd 需要 token，可能是正常现象 | 通过 SDK 或正确 Header 验证 |
| AGS Tool 启动超时 | 镜像预缓存、Command、Probe 或 Storage 错误 | 分阶段检查 Tool 状态、实例状态和探针 |
| 改 tag 但仍跑旧镜像 | 同名 AGS Tool 的镜像已固化 | 换 Tool 名或重建 Tool |
| 模板创建后 Sandbox.create() 卡住 | 预热池无空闲实例 | 等控制器补池或增加 replicas |

---

## 13. 发布检查清单

### 镜像

-  基础镜像使用明确 tag，最好同时记录 digest
-  未覆盖未知的 ENTRYPOINT/CMD
-  未把真实凭证写入镜像
-  新增文件权限和用户归属正确
-  构建层中没有无用大文件
-  镜像已推送并能从目标网络拉取

### GPU/桌面

-  nvidia-smi -L 成功
-  render backend 为 nvidia
-  OpenGL renderer 不是 llvmpipe
-  DISPLAY 和 XAUTHORITY 正确
-  截图分辨率和内容正常
-  目标 3D 软件完成一次真实任务

### 服务

-  systemd/启动进程正常
-  OSWorld API 可用
-  envd/noVNC/tunnel 等所需端口正确
-  readiness 在冷启动下可以通过
-  长驻服务不会因请求结束被清理

### 发布

-  使用新 tag
-  使用新 SandboxSet/Tool 名
-  先预热 1 个实例
-  模板出现在 /templates 且状态 ready
-  实际 claim 沙盒成功
-  测试完成后释放实例
-  保留旧版本回滚入口

## 参数获取与验证范围

- 本次内容与链接核对日期：2026-10-26。文中明确注明的历史实测日期、软件版本和耗时仍对应当时的环境。
- 模板、Tool、镜像、账号和构建路径从所在环境的控制台或资产登记表获取。包含 `redacted` 的历史资源编号与路径仍为示例，不代表当前可用资源。
- 本轮完成代码、文档和示例语法核对，未重新运行当前账号下的沙盒、GPU 任务或模型任务；实机验收应记录模板、实例、代码版本、结果和清理状态。
- [原始资料与历史记录](https://iwiki.woa.com/p/4043851514)。


