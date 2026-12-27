# Linux on the UniFi AI Key

Build a bootable Ubuntu SSD, log in with your own SSH key, get a root shell and run a calculation on the NVIDIA GPU. The optional front panel project runs on a second processor.

This is an independent hardware experiment for a spare device. The public build has not been validated end to end on physical hardware. Keep the factory SSD intact. Use a private bench network and supervise the first boot.

## Build a local image

Use a fresh native ARM64 Ubuntu 24.04 VM with at least 30 GB free. Copy only your Ed25519 public key into the VM. From a terminal in this repository, run the following.

```bash
sudo apt-get update
sudo apt-get install -y debootstrap ubuntu-keyring dosfstools mtools gdisk fdisk grub-efi-arm64-bin initramfs-tools-core curl openssh-client uuid-runtime e2fsprogs
./linux/fetch.sh
sudo ./linux/build.sh "$HOME/.ssh/id_ed25519.pub"
```

Choose a password for local sudo when prompted. Record the printed host fingerprint. Keep the image private. It contains unique SSH host keys and a password hash. The builder only creates files in a new directory under `work/`. It never writes a physical drive.

The [NVIDIA Jetson Linux R36.3 release](https://developer.nvidia.com/embedded/jetson-linux-r363) supplies the kernel, matching drivers and CUDA libraries. The root filesystem comes from Ubuntu 22.04 arm64. The [UEFI boot path](https://docs.nvidia.com/jetson/archives/r36.3/DeveloperGuide/SD/Bootloader/UEFI.html) uses GRUB and the board device tree. No onboard boot firmware changes are required on a compatible unit.

## Check the GPU after login

```bash
check-gpu --info
check-gpu
```

The second command asks the [CUDA driver](https://docs.nvidia.com/cuda/archive/12.2.0/cuda-driver-api/group__CUDA__EXEC.html) to compile a small kernel, calculate two sums and copy the results back to CPU memory. Only a correct result on both inputs prints `PASS`.
