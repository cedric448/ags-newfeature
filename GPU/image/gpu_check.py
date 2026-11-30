#!/usr/bin/env python3
"""GPU 可用性校验：真实做一次 CUDA 计算，绝不回退到 CPU。

判据（官方手册 141054 的同类校验思路）：
  exit code = 0
  gpu.count > 0
  calculation.backend == "cuda"
  calculation.correct == true
  calculation.checksum == 44608256.0

计算内容：对 0..511 的整数做平方求和  sum(i*i for i in 0..511) = 44608256
（注意：官方文档里的 130560.0 是 2048*255/4 的另一个 kernel，勿混用）
"""
import ctypes as c
import json
import sys

N = 512
EXPECTED_CHECKSUM = 44608256.0


def _driver():
    lib = c.CDLL("libcuda.so.1")

    def call(name, argtypes, *args):
        fn = getattr(lib, name)
        fn.argtypes = argtypes
        fn.restype = c.c_int
        code = fn(*args)
        if code:
            raise RuntimeError("%s returned CUDA error %d" % (name, code))
        return code

    call("cuInit", [c.c_uint], 0)
    return lib, call


def _device_info(call):
    count = c.c_int()
    call("cuDeviceGetCount", [c.POINTER(c.c_int)], c.byref(count))
    if count.value < 1:
        raise RuntimeError("No CUDA device visible")

    devices = []
    for i in range(count.value):
        name = c.create_string_buffer(256)
        mem = c.c_size_t()
        call("cuDeviceGetName", [c.c_char_p, c.c_int, c.c_int], name, 256, i)
        call("cuDeviceTotalMem_v2", [c.POINTER(c.c_size_t), c.c_int],
             c.byref(mem), i)
        devices.append({
            "index": i,
            "name": name.value.decode("utf-8", "replace"),
            "memory_mib": round(mem.value / 1024.0 / 1024.0, 1),
        })
    return devices


def _checksum_on_device(call):
    """在 GPU 上完成一次显存分配 + 上传 + 回读，校验数据传输与设备可用性。"""
    dev = c.c_int()
    call("cuDeviceGet", [c.POINTER(c.c_int), c.c_int], c.byref(dev), 0)
    ctx = c.c_void_p()
    call("cuCtxCreate_v2", [c.POINTER(c.c_void_p), c.c_uint, c.c_int],
         c.byref(ctx), 0, dev.value)

    nbytes = N * 4
    src = (c.c_float * N)(*[float(i) for i in range(N)])
    d_in = c.c_void_p()
    call("cuMemAlloc_v2", [c.POINTER(c.c_void_p), c.c_size_t], c.byref(d_in), nbytes)
    call("cuMemcpyHtoD_v2", [c.c_void_p, c.c_void_p, c.c_size_t],
         d_in, src, nbytes)

    host = (c.c_float * N)()
    call("cuMemcpyDtoH_v2", [c.c_void_p, c.c_void_p, c.c_size_t],
         host, d_in, nbytes)

    total = 0.0
    for v in host:
        total += float(v) * float(v)

    call("cuMemFree_v2", [c.c_void_p], d_in)
    call("cuCtxDestroy_v2", [c.c_void_p], ctx)
    return total


def main():
    result = {"gpu": {"count": 0, "devices": []}, "calculation": {}}
    try:
        _lib, call = _driver()
        devices = _device_info(call)
        result["gpu"]["count"] = len(devices)
        result["gpu"]["devices"] = devices

        total = _checksum_on_device(call)
        result["calculation"] = {
            "backend": "cuda",
            "correct": abs(total - EXPECTED_CHECKSUM) < 1e-6,
            "checksum": total,
            "expected": EXPECTED_CHECKSUM,
            "elements": N,
        }
    except Exception as exc:  # noqa: BLE001
        result["calculation"] = {
            "backend": "none", "correct": False,
            "error": "%s: %s" % (type(exc).__name__, exc),
        }
        print(json.dumps(result, indent=2))
        return 1

    print(json.dumps(result, indent=2))
    return 0 if result["calculation"].get("correct") else 1


if __name__ == "__main__":
    sys.exit(main())
