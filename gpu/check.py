#!/usr/bin/python3
"""Compile a tiny PTX kernel via the CUDA driver and check its result."""
import argparse
import ctypes as C
import sys
from contextlib import ExitStack

PTX = b"""
.version 7.4
.target sm_87
.address_size 64

.visible .entry sum_pair(.param .u64 output_ptr, .param .u32 x, .param .u32 y)
{
    .reg .b64 ptr;
    .reg .b32 a, b;
    ld.param.u64 ptr, [output_ptr];
    ld.param.u32 a, [x];
    ld.param.u32 b, [y];
    add.u32 a, a, b;
    st.global.u32 [ptr], a;
    ret;
}
"""


def check(driver, info_only=False):
    def call(symbol, *args):
        status = getattr(driver, symbol)(*args)
        if status:
            label = C.c_char_p()
            driver.cuGetErrorName(status, C.byref(label))
            reason = (label.value or b"unknown").decode()
            raise RuntimeError(f"{symbol} returned {status} ({reason})")

    count, device, major, minor = [C.c_int() for _ in range(4)]
    name = C.create_string_buffer(256)
    call("cuInit", 0)
    call("cuDeviceGetCount", C.byref(count))
    if count.value < 1:
        raise RuntimeError("CUDA returned no devices")
    call("cuDeviceGet", C.byref(device), 0)
    call("cuDeviceGetName", name, len(name), device)
    call("cuDeviceComputeCapability", C.byref(major), C.byref(minor), device)
    print(f"Device 0: {name.value.decode()}, compute {major.value}.{minor.value}")
    if info_only:
        return

    context, module, function = [C.c_void_p() for _ in range(3)]
    address, result = C.c_uint64(), C.c_uint32()
    with ExitStack() as cleanup:
        call("cuCtxCreate_v2", C.byref(context), 0, device)
        cleanup.callback(call, "cuCtxDestroy_v2", context)
        call("cuModuleLoadData", C.byref(module), PTX)
        cleanup.callback(call, "cuModuleUnload", module)
        call("cuModuleGetFunction", C.byref(function), module, b"sum_pair")
        call("cuMemAlloc_v2", C.byref(address), C.c_size_t(4))
        cleanup.callback(call, "cuMemFree_v2", address)
        for left, right in [(19, 23), (123, 456)]:
            a, b = C.c_uint32(left), C.c_uint32(right)
            params = (C.c_void_p * 3)(*(C.addressof(v) for v in (address, a, b)))
            call("cuLaunchKernel", function, 1, 1, 1, 1, 1, 1, 0, None, params, None)
            call("cuCtxSynchronize")
            call("cuMemcpyDtoH_v2", C.byref(result), address, C.c_size_t(4))
            if result.value != left + right:
                raise RuntimeError(f"Unexpected GPU output {result.value}")
            print(f"GPU: {left} + {right} = {result.value}")
    print("PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--info", action="store_true", help="only enumerate the GPU")
    try:
        args = parser.parse_args()
        check(C.CDLL("libcuda.so.1"), args.info)
    except (OSError, AttributeError, RuntimeError) as error:
        sys.exit(f"GPU check failed. {error}")
