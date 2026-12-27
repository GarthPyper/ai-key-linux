# Linux on the UniFi AI Key

[![ARM64 image](https://github.com/GarthPyper/ai-key-linux/actions/workflows/image.yml/badge.svg)](https://github.com/GarthPyper/ai-key-linux/actions/workflows/image.yml)
[![Source and panel](https://github.com/GarthPyper/ai-key-linux/actions/workflows/checks.yml/badge.svg)](https://github.com/GarthPyper/ai-key-linux/actions/workflows/checks.yml)

The AI Key has two computers worth getting to know. An NVIDIA Jetson runs Linux from the NVMe drive. A much smaller microcontroller drives the touchscreen and can show a logo even with the SSD removed.

This guide turns a spare AI Key into a small Linux development machine. Start with a second SSD. You can keep the factory screen, log in over Ethernet, get a root shell and run your own code on the GPU. Changing the splash is a separate project.

> **Before working on hardware**, read the [legal and interoperability notice](LEGAL.md). The Linux and CUDA steps leave the panel alone. You can build a splash offline without extracting factory firmware.

| Goal | Start here | What changes |
| --- | --- | --- |
| Boot Ubuntu and log in | [Build and install Linux](linux/README.md) | Spare SSD |
| Verify NVIDIA compute | [Launch a CUDA kernel](gpu/README.md) | A short GPU workload |
| Change the screen temporarily | [Send a color](display/README.md#try-a-color-first) | One request to the stock panel |
| Make a custom power-on image | [Build the panel application](display/README.md#build-a-splash) | Local files only until you choose to program the panel |

**Experimental.** Automated checks build the ARM64 image, assemble the CUDA kernel and emulate the panel program. Physical boot, GPU execution and panel operation still need verification on your hardware.

## Check the hardware first

The [AI Key specifications](https://techspecs.ui.com/unifi/physical-security/ai-key) list PoE++, 16 GB of RAM, a 256 GB SSD and a 1.3-inch touchscreen. The following details are specific to the example hardware. Check the markings with all power disconnected. A similar enclosure or screen size is insufficient to establish compatibility.

| Part | Observed hardware |
| --- | --- |
| Main carrier | `11-10349-03`, Tegra234, ARM64, integrated GA10B GPU |
| Ethernet | Realtek `10ec:8168` with `r8168` |
| Blower | ADT7475 on I²C bus 1, address `0x2e` |
| Display board | `11-04731-06`, GD32F470VGT6, 240 × 240 pixels |

Use a spare device on an isolated bench network. Keep the heatsink and blower attached. Power down before opening the enclosure or moving an SSD. The independent OS provides no appliance or recording services. Save your settings before taking a device out of service.

## Get the source

```bash
git clone https://github.com/GarthPyper/ai-key-linux.git
cd ai-key-linux
```

Follow the [Linux walkthrough](linux/README.md) on an ARM64 Ubuntu build host. Once you have a login, these commands run **on the AI Key**.

```bash
uname -m
systemctl status cooling.service --no-pager
sudo -i
id -u
exit
check-gpu --info
check-gpu
```

Expect `aarch64` and a live RPM and temperature reading. `id -u` should print `0` in the root shell. The last command checks two GPU calculations from the ordinary user account.

## What you build

* [Linux builder](linux/build.sh) creates a GPT disk image with an EFI system partition and an Ubuntu 22.04 root filesystem. The download list pins the Jetson packages. Ubuntu security updates come from the configured Ubuntu archives at build time.
* [GPU example](gpu/check.py) calls the CUDA driver directly from Python. You can read the whole kernel in the source.
* [Panel program](display/panel.c) streams RGB565 pixels from flash to the LCD. [The converter](display/convert.py) accepts your own image. No image editor or graphics framework is required.

The repository contains source and documentation only. Downloaded components remain subject to their respective licenses, including the [Jetson Linux release terms](https://developer.nvidia.com/embedded/jetson-linux-r363). Keep all generated images, SSH files and hardware backups private.
