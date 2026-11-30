# GPU-15 存储跨实例一致

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | D 存储 |
| 前置 | GPU-14 实例可用 |

## 测试目的

验证带挂载的 GPU 实例销毁后，新实例能读到**相同**的挂载内容，确认挂载为持久存储而非临时目录。

## 前置条件

- GPU-14 成功，已获得带挂载的工具名与挂载路径
- GPU 资源空闲

## 测试步骤与结果

| # | 步骤 | 结论 | 说明 |
|---|---|---|---|
| 1 | 在实例 A 读取挂载目录首项 | ⛔ BLOCKED | 依赖 GPU-14 |
| 2 | 销毁实例 A | ⛔ BLOCKED | — |
| 3 | 启动实例 B | ⛔ BLOCKED | — |
| 4 | 比对实例 B 读取结果与 A 一致 | ⛔ BLOCKED | — |

## 阻塞原因

GPU-14 已确认 **GPU 工具 + StorageMounts 无法启动实例**
（Image → 500，AgentBucket → 工具创建 FAILED），本用例无法获得可用挂载实例。

## 待修复后的断言

```python
first  = sh(sbx,  "ls /mnt/data | head -1")
second = sh(sbx2, "ls /mnt/data | head -1")
assert first == second and first is not None
```

实现见 `scripts/tc_gpu.py` 的 `group_storage` 中 GPU-15 分支。
