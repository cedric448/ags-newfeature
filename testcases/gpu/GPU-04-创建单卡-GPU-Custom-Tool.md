# GPU-04 创建单卡 GPU Custom Tool

| 项 | 值 |
|---|---|
| 结论 | **PASS** |
| 执行时间 | 2026-11-30 12:38:24 |
| 耗时 | 7.1s |
| 网络模式 | PUBLIC |
| 被测镜像 | `ccr.ccs.tencentyun.com/ags_test/gpu-sandbox-test:v1.0` |

## 测试目的

验证 GPUResourceGroupId 生效、工具变 ACTIVE

## 前置条件

GPU 资源组可用

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | CreateSandboxTool 返回 ToolId | ✅ PASS | 0.0s | sdt-iw4stdxk |
| 2 | 工具达到 ACTIVE | ✅ PASS | 0.0s | 耗时 5.3s |

### 证据 1: CreateSandboxTool 返回 ToolId

```
{
  "ToolId": "sdt-iw4stdxk",
  "RequestId": "8e4f1f3c-50e0-4d88-a5ef-67319bf53abb"
}
```

### 证据 2: 工具达到 ACTIVE

```
{
  "Status": "ACTIVE"
}
```
