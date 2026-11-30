# GPU-17 负例：只读挂载后写入被拒

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | D 存储 |
| 类型 | 负例 |
| 前置 | GPU-14 |

## 测试目的

验证 `ReadOnly: true` 在 GPU 实例上同样生效，写操作必须被系统拒绝。

## 前置条件

创建带 `ReadOnly: true` 的 StorageMounts 的 GPU 工具，并启动实例。

## 测试步骤与结果

| # | 步骤 | 结论 | 说明 |
|---|---|---|---|
| 1 | 创建只读挂载 GPU 工具 | ⛔ BLOCKED | 依赖 GPU-14 同源缺陷 |
| 2 | 启动实例 | ⛔ BLOCKED | — |
| 3 | 执行 `touch /mnt/data-ro/x.txt` | ⛔ BLOCKED | — |
| 4 | 断言输出 BLOCKED / Read-only | ⛔ BLOCKED | — |

## 阻塞原因

无法启动任何带 StorageMounts 的 GPU 实例。

## 待修复后的断言

```python
out, rc = sh(rsbx, "touch /mnt/data-ro/x.txt 2>&1 && echo WROTE || echo BLOCKED")
assert "BLOCKED" in out or "Read-only" in out
```

> 对照参考：TC-04-6 / TC-04-7 已在 **CPU 工具**上验证过只读收紧行为。
