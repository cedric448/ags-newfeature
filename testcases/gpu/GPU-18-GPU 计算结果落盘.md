# GPU-18 GPU 计算结果落盘

| 项 | 值 |
|---|---|
| 结论 | ⛔ **BLOCKED** |
| 分组 | D 存储 |
| 前置 | GPU-14 |

## 测试目的

验证 GPU 计算产生的**结果文件**能写入挂载存储，模拟真实训练/推理的数据落地场景。

## 前置条件

GPU-14 成功，带可写挂载的实例 RUNNING。

## 测试步骤与结果

| # | 步骤 | 结论 | 说明 |
|---|---|---|---|
| 1 | `python3 gpu_check.py > /mnt/data/gpu-result.json` | ⛔ BLOCKED | 依赖 GPU-14 |
| 2 | 断言退出码 0 | ⛔ BLOCKED | — |
| 3 | 从落盘文件读取 checksum | ⛔ BLOCKED | — |
| 4 | 断言含 130560 | ⛔ BLOCKED | — |

## 阻塞原因

无可用挂载点。

## 待修复后的断言

```python
cmd = "python3 /opt/ags-gpu/gpu_check.py > /mnt/data/gpu-result.json 2>&1; echo rc=$?"
out, _ = sh(sbx, cmd, timeout=180)
assert "rc=0" in out
chk, _ = sh(sbx, "grep -c 130560 /mnt/data/gpu-result.json")
assert chk.strip() not in ("", "0")
```
