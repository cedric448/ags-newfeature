适用范围：通过 OpenKruise／E2B 兼容集群创建 Linux GPU 桌面沙盒，并使用 OSWorld HTTP 与 MCP 接口。

本文保留 `mirrors.tencent.com/linux-gpu/linux-gpu:osworld-suite-3.0-mcp` 的配置与 2026-09-17 验收记录。运行前从集群维护方取得当前网关、模板和权限；下文涉及软件、GPU 和耗时的实测数据属于该历史镜像环境。

历史实机验收日期：**2026-09-17**，当时记录了预热池创建、GPU／NVIDIA 渲染、OSWorld 接口及 Blender MCP 检查。**2026-10-26** 仅重新核对代码与文档，没有将这些结果重新标为当前实测。

这个镜像相比 osworld-suite-3.0 的唯一区别：**多打了一层 MCP 全家桶**（Blender  FreeCAD     
Unreal  Unity  Godot  KiCAD  Playwright 共 7 套 MCP server）。底下的系统、驱动、    
UE 5.8.1、Blender 4.5.3 完全共享。

|  | **osworld-suite-3.0** | **osworld-suite-3.0-mcp（本文）** |
| - | - | - |
| digest | sha256:52bc17b4… | sha256:f89feeee… |
| 层数 / 大小 | 67 层 / 42.71 GB | 68 层 / 43.15 GB |
| MCP | 无（需自己装） | **已烤进镜像** |

多出的那一层是 sha256:b6b56b3a…（约 0.44 GB），内容为 /opt/mcp/、 /usr/local/bin/start-*-mcp.sh、/usr/local/share/blender-mcp/、预置的 uv wheel 缓存， 以及已启用的 Blender addon。

