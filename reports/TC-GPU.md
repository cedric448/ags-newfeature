# 测试报告：TC-GPU GPU 沙箱测试

生成时间：2026-11-30 12:52:52　总耗时：0.2s

## 汇总

| 结论 | 数量 |
|---|---|
| BLOCKED | 1 |

| 用例 | 标题 | 结论 | 通过/失败 | 耗时 |
|---|---|---|---|---|
| GPU-09 | 启动 GPU 实例并等待 RUNNING | BLOCKED | 0/0 | 0.2s |

---

# GPU-09 启动 GPU 实例并等待 RUNNING

| 项 | 值 |
|---|---|
| 结论 | **BLOCKED** |
| 执行时间 | 2026-11-30 12:52:52 |
| 耗时 | 0.2s |

## 测试目的

验证 GPU 资源可分配、实例可启动

## 前置条件

GPU-04 工具 ACTIVE

## 测试步骤与结果

| # | 步骤 | 结论 | 耗时 | 说明 |
|---|------|------|------|------|
| 1 | 启动 GPU 实例 | ⛔ BLOCKED | 0.0s | GPU 资源组当前无空闲卡：[ResourceUnavailable] [TencentCloudSDKException] code:ResourceUnavailable message:GPU resources are unavailable requestId:a86d204c-8dce-4936-9276-9230dc34ba0e (RequestId: a86d204c- |

## 备注

- 这是资源池状态，不是配置缺陷；待资源释放后重跑本组即可
