# GPU-16 挂载场景下 GPU 仍可用

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | D 存储 |
| 前置 | GPU-14 实例可用 |

## 测试目的

确认**挂载存储后 GPU 计算能力不受影响**，排除「挂载导致 GPU 设备丢失」这类回归。

## 前置条件

GPU-14 成功，带挂载实例 RUNNING。

## 测试步骤与结果

| # | 步骤 | 结论 | 说明 |
|---|---|---|---|
| 1 | 在带挂载实例执行 `python3 /opt/ags-gpu/gpu_check.py` | ⛔ BLOCKED | 依赖 GPU-14 |
| 2 | 断言 `backend=cuda` | ⛔ BLOCKED | — |
| 3 | 断言 `correct=true` | ⛔ BLOCKED | — |
| 4 | 断言 `checksum=130560.0` | ⛔ BLOCKED | — |

## 阻塞原因

同 GPU-15，GPU + 存储挂载组合无法启动实例。

## 待修复后的断言

```python
out, rc = sh(sbx, "python3 /opt/ags-gpu/gpu_check.py", timeout=180)
d = json.loads(out[out.index("{"):out.rindex("}")+1])
calc = d["calculation"]
assert calc["backend"] == "cuda"
assert calc["correct"] is True
assert abs(calc["checksum"] - 130560.0) < 1e-6
```
