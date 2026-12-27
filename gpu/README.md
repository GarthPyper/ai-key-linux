# From a root shell to GPU compute

There are three separate checks here. Linux can see the integrated GPU, a user process can open the CUDA driver and the GPU can execute a kernel. Only the third check verifies computation.

## 1. Check the board and kernel

Run on the **AI Key** after [first login](../linux/README.md).

```bash
uname -m
uname -r
head -n 8 /proc/cpuinfo
cat /proc/device-tree/model && echo
systemctl is-active cooling.service
readlink -f /sys/bus/platform/devices/17000000.gpu/driver
lsmod | grep -E 'host1x|mc_utils|nvsciipc|nvmap|nvgpu'
id
```

Look for ARM64 (`aarch64`), the Tegra kernel, an active cooling service and a driver link ending in `gk20a`. The integrated GPU is a platform device, so a PCI scan alone can miss it. The board's Linux CPU cores already run your shell and ordinary ARM64 programs.

## 2. Open the driver from the regular account

```bash
ldconfig -p | grep -E 'libcuda\.so\.1|libnvidia-ptxjitcompiler'
check-gpu --info
```

The [Python example](check.py) uses `ctypes` and the [CUDA Driver API](https://docs.nvidia.com/cuda/archive/12.2.0/cuda-driver-api/index.html). It asks the driver for a device count, name and compute capability. The target here is Orin, compute capability 8.7. You do not need a Python CUDA package, a desktop GPU driver or the full CUDA SDK.

## 3. Execute code on the GPU

```bash
check-gpu
```

Expected output after the device line, if the hardware and software stack work together, is shown below.

```text
GPU: 19 + 23 = 42
GPU: 123 + 456 = 579
PASS
```

The embedded PTX function `sum_pair` takes two unsigned integers and a device pointer. The driver compiles it for the GPU. Python [launches one thread](https://docs.nvidia.com/cuda/archive/12.2.0/cuda-driver-api/group__CUDA__EXEC.html), waits for completion, copies the four-byte answer to CPU memory and compares it with the expected result. The second input changes the answer so a stale first result fails. There is no CPU fallback. The test exits nonzero on errors.

To experiment, copy `/usr/local/bin/check-gpu` to `~/multiply.py`. Replace `add.u32 a, a, b` with `mul.lo.u32 a, a, b`, change the host check to `left * right` and change the printed plus sign. Run `python3 ~/multiply.py`. The expected products are `437` and `56088`.

## If it fails

```bash
sudo journalctl -k -b --no-pager | grep -Ei 'nvgpu|ga10b|firmware|nvmap|host1x'
ls -l /dev/nvmap /dev/nvhost* /dev/nvgpu* 2>/dev/null
find /lib/firmware/nvidia/ga10b -type f | head
```

| First failure | What to investigate |
| --- | --- |
| Missing `libcuda.so.1` | Check the library search path and the pinned Jetson user libraries. |
| `cuInit` or no device | Check the GPU driver link, firmware load errors, device nodes and the user's `video` group. A lone power device is inconclusive. |
| `cuCtxCreate_v2` | Check power management, device permissions and kernel messages. Keep the kernel modules and user libraries on a matching release. |
| `cuModuleLoadData` | Check `libnvidia-ptxjitcompiler.so.1` and the PTX target. The test requires an Orin-compatible GPU. |
| Wrong answer | Stop there. Confirm the unmodified example and review kernel errors before running anything larger. |

This is a compute check. Separate packages are needed for tools such as `nvcc` and for inference frameworks. The image uses selected Jetson Linux files outside apt. Consult [NVIDIA's JetPack 6.0 installation guide](https://docs.nvidia.com/jetson/jetpack/6.0/install-setup/index.html) for the corresponding software stack before adding components. Avoid a blanket upgrade on a custom carrier.