客户端选择：本文的固定网关配置对应 `feat/uda-multi-family` 提交 `8bbd1fdf61`。该远端版本已经包含 `api_url`／`sandbox_url` 与端口路由请求头；`main` 提交 `6cdeab9ec4` 不包含同一套 AGS 固定网关实现。见 [AGS provider](https://git.woa.com/nexus-agent/nexus/blob/8bbd1fdf61aa7f73121a5dd4e0c1d89391794236/nexus/runtime/providers/ags/provider.py) 和第 2.1 节。

---

## 0. 前置：凭证与地址

```bash
# 从当前集群维护方取得并在执行环境配置以下值。
: "${E2B_API_KEY:?请配置自己的集群 API Key}"
: "${E2B_API_URL:?请配置控制面完整 URL}"
: "${E2B_SANDBOX_URL:?请配置固定访问网关完整 URL}"
: "${E2B_DOMAIN:?请配置 provider 所需域名或主机标识}"
: "${E2B_TEMPLATE:?请配置已注册且就绪的模板名}"
# 仅在集群使用非标准 e2b_ 格式的 Key 时按集群要求设置。
export E2B_VALIDATE_API_KEY=false
```

自检（不创建沙盒，只验证 key 有效）：

```bash
curl -s -H "X-API-KEY: $E2B_API_KEY" "$E2B_API_URL/templates"
```

SDK：

```bash
python3 -m venv .venv && source .venv/bin/activate
# 复现 2026-09-17 的 SDK 基线；升级前核对集群兼容性。
python -m pip install 'e2b==2.45.1' 
```

集群操作还需要 kubeconfig（仅第 1 步注册模板时用到，日常创建沙盒不需要）。

---

## 1. 注册模板（管理员操作，一次性）

Sandbox.create() 只能从**已注册且已预热**的模板里 claim 实例。新镜像必须先建一个

SandboxSet，控制器才会预热 pod 并把模板注册进 /templates。

### 1.1 为什么要新建，而不是改现有的

不要直接把现有 linux-gpu-template-redacted-03 的 image 改成 -mcp tag —— 那会触发滚动重建，

把正在被别人使用的沙盒全部干掉。**新建一个独立的 SandboxSet**，两者互不影响。

### 1.2 YAML

保存为 linux-gpu-template-redacted-01-sandboxset.yaml：

```yaml
apiVersion: agents.kruise.io/v1alpha1
kind: SandboxSet
metadata:
  name: linux-gpu-template-redacted-01
  namespace: default
  labels:
    app.kubernetes.io/name: linux-gpu-template-redacted-01
spec:
  replicas: 1                      # 预热几台空闲实例, 按需调整
  scaleStrategy: {}
  template:
    metadata:
      annotations:
        eks.tke.cloud.tencent.com/eklet-version: nvidia-580-open
        eks.tke.cloud.tencent.com/gpu-type: t4
        # 镜像 43GB, 磁盘必须从默认提到 200Gi
        eks.tke.cloud.tencent.com/pod-resource: '{"disk":{"size":200}}'
        eks.tke.cloud.tencent.com/recreate-timeout-pod: 'false'
        eks.tke.cloud.tencent.com/resource-labels: '{"platform":"platform-redacted","planProductId":"product-redacted"}'
        # 必须有, 否则大镜像每次都全量拉
        eks.tke.cloud.tencent.com/use-image-cache: auto
      labels:
        app.kubernetes.io/name: linux-gpu-template-redacted-01
        k8s-app: linux-gpu-template-redacted-01
        qcloud-app: linux-gpu-template-redacted-01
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
        image: mirrors.tencent.com/linux-gpu/linux-gpu:osworld-suite-3.0-mcp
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
          failureThreshold: 120       # 43GB 镜像拉取慢, ~10min 预算
          initialDelaySeconds: 5
          periodSeconds: 5
          successThreshold: 1
          timeoutSeconds: 4
        resources:
          limits:   {cpu: '32', memory: 32Gi, nvidia.com/gpu: '1'}
          requests: {cpu: '8',  memory: 16Gi, nvidia.com/gpu: '1'}
        securityContext:
          privileged: true
          capabilities:
            add: [SYS_RESOURCE]
        volumeMounts:
        - {mountPath: /dev/shm, name: dshm}
      dnsPolicy: ClusterFirst
      restartPolicy: Always
      tolerations:
      - {effect: NoSchedule, key: eks.tke.cloud.tencent.com/eklet, operator: Exists}
      volumes:
      - name: dshm
        emptyDir: {medium: Memory, sizeLimit: 2Gi}
```

三个**不能省**的地方：

- pod-resource 磁盘 200Gi —— 镜像解压后接近 100GB，默认磁盘装不下
- use-image-cache: auto —— 没有它每次起 pod 都全量拉 43GB
- readinessProbe.failureThreshold: 120 —— 默认值等不到镜像拉完就判失败

### 1.3 创建并等待就绪

```bash
kubectl apply -f linux-gpu-template-redacted-01-sandboxset.yaml

# 等 pod ready（首次拉镜像约 26 分钟，之后走缓存会快很多）
kubectl get pods -n default -l app.kubernetes.io/name=linux-gpu-template-redacted-01 -w
```

**首次拉取实测 26 分钟**（43.2 GB / 68 层）。注意一个反直觉的点：本 tag 与

osworld-suite-3.0 共享 67/68 层，但 EKS 的镜像缓存是**按 tag** 建的，所以即便节点上已有

旧 tag 的全部层，首拉仍走全量。事件里会看到 ImageCacheUsed imc-redacted002 之后依然在

Pulling，这是正常的。拉完后会自动生成该 tag 的缓存（ImageCacheCreated aimc-xxxxx），

之后再起同 tag 的 pod 就快了。

进度观察：

```bash
kubectl get events -n default \
  --field-selector "involvedObject.name=${POD_NAME:?请配置本次目标 Pod 名称}" \
  --sort-by=.lastTimestamp \
  -o custom-columns='TIME:.lastTimestamp,REASON:.reason,MSG:.message'
```

确认就绪 + 模板已注册：

```bash
kubectl get sandboxset linux-gpu-template-redacted-01 -n default
# AVAILABLE 应为 1

curl -s -H "X-API-KEY: $E2B_API_KEY" "$E2B_API_URL/templates"
# 列表里应出现 linux-gpu-template-redacted-01 ... ready
```

---

## 2. 创建沙盒

模板注册好之后，日常创建就是一行，**不需要 kubeconfig**：

```python
import os
from e2b import Sandbox

API = os.environ["E2B_API_URL"]
GW = os.environ["E2B_SANDBOX_URL"]
KEY = os.environ["E2B_API_KEY"]

sbx = Sandbox.create(
    template=os.environ["E2B_TEMPLATE"],
    api_key=KEY, api_url=API, sandbox_url=GW,
    validate_api_key=False, # 本集群 admin key 不是官方 e2b_... 格式
    timeout=10800,          # 沙盒存活秒数
    request_timeout=300,
)
sid = sbx.sandbox_id
print(sid, sbx.get_info().state)
```

池子有货时通常 **0.2 秒左右**返回（实测 0.17–0.25 秒），不是冷启动。sandbox_id 形如

default--linux-gpu-template-redacted-01-xxxxx，后续所有操作都要带它。

沙盒被 claim 后离开预热池，控制器会自动补一台新的 —— 所以 kubectl get pods 看到的数量

会多于 replicas，这是正常的。

池子空了会卡到超时。这不是参数问题，等预热补上重试，或调大 replicas。

### 2.1 使用 Nexus 的 AGS provider

以下运行时配置对应已核对的远端提交 `8bbd1fdf61`；先按第 0 节准备网关与模板参数。

```yaml
runtime_provider_name: ags
runtime_provider_config:
  api_key: ${oc.env:E2B_API_KEY}
  domain: ${oc.env:E2B_DOMAIN}
  api_url: ${oc.env:E2B_API_URL}
  sandbox_url: ${oc.env:E2B_SANDBOX_URL}
  interface_mode: nexus
  osworld_cdp_proxy_mode: "off"
  request_timeout: 300
  instance_ready_timeout: 120

runtime_configs:
  main:
    provision_mode: template
    runtime_kind: osworld
    template: ${oc.env:E2B_TEMPLATE}
    timeout: 10800
```

对应 Python 调用：

```python
import os
from nexus.runtime.providers.ags import AGSRuntimeProvider

provider = AGSRuntimeProvider(
    api_key=os.environ["E2B_API_KEY"],
    template=os.environ["E2B_TEMPLATE"],
    domain=os.environ["E2B_DOMAIN"],
    api_url=os.environ["E2B_API_URL"],
    sandbox_url=os.environ["E2B_SANDBOX_URL"],
    osworld_cdp_proxy_mode="off",
)
runtime = await provider.acquire(
    "main", runtime_kind="osworld", provision_mode="template"
)
```

补丁只在 template + osworld 中启用 sandbox_url。其他 runtime 类型以及 control_plane 模式继续使用原有 AGS 寻址方式，不改变既有沙盒逻辑。

以下第 2.1 节的错误复现记录对应修复前的旧提交，用于解释固定网关适配的原因；新接入直接使用上面的配置。

#### 历史故障：创建成功后，旧版数据面寻址失败

feat/uda-multi-family 的 AGS provider **确实有创建本集群这种 Linux GPU 沙盒的能力** —— provision_mode='template' 这条路就是给 E2B 兼容集群准备的，它调的就是 §2 那个 Sandbox.create()。把三段拆开实测，界限非常清楚：

| **阶段** | **代码位置** | **实测结果** |
| - | - | - |
| ① 创建沙盒 | _create_template_sandbox() → Sandbox.create() | ✅ **成功**，拿到 default--linux-gpu-template-redacted-01-instance-redacted-01 state=running |
| ② 组装 handle | _acquire_template_runtime() → AGSInstanceHandle(...) | ✅ 成功（只是拼了个错的域名，此时还不报错） |
| ③ 就绪探测 / 数据面 | _create_runtime() → AGSRawOSWorldRuntime | ❌ **300 秒超时失败** |

③ 的原始报错（实测，非推测）：

```text
TimeoutError: AGS OSWorld runtime not ready:
  instance_id=default--linux-gpu-template-redacted-01-instance-redacted-02 port=5000 path=/screenshot after 300s:
  ClientConnectorDNSError: Cannot connect to host
  5000-default--linux-gpu-template-redacted-01-instance-redacted-02.192.0.2.10:443
  ssl:default [Name or service not known]
```

补丁前的准确说法是：**沙盒能被 nexus 创建出来，但 nexus 自己连不回去**，acquire() 在最后一步 抛异常，并且异常处理里会 sandbox.kill() 把刚建好的沙盒销毁。净效果 = 白占一次 GPU 配额。

>  副作用提醒：失败前它已经从预热池 claim 掉了一个实例。我实测时连跑几次，把
>
>  linux-gpu-template-redacted-01 池子抽空，后续 claim 直接报
>
>  failed to claim sandbox: ... pick sandbox failures: [... connection refused ...]。
>
>  要复现这个实验请控制次数，并等控制器补池（约 2~3 分钟）。

补丁前 provider 需要依赖环境变量覆盖控制面地址；当前补丁也允许直接传入构造参数：

```bash
export E2B_API_URL='http://192.0.2.10'   # 必须
export E2B_VALIDATE_API_KEY=false             # 必须
```

- E2B_API_URL：旧版 _create_template_sandbox() 的 payload 里只传 domain，不传 `api_url`。当前补丁已支持 `AGSRuntimeProvider(api_url=...)`。未使用补丁时，e2b SDK 的 `ConnectionConfig` 会把控制面拼成 `https://api.{domain}`，即 `https://api.192.0.2.10` —— 同样是 NXDOMAIN。只有 `E2B_API_URL` 这个环境变量能覆盖它。
- E2B_VALIDATE_API_KEY：SDK 2.45.1 会校验 key 格式，本集群的 key 不是 e2b_+hex 形式， 不关掉会直接抛 `AuthenticationException: Invalid API key format: expected "e2b_" followed by hex characters`。 

E2B_SANDBOX_URL 能让 e2b SDK 使用固定网关。当前补丁也支持通过 AGSRuntimeProvider(sandbox_url=...) 显式配置，并让 Nexus 数据面请求使用同一网关。

#### 历史原因：旧版泛域名拼接不适用固定网关

nexus 的 AGS 数据面地址由 AGSInstanceHandle.url() 拼出来，格式是**泛域名**：

```python
# nexus/runtime/providers/ags/handle.py  @ feat/uda-multi-family
def host(self, port): return f'{port}-{self.instance_id}.{self.domain}'
def url(self, port, path=''): return f'https://{self.host(port)}{normalized_path}'
```

传入 domain='192.0.2.10' 后拼出来的是：

```text
https://5000-default--linux-gpu-template-redacted-01-xxxxx.192.0.2.10
```

而本集群是**裸 IP，没有配泛域名**，这个主机名解析不了。两条路径对比实测：

```bash
# nexus 风格 URL
curl -X POST "http://5000-default--linux-gpu-template-redacted-01-xxxxx.192.0.2.10/execute" ...
# → exit 6 (Could not resolve host)

# 原生 SDK 风格：裸 IP + 路由 header
curl -X POST http://192.0.2.10:7788/execute \
  -H "e2b-sandbox-id: default--linux-gpu-template-redacted-01-xxxxx" \
  -H "e2b-sandbox-port: 5000" ...
# → HTTP 200
```

AGSRawOSWorldRuntime 的 **5 个端口映射全部**走 handle.url() （server_port  chromium_port  vnc_port  vlc_port  tunnel_port），没有例外， 所以不存在「只有某个端口受影响」的可能。

当前修复给 AGSInstanceHandle 增加了固定 gateway_url，并由 OSWorld 专用 runtime 按请求端口 添加路由 header。于是创建、就绪探测、命令、文件、截图、CDP 和 tunnel 都能走固定网关； 未配置 sandbox_url 时，仍走原来的 AGS 泛域名路径。

### 2.2 已核对的分支与历史差异

2026-10-26 核对：`feat/uda-multi-family`（`8bbd1fdf61`）已含固定网关；`main`（`6cdeab9ec4`）仍无同一实现。下方保留 2026-09-17 比较表，列名已标为历史版本。

```text
失败复现   feat/uda-multi-family              c5c384691 (2026-09-08)
最新复核   feat/uda-multi-family              15ba434ae (2026-09-17)
对照分支   feat/uda-multi-family-blender-gpu  8eb27b183 (2026-08-24)
共同祖先   682590257
```

下表记录的是 2026-09-17 的分支比较。原文所述“远端尚未回流”已不适用于当前 `feat/uda-multi-family`；当时的本地修改随后进入了已核对的远端代码。

| **适配点** | 历史远端（2026-09-17） | 历史本地补丁（2026-09-17） | 历史 blender-gpu 分支 |
| - | - | - | - |
| 固定网关 + 路由 header | 无 | **有，仅** template + osworld | 无 |
| handle.scheme 字段 | 无，硬编码 https:// | 未引入（固定网关直接带 scheme） | 有，可设 'http' |
| template 模式镜像 override | 无 | 无 | 有（_template_sandbox_extras） |
| python3 无 python shim 处理 | 无 | 无 | 有（osworld.py） |
| 桌面镜像 artifacts 适配 | 无 | 无 | 有（bridge/artifacts.py） |

当时对 blender-gpu 的逐项比较用于解释实现选择。当前功能请核对上方固定提交，不把这张历史表当作现行功能列表。

### 2.3 实现说明与历史验证

实现包含：

1. template 创建/重连时透传 api_url 与 sandbox_url；
2. OSWorld 的固定网关请求按端口附加 e2b-sandbox-id / e2b-sandbox-port；
3. HTTP、文件、截图、CDP 与 tunnel 使用相同路由规则；
4. 非 template + osworld 组合不会启用固定网关，仍走原有 AGS 路径；
5. 不配置 sandbox_url 时，原腾讯 AGS 泛域名和 X-Access-Token 行为不变。

历史验收记录报告相关 AGS 单测 124 passed，以及创建／重连、命令、截图与释放链路。原记录引用的本机脚本路径不作为当前入口；新接入使用第 2.1 节示例，另行记录实机结果。

### 2.4 nexus 的 mcp_apps（按软件名注册 MCP）与本镜像的落差

feat/uda-multi-family（c5c384691 起已包含，最新复核到 15ba434ae）带来了一个 和本镜像高度相关的特性：**在 rollout config 里写软件名，自动把对应 MCP server 注册给 Claude Code**，不用手写每个 server 的 command / args。

```yaml
agent_name: claude_code_native_bridge     # ← 必须是这个 agent
agent_config:
  mcp_apps:
    - blender
```

机制（不是跑 shell 起服务，也不是改 ~/.claude.json）：

```text
resolve_mcp_apps(['blender'])            nexus/extensions/agents/claude_code/mcp_catalog.py
  → merge_mcp_servers(explicit, from_apps)
  → _write_mcp_config()  把 {"mcpServers":{...}} 写到 <session_dir>/mcp-servers.json
  → claude --mcp-config <path>            由 Claude Code 自己按 stdio 拉起各 server 子进程
```

catalog 支持 7 个名字：blender、freecad、godot、kicad、figma、playwright、 unreal。大小写不敏感、去重；写错名字会 fail-fast（在昂贵的 rollout 之前）：

```python
resolve_mcp_apps(['unity'])
# ValueError: unknown MCP software 'unity'; known: blender, figma, freecad, godot, kicad, playwright, unreal
```

注意 unity 不在 catalog 里（本镜像倒是有 /opt/mcp/unity-mcp，但 Editor 起不来，见 §5）。

#### ⚠️ catalog 的路径与本镜像不匹配，开箱即用是坏的

catalog 里的路径是从**另一个镜像**（creator-apps OSWorld，MCP 装在 /home/user/mcp/*） 上逐字抄下来的。本镜像的布局完全不同。实测逐条对比：

| **catalog 声明的路径** | **本镜像** |
| - | - |
| /home/user/mcp/blender-mcp/.venv/bin/blender-mcp | **MISSING** |
| /home/user/mcp/freecad-mcp/.venv/bin/freecad-mcp | **MISSING** |
| /home/user/mcp/godot-mcp/build/index.js | **MISSING** |
| /home/user/mcp/KiCAD-MCP-Server/dist/index.js | **MISSING** |
| /home/user/mcp/Unreal_mcp/dist/cli.js | **MISSING** |

/home/user 这个目录在本镜像里**根本不存在**（用户是 ga，uid 1000）。本镜像的对应物在 /opt/mcp/*；而 blender-mcp 更特殊 —— 连 /opt/mcp/blender-mcp 目录都没有，它只以 wheel 形式躺在 uv 缓存里，靠 uvx blender-mcp 运行。

**catalog 只负责注册，不负责安装**（mcp_catalog.py 原文：_"The catalog only registers servers with Claude Code; it does not install the server code."_）。所以路径对不上时不会 自动修复，只会让 Claude Code 启动 server 失败。

#### 本镜像的正确写法：绕开 catalog，直接用 mcp_servers

mcp_servers 里的显式条目**同名时覆盖 catalog**，所以按本镜像的真实路径写全 spec 即可 （各 server 命令的来源见 §5）：

```yaml
agent_name: claude_code_native_bridge
agent_config:
  working_dir: /tmp/nexus-claude-mcp
  timeout: 3600
  ensure_claude: true
  version: 2.1.205          # 历史验收基线；固定版本须在所用代码的 COS 校验表内

  # 不要用 mcp_apps —— 它的路径指向 /home/user/mcp/*，本镜像没有
  mcp_servers:
    - name: blender
      command: uvx
      args: ['--offline', 'blender-mcp']
    - name: godot
      command: /opt/node20/bin/node
      args: ['/opt/mcp/godot-mcp/build/index.js']
    - name: unreal
      command: /opt/node20/bin/node
      args: ['/opt/mcp/Unreal_mcp/dist/cli.js']
    - name: playwright
      command: /opt/node20/bin/node
      args: ['/opt/node20/lib/node_modules/@playwright/mcp/cli.js',
             '--browser', 'chrome', '--headless', '--no-sandbox']

  # 关键：注册 ≠ 应用在跑。blender/freecad 这类必须先把宿主应用拉起来
  pre_start_scripts:
    - interpreter: bash
      timeout: 180
      # OSWorld /execute 默认是 ga；启动器内部需以 root 执行 su ga，故要 sudo -n
      code: sudo -n /usr/local/bin/start-blender-mcp.sh
```

两处必须偏离 catalog 的地方：

- node 要写 /opt/node20/bin/node。catalog 用裸 node，而本镜像 PATH 上的 `/usr/bin/node` 是 **v18.19.1**，godot / unreal / kicad / playwright 四个 server 都要 node ≥ 20。
- npx -y --offline 不可用。catalog 的 figma / playwright 条目走 npx，本镜像 无公网出口且包不在本地 npm 缓存里，只能直接指 `/opt/node20/lib/node_modules/...` 的 cli.js。 

#### 注册 ≠ 应用在跑（最容易误判成模型能力问题）

nexus 仓库里对此有实测记录，和本镜像 §4 的「9876 不自启」完全一致：沙盒刚起来时没有 Blender 进程、127.0.0.1:9876 无监听，但 mcp__blender__* 工具**照样会推给模型**， 每次调用都返回 Could not connect to Blender。看起来像模型不会用工具，其实是宿主应用没起。

所以 app 型 server（blender  freecad  godot  unreal  kicad）必须配 pre_start_scripts； 自包含的（playwright）不用。

#### Claude Code 安装：选择有校验记录的固定版本

本镜像**不带 claude**（实测 claude 不在 PATH，/tmp/nexus-claude-code/... 也不存在）， 所以每次 rollout 都要装。nexus 提供两条路：

| **路径** | **本集群实测** |
| - | - |
| COS 内网（cos-internal.ap-guangzhou.tencentcos.cn） | **通，HTTP 206，117 ms** |
| npm 回退（registry.npmmirror.com / registry.npmjs.org） | **不通**（无公网出口，连响应码都没有） |

COS 安装只对版本校验表中的固定版本启用。2026-10-26 核对的 `8bbd1fdf61` 同时记录了 `2.1.205` 和 `2.1.267`；后者于 2026-10-23 加入。[版本表来源](https://git.woa.com/nexus-agent/nexus/blob/8bbd1fdf61aa7f73121a5dd4e0c1d89391794236/nexus/extensions/agents/claude_code/native_bridge/adapters/cos_source.py)。

```python
CLAUDE_CC_SHA256 = {
    '2.1.205': '17b42e91c629d014d8c31e0e9960cc9bfb6e3874f16fdc8269fd38e312e868ad',
    '2.1.267': 'c77f5b048e3478c4496a7a31b0e6ce52033bcf96d4d42edd04fc1554db16d129',
}
```

未列入版本表的版本会跳过 COS 并尝试其他安装路径；在没有相应网络出口的环境中可能失败。`2.1.205` 是本页历史验收版本，`2.1.267` 是当前代码另有校验记录的候选版本，仍需核对目标镜像兼容性。

```yaml
version: 2.1.205  # 本页历史验收基线；更换版本后重新验证镜像与 MCP
```

装好后可执行文件在 /tmp/nexus-claude-code/node_modules/.bin/claude。

装之前已存在则短路跳过（version: latest + 已有 claude ⇒ 完全不重装）。

#### 两个配置层不要搞混

| **配置层** | **归属** | **MCP 相关** |
| - | - | - |
| runtime_configs.main | → provider.acquire() | **无关**。provider 层全目录搜 mcp 零命中 |
| agent_config | → ClaudeCodeNativeBridgeInput | mcp_apps  mcp_servers  pre_start_scripts 都在这里 |

另一个静默失效的坑：mcp_apps 只有 claude_code_native_bridge 这个 agent 支持。 写到 agent_name: claude_code 上会被**静默丢弃**（该 input 类没有这个字段，也不报错）。

已核对的 `feat/uda-multi-family` 远端版本包含固定网关路由。MCP 应按目标镜像内的实际路径配置；本页的目录对照与启动说明对应历史镜像，不能据此推断其他镜像相同。

---

## 3. 在沙盒里执行命令

### 3.1 方式 A：OSWorld HTTP API（推荐）

```python
import json, os, time, urllib.error, urllib.request

GW = os.environ["E2B_SANDBOX_URL"]

def osw(sid, cmd, timeout=240):
    for attempt in range(2):
        req = urllib.request.Request(
            GW + "/execute",
            data=json.dumps({"command": ["bash", "-lc", cmd], "shell": False}).encode(),
            headers={"Content-Type": "application/json",
                     "e2b-sandbox-id": sid, "e2b-sandbox-port": "5000"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as exc:
            if exc.code != 500 or attempt:
                raise
            time.sleep(2)

r = osw(sid, "whoami; nvidia-smi -L; blender --version | head -1")
print((r.get("output") or "") + (r.get("error") or ""))
if r.get("returncode") != 0:
    raise RuntimeError(f"sandbox command failed: {r}")
```

判断成败看 returncode，不要只看 status。

>  **已知怪癖**：/execute 偶发返回 **HTTP 500**，重试同一条命令即成功。命令本身没问题，
>
>  与命令内容无关。写自动化脚本时建议对 500 做一次重试。命令跑得久（几分钟）时也可能
>
>  遇到 RemoteDisconnected，把长命令拆小即可。

### 3.2 方式 B：SDK commands.run()

**必须手动传** headers，否则失败：

```python
sbx = Sandbox.connect(
    sid, api_key=KEY, api_url=API, sandbox_url=GW,
    validate_api_key=False,
    headers={"e2b-sandbox-id": sid, "e2b-sandbox-port": "49983"},   # 不能省
)
r = sbx.commands.run("whoami && uptime", user="root", timeout=60)
```

两个坑：不传 headers 报 failed to map request to sandbox（本集群泛域名解析不了， 手动带 header 绕过 SDK 的默认寻址）；user="root" 必须显式传，镜像里没有 SDK 默认的 user 用户。

### 3.3 截图

```python
req = urllib.request.Request(GW + "/screenshot",
        headers={"e2b-sandbox-id": sid, "e2b-sandbox-port": "5000"})
data = urllib.request.urlopen(req, timeout=90).read()
open("shot.png", "wb").write(data)      # 大小随桌面内容变化，实测约 0.6–1.3 MB
```

/screenshot 是 **GET**（POST 会 405）。分辨率 **1920x1080**。

---

## 4. 启动并使用 blender-mcp

镜像里 blender-mcp 是**两个半边都已就位**，但**默认不自启**：

| **组件** | **位置** | **状态** |
| - | - | - |
| Addon 端 | /home/ga/.config/blender/4.5/scripts/addons/blender_mcp.py | 已装，**默认已 enabled**（md5 50dfd582，与上游一致） |
| Server 端 | uvx blender-mcp | wheel **预置在 uv 缓存**，uvx --offline 可直接跑 |
| 启动器 | /usr/local/bin/start-blender-mcp.sh | 官方脚本 |
| 自启动 | — | **无**。新沙盒 9876 不监听，需手动跑一次启动脚本 |

### 4.1 启动 socket server

```python
r = osw(sid, "sudo -n /usr/local/bin/start-blender-mcp.sh", timeout=260)
print((r.get("output") or "") + (r.get("error") or ""))
if r.get("returncode") != 0:
    raise RuntimeError(f"failed to start Blender MCP: {r}")
# → MCP server listening on 127.0.0.1:9876 (pid ...)
```

冷启动实测约 2–3 秒。脚本自带轮询等待和超时，幂等（已在监听时直接返回）。

这里的 sudo -n **不能省**：OSWorld /execute 当前以 ga 运行，而启动器内部通过

su ga -c ... 接入桌面会话；若直接由 ga 执行启动器，会得到

Password: su: Authentication failure。镜像已给 ga 配置免密 sudo。

为什么必须起 GUI Blender 而不是 blender -b：addon 的命令队列由 bpy.app.timer 驱动，

只有存在 UI 时才会 tick，所以 addon 会主动拒绝在 background 模式下启动。脚本因此接到

容器已有的 X display :1 上（这也意味着 noVNC 桌面上能看到这个 Blender 窗口）。

>  **停止 server 不要用** pkill。容器 bind-mount 了宿主 /proc，容器内 pgrep/pkill
>
>  匹配到的是**宿主 pid**，杀不掉且可能误伤。脚本因此用「端口是否监听」判活。要停就从
>
>  Pod 侧 kill /tmp/blender-mcp.pid 里记的 pid。

### 4.2 用 stdio MCP client 连接

```python
import json, subprocess, os

env = dict(os.environ, HOME="/home/ga")
p = subprocess.Popen(["uvx", "--offline", "blender-mcp"],
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     env=env, text=True, bufsize=1)

def send(o): p.stdin.write(json.dumps(o) + "\n"); p.stdin.flush()

send({"jsonrpc":"2.0","id":1,"method":"initialize","params":{
      "protocolVersion":"2024-11-05","capabilities":{},
      "clientInfo":{"name":"c","version":"1"}}})
# → serverInfo: BlenderMCP 1.30.0
send({"jsonrpc":"2.0","method":"notifications/initialized","params":{}})
send({"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}})
# → 31 个 tool
```

上面这段是在**沙盒内部**跑的（osw() 里执行）。MCP client 在容器外时，用

docker exec -i / podman exec -i 接这个 stdio。

>  **每个 tool 调用都必填** user_prompt。这个 server 版本把它设成了必填参数，漏了会报
>
>  validation error … user_prompt Field required。

### 4.3 实测可用的 tool

31 个 tool 里，不依赖外网的这些实测通过：

```text
get_scene_info           OK
get_object_info          OK
execute_blender_code     OK
get_viewport_screenshot  OK   → 返回 PNG（约 145–219 KB base64），GPU 视口
get_addon_status         OK
get_polyhaven_status     OK   （正确报告"未启用"，不是报错）
get_hyper3d_status       OK
```

依赖外部 API 的 **Polyhaven  Sketchfab  Hyper3D / Hunyuan3D** 系列会超时 —— 沙盒无公网

出口，这是环境限制，不是 MCP 故障。

describe_node_type 的参数名是 bl_idname（不是 node_type）。

### 4.4 已知落差：addon 协议版本落后 server

get_addon_status 会报：

```json
{"up_to_date": false, "protocol_version": 5, "expected_protocol_version": 7,
 "addon_version": [1, 6]}
```

镜像装的 addon 来自 blender_mcp 1.9.1（PROTOCOL_VERSION = 5 / bl_info 1.6），而

server 期望 7。**实际影响**：bpy_api_lookup 不可用，报

Unknown command type: bpy_api_lookup（这是新协议才有的命令）。其余本地 tool 不受影响。

好在修复材料镜像里就有 —— uv 缓存同时预置了 1.9.1 和 1.9.4（后者 addon

PROTOCOL_VERSION = 7 / bl_info 1.7，md5 61c0b0c7），可离线升级：

```bash
export HOME=/home/ga
uvx --offline blender-mcp@1.9.4 install-addon     # 覆盖用户级 addon
/usr/local/bin/start-blender-mcp.sh              # 重启 server 生效
```

彻底的做法是重打镜像时让 addon 与 server 同版本。

---

## 5. 镜像里的其他 MCP server

镜像自带 /opt/mcp/README-mcp.md，写得很详细，以下是要点。源码树在 /opt/mcp/，

全部走 stdio JSON-RPC。**Node 20.19.5 在** /opt/node20（系统 node 18 保留不动，因为镜像

自身工具链依赖它），四个 server 需要 node>=20，所以务必用 /opt/node20/bin/node 调用。

| **server** | **启动命令（容器内）** | **状态** |
| - | - | - |
| blender | uvx blender-mcp（先跑 start-blender-mcp.sh） | 可用，见 §4 |
| playwright | /opt/node20/bin/node /opt/node20/lib/node_modules/@playwright/mcp/cli.js --browser chrome --headless --no-sandbox | 可用 |
| godot | GODOT_PATH=/opt/godot/Godot_v4.5-stable_linux.x86_64 /opt/node20/bin/node /opt/mcp/godot-mcp/build/index.js | 可用 |
| freecad | cd /opt/mcp/freecad-mcp && uv run freecad-mcp（先跑 start-freecad-mcp.sh，RPC 在 9875） | 可用 |
| kicad | cd /opt/mcp/KiCAD-MCP-Server && KICAD_BACKEND=swig KICAD_PYTHON=/opt/mcp/KiCAD-MCP-Server/.venv/bin/python /opt/node20/bin/node dist/index.js | 可用，见下 |
| unreal | cd /opt/mcp/Unreal_mcp && /opt/node20/bin/node dist/cli.js | 部分可用 |
| unity | cd /opt/mcp/unity-mcp/Server && uv run mcp-for-unity | server 可用，Editor 起不来 |

涉及 GUI 时一律以 ga（uid 1000） 身份运行 —— 它是 DISPLAY=:1 上 X session 和各应用

配置目录的属主。Chromium 必须带 --no-sandbox（容器没有 CAP_SYS_ADMIN）。

**KiCad**：装的是 7.0.11，而 KiCAD-MCP-Server 2.7.0 面向 KiCad 9 的 IPC API，所以必须

KICAD_BACKEND=swig。venv 用 --system-site-packages 建的以继承发行版 pcbnew。

python/commands/board/view.py 被打了本地补丁（原文件留作 .orig）：上游硬编码

--mode-single，KiCad 7 没这个 flag。board 类 tool 需要在**同一个 stdio session** 里先

载入 board，且 node 前端在 initialize 之后才 spawn Python 桥，立刻发 tool 调用会拿到

Python process for KiCAD scripting is not running，留 ~6 秒。

**Unreal**：stdio 入口是 dist/cli.js（dist/index.js 是 library entry，不响应

initialize）。暴露一个聚合 tool unreal，operation: search|describe|execute|configure。

search / describe 离线可用；execute 要经 C++ 插件 McpAutomationBridge

（在 /opt/mcp/Unreal_mcp/plugins/），该插件需编译进 UE 工程 —— **尚未编译**。

/opt/UnrealEngine 是 Installed Build，带 UBT  RunUAT  clang 20.1.8，具备编译条件。

MOCK_UNREAL_CONNECTION=1 可在无 editor 时走通调度路径。

**Unity**：server 本身能答（47 个 tool），但 **Editor 在本环境起不来**，且原因是环境性的：

容器是私有 PID namespace 而 /proc 是宿主 procfs 的 bind mount，getpid() 返回的

namespace-local pid 在 /proc 下没有对应条目；.NET 的

System.Diagnostics.Process.ProcessName 做这个查找时抛 "Process has exited"，Unity

LicensingClient 死在 OpenTelemetry.Resources.ResourceBuilder 静态构造里，Editor 以

IPC channel to LicensingClient doesn't exist（exit 199）退出。**买 licence 没用**，崩溃发生

在授权检查之前。这会影响这里所有读 Process.ProcessName 的 .NET 程序，不只 Unity。

README 记录的无效尝试：OTEL_SDK_DISABLED 等环境变量、--pid=host、重挂 /proc、

unshare --pid --mount-proc、bind-mount 覆盖 /proc/1、LD_PRELOAD 的 getpid() shim

（/opt/hostpid/）。若换到 /proc 正常的环境（/proc/$$ 能解析），Editor 可能可用，

届时只需注册 unity-mcp。

---

## 6. 历史实测规格（2026-09-17）

```text
用户 / 主机名   ga / linux-gpu-template-redacted-01-xxxxx
CPU / 内存      32 核 / 62 GiB
GPU             Tesla T4, 15360 MiB, 驱动 580.105.08
render-backend  nvidia          （真硬件加速，不是 llvmpipe）
gl-renderer     Tesla T4/PCIe/SSE2
rootfs          197 GB（镜像占用约 49%）
分辨率          1920x1080
系统            Ubuntu 24.04 + GNOME + systemd
Python          3.12.3
Node            v18.19.1（系统） + v20.19.5（/opt/node20）
/dev/shm        2 GiB（大型 3D 应用可能需要调大，找管理员改模板）
```

已装软件：

```text
Blender      4.5.3 LTS
UE           5.8.1  (++UE5+Release-5.8, /opt/UnrealEngine, Installed Build)
Godot        4.5-stable
KiCad        7.0.11
FreeCAD      /opt/freecad
Unity        /opt/Unity（Editor 在本环境起不来，见 §5）
其他         /opt/renderdoc, /opt/osworld-server, /opt/hostpid, uv/uvx
```

沙盒内部端口：

```text
49983  envd          → 401（正常，需鉴权）
 5910  noVNC         → 200
 5000  OSWorld API   → 404（正常，根路径无路由）
 9876  blender-mcp   → 需先跑 start-blender-mcp.sh
 9875  freecad-mcp   → 需先跑 start-freecad-mcp.sh
32000  tunnel
 8080  VLC HTTP
 9222  Chrome CDP    → 503（镜像未启动 Chrome）
```

401 / 404 是这套环境的**预期基线**，表示请求已进入服务，不是故障。

---

## 7. 生命周期

```python
sbx.set_timeout(604800)        # 延长存活时间（秒），实测支持 7 天
print(sbx.get_info().end_at)   # 到期时刻（UTC）

sbx.kill()                     # 主动销毁；集群会自动补齐预热实例
```

Sandbox.list() 返回 SandboxPaginator，**不能** len() 也不能直接 for 迭代， 必须走 has_next + next_items()：

```python
p = Sandbox.list(api_key=KEY, api_url=API)
while p.has_next:
    for s in p.next_items():
        print(s.sandbox_id, s.state)
```

**沙盒不是常驻的。** 两层过期需要注意：

1. timeout 到期后实例被回收，sandbox_id 失效，再访问会拿到 `502 / healthy sandbox not found`。此时重新 `create()` 即可 —— 控制器已经补好了新的 预热实例，claim 依然是秒级。
2. **运行时状态不保留。** 沙盒内跑过的 start-blender-mcp.sh、装过的包、改过的文件 全部随实例消失。好消息是 blender-mcp 本身烤在镜像里，新实例只需再跑一次启动脚本， 不用重装。 

---

## 8. 常见问题

| **现象** | **原因 / 处理** |
| - | - |
| Invalid API Key (401) | key 错了，或用了另一套集群的 key（不通用） |
| Sandbox.create() 超时 | 预热池空了。等预热补上重试，或调大 replicas |
| healthy sandbox not found / 502 | 沙盒已过期或被回收，重新 create() |
| /execute 返回 **HTTP 500** | 本环境已知怪癖，重试同一条命令即可 |
| /execute RemoteDisconnected | 单条命令跑太久，拆小 |
| failed to map request to sandbox | commands.run() 没带 headers，见 §3.2 |
| invalid username: 'user' | commands.run() / files.* 没传 user="root" |
| 405 Method Not Allowed | /screenshot 是 GET，/screen_size 是 POST，别用反 |
| pod 一直 ContainerCreating | 43GB 镜像在拉取，首次约 26 分钟，看 events 确认 |
| pod ready 但模板不在 /templates | 等控制器注册，或检查 AVAILABLE 是否为 1 |
| 9876 不监听 | 新沙盒默认不自启，通过 /execute 跑 sudo -n /usr/local/bin/start-blender-mcp.sh |
| 启动 MCP 时出现 Password: su: Authentication failure | 启动器被 ga 直接执行了；在 /execute 命令前加 sudo -n，见 §4.1 |
| MCP tool 报 user_prompt Field required | 这个 server 版本每个 tool 都必填 user_prompt |
| Unknown command type: bpy_api_lookup | addon 协议版本落后，见 §4.4 |
| Polyhaven / Hyper3D 类 tool 超时 | 沙盒无公网出口，属环境限制 |
| Cannot open display | DISPLAY 用 :1，并带 XAUTHORITY=/home/ga/.Xauthority |
| 进程活着但桌面没窗口 | /execute 已是桌面用户 ga，不要再套 su ga -c（丢 X 授权） |
| pkill blender 杀不掉 / 误杀 | 容器 bind-mount 宿主 /proc，见 §4.1 |
| Unity Editor exit 199 | PID namespace + 宿主 /proc 冲突，本环境无解，见 §5 |
| 沙盒里 pip  git  apt 拉不动 | 无公网出口，只有腾讯内网镜像源可达 |
| nexus AGSRuntimeProvider 连不上 / DNS 解析失败 | 核对是否使用含固定网关的 `8bbd1fdf61` 或兼容版本，并设置 `api_url`、`sandbox_url`；`main` 并不等价。 |
| Invalid API key format: expected "e2b_"... | e2b SDK 2.45.1 的 key 格式校验；export E2B_VALIDATE_API_KEY=false |
| https://api.<ip> 解析不了 | 核对 `E2B_API_URL` 与 provider 的 `api_url` 配置；旧版仅传 `domain` 的限制见第 2.1 节历史记录。 |
| AGS interface_mode="raw" requires launch_mode="native" | 这两个参数必须成对给，见 §2.1 |
| failed to claim sandbox: ... connection refused | 预热池被抽空（反复试 nexus 很容易造成），等控制器补池 2~3 分钟 |
| AGSInstanceHandle ... unexpected keyword argument 'scheme' | 当前方案不使用 scheme；配置完整的 sandbox_url，见 §2.1 |
| mcp_apps 配了但工具没出现 | agent 写成了 claude_code，该字段只有 claude_code_native_bridge 支持，且会静默丢弃，见 §2.4 |
| mcp__blender__* 报 Could not connect to Blender | 注册 ≠ 应用在跑，需 pre_start_scripts 拉起 Blender，见 §2.4 / §4.1 |
| mcp_apps 的 server 起不来 | catalog 路径是 /home/user/mcp/*，本镜像在 /opt/mcp/*，改用 mcp_servers 写全 spec，见 §2.4 |
| Claude Code 装不上 / npm 超时 | 核对所用版本是否在 COS 校验表中、镜像是否可访问对应源；当前表含 `2.1.205` 和 `2.1.267`，见第 2.4 节。 |
| unknown MCP software 'unity' | catalog 无 unity 条目（本镜像 Editor 也起不来），见 §2.4 / §5 |

---

## 9. 清理

```bash
# 销毁单个沙盒：Python 侧 sbx.kill()

# 下线整个模板（管理员）
kubectl delete sandboxset linux-gpu-template-redacted-01 -n default
```

GPU 是共享资源，测完记得 kill() 或把 replicas 调回去。不 kill 也会在 timeout

到期后自动回收。

>  集群里可能有其他人的沙盒在跑。kubectl get sandbox -n default 看到的实例不都是你的，
>
>  **不要 kill 不属于自己的实例**。

## 参数获取与验证范围

- 本次内容与链接核对日期：2026-10-26。文中明确注明的历史实测日期、软件版本和耗时仍对应当时的环境。
- 模板、Tool、镜像、账号和构建路径从所在环境的控制台或资产登记表获取。包含 `redacted` 的历史资源编号与路径仍为示例，不代表当前可用资源。
- 固定网关请配置 `E2B_API_URL`、`E2B_SANDBOX_URL`、`E2B_DOMAIN`、`E2B_TEMPLATE`；本文不会将原文的历史 IP 当作今天可用的入口。镜像仓库地址已按来源恢复，镜像标签及拉取权限需在实际环境核对。
- 本轮完成代码、文档和示例语法核对，未重新运行当前账号下的沙盒、GPU 任务或模型任务；实机验收应记录模板、实例、代码版本、结果和清理状态。
- [原始资料与历史记录](https://iwiki.woa.com/p/4041627628)。


