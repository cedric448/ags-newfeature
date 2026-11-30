# GPU-20 用 Token 访问 envd

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | E 访问 |
| 执行时间 | 2026-11-30 |
| 网络模式 | PUBLIC |

## 测试目的

验证 `X-Access-Token` 鉴权边界真实生效：正确 Token 可访问，错误或缺失 Token 被拒。

## 前置条件

- GPU-19 已成功获取 Token
- 实例端口 49983 已在 Tool 中声明

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|---|---|---|---|
| 1 | 用正确 Token 请求 `/health` | ✅ PASS | 38ms | **HTTP 204** |
| 2 | 用 `invalid` Token 请求 `/health` | ✅ PASS | — | **HTTP 401** |
| 3 | 不带 Token 请求 `/health` | ✅ PASS | — | **HTTP 401** |

### 证据：正确 Token

```
< HTTP/2 204
< cache-control: no-store
< x-ags-request-id: 05b5d2ff-a4f1-4fc5-b0c3-2269ad52209e
```

### 证据：错误 / 缺失 Token

```
X-Access-Token: invalid   → HTTP 401
（不带头）                 → HTTP 401
```

## 重要发现：数据面就绪延迟（HTTP 425）

实例刚 RUNNING 时立即访问会返回 **HTTP 425 Too Early**，约 1 分钟后变为 204。

| 时间点 | 响应 |
|---|---|
| 实例刚 RUNNING | HTTP **425** |
| 等待约 1 分钟后 | HTTP **204** |

> **建议**：调用方把 425 视为「尚未就绪」并重试，不要当作鉴权失败。
> 425 与 401 语义不同：401 是 Token 有问题，425 是服务端还没准备好。

## 访问地址格式

```
https://{port}-{instanceId}.{region}.tencentags.com
示例：
https://49983-z3jy4k2gl3zv2h7ibkvm737d7pjor2mb3pwtjje7.ap-beijing.tencenttags.com
```
