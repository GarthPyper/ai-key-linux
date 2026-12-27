# Boot your own Linux system

This walkthrough uses a spare NVMe drive, a native ARM64 Ubuntu builder and a separate computer for SSH. Build everything in a disposable VM if convenient. An Apple silicon Mac running an ARM64 Ubuntu VM works as a build arrangement. The commands below assume Ubuntu 24.04 on the builder and a Linux desktop for writing the SSD.

## 1. Prepare a key and a spare drive

* Keep the working factory SSD offline and untouched. Label it. A second, blank M.2 NVMe drive that fits the enclosure lets you undo the Linux experiment by swapping drives back with power disconnected.
* Use an NVMe USB adapter that exposes **512-byte logical sectors**, an isolated Ethernet network with DHCP and an appropriate PoE++ source. Keep all original thermal pads, heatsinks and fan connections in place.
* Allow at least 30 GB free on an ext4 filesystem in the build VM. Work in a private checkout on its local disk. Shared folders often lack Linux device, ownership or permission support.

On your **SSH client**, use an existing Ed25519 key or create a new one under an unused name. Choose a passphrase. Never overwrite a key you use.

```bash
ssh-keygen -t ed25519 -f "$HOME/.ssh/ai-key"
```

Copy only `ai-key.pub` into the builder's home directory. Keep the private half on the client. If using an existing key, substitute its filenames below.

## 2. Assemble the image

On the **builder**, start in the repository root. Review [the script](build.sh) before running it as root. It bootstraps Ubuntu in a chroot and uses a private mount namespace. Do this in a disposable environment without other drives attached.

```bash
uname -m
df -h .
sudo apt-get update
sudo apt-get install -y debootstrap ubuntu-keyring dosfstools mtools gdisk fdisk \
  grub-efi-arm64-bin grub-common initramfs-tools-core curl openssh-client \
  uuid-runtime e2fsprogs
./linux/fetch.sh
sudo ./linux/build.sh "$HOME/ai-key.pub"
```

`uname -m` must say `aarch64`. Use an interactive terminal. Set the password for `maker` when prompted. You will use it for `sudo` on the device. The automated test build skips this prompt and leaves the account password locked.

The builder prints a private directory under `work/image.*`, an image path and an Ed25519 host fingerprint. Record the fingerprint separately. The builder checks both filesystems and compares both partitions inside the final image. If any step fails, discard that incomplete build. Each retry uses a new directory.

### What boots

1. The existing board firmware looks for the ARM64 EFI fallback file `EFI/BOOT/BOOTAA64.EFI`. [NVIDIA's UEFI documentation](https://docs.nvidia.com/jetson/archives/r36.3/DeveloperGuide/SD/Bootloader/UEFI.html) describes the Jetson boot environment. This recipe assumes the board already accepts this boot path and supplies its own device tree.
2. GRUB uses [an embedded configuration](grub.cfg) to load `Image` and `initrd` from the 256 MiB FAT partition. It finds the 8 GiB ext4 root partition by UUID.
3. The early userspace loads PCIe, NVMe, temperature support and the fan driver. Ubuntu starts systemd, gets a wired DHCP lease and starts SSH once cooling passes its checks.
4. The [pinned NVIDIA packages](nvidia.sha256) supply kernel `5.15.136-tegra` and matching modules and libraries from [Jetson Linux R36.3](https://developer.nvidia.com/embedded/jetson-linux-r363). The builder extracts selected files without running any board update scripts. Ubuntu packages use Jammy, Jammy updates and security archives. This manual assembly does not register the NVIDIA payloads with apt.

## 3. Write only the spare SSD

On the **Linux builder**, replace the example directory with the printed one. The private directory belongs to root. Export just the final image to a private location accessible to the desktop disk utility.

```bash
BUILD="$PWD/work/image.REPLACE_ME"
sudo sh -c 'cd "$1" && sha256sum -c SHA256SUMS' sh "$BUILD"
IMAGE_DIR=$(mktemp -d "$HOME/ai-key.XXXXXXXX")
sudo install -m 600 -o "$(id -u)" -g "$(id -g)" "$BUILD/ai-key.img" "$IMAGE_DIR/ai-key.img"
echo "$IMAGE_DIR"
lsblk -o NAME,PATH,MODEL,SERIAL,TRAN,SIZE,LOG-SEC,MOUNTPOINTS
```

Connect the spare and repeat `lsblk`. Confirm its model, serial, size and sector size. Stop if you cannot distinguish it from the system disk. If using a VM, pass through only the spare enclosure to the desktop performing the restore.

1. In GNOME Disks, select the **whole spare drive**. Unmount its volumes. Select **Restore Disk Image** and choose the private `ai-key.img`. Confirm the target again. **This erases the selected disk.**
2. After completion, eject and reconnect the enclosure. Leave both partitions unmounted. Compare the written data using the stable whole-drive link under `/dev/disk/by-id/`. Replace the placeholder. Avoid a link ending in `-part1` or `-part2`.

```bash
ls -l /dev/disk/by-id/
DISK=/dev/disk/by-id/REPLACE_WITH_VERIFIED_SPARE
lsblk -o PATH,MODEL,SERIAL,SIZE,LOG-SEC,MOUNTPOINTS "$DISK"
sudo cmp -n "$(stat -c %s "$IMAGE_DIR/ai-key.img")" "$IMAGE_DIR/ai-key.img" "$DISK" && echo "Image matches"
```

A short image leaves unused space and a secondary GPT header at the end of the image. If the disk utility already moved the header, a whole-image comparison can differ. Compare the two actual partitions before proceeding.

```bash
sudo cmp "$BUILD/esp.img" "${DISK}-part1" &&
sudo cmp "$BUILD/root.img" "${DISK}-part2" && echo "Both partitions match"
sudo sgdisk -v "$DISK"
```

If **both partitions match** and the only GPT issue is the secondary header position, `sudo sgdisk -e "$DISK"` moves it to the end of the verified spare. Recheck with `sudo sgdisk -v "$DISK"`. Leave the extra capacity unused for the first boot. Stop on unexplained differences. Eject the drive safely.

## 4. Boot and log in

Disconnect all power. Fit the spare, check the blower cable and reassemble. Connect PoE++ and watch the first boot. If the fan stalls, the unit repeatedly resets or the enclosure heats rapidly, disconnect power. A logo alone tells you little about Linux because the display has its own processor.

Find the new `ai-key` lease in your router's DHCP list. On your **SSH client**, substitute its address. Compare the fingerprint against your build record before accepting it.

```bash
KEY_HOST=REPLACE_WITH_DHCP_ADDRESS
ssh -o HostKeyAlgorithms=ssh-ed25519 -i "$HOME/.ssh/ai-key" maker@"$KEY_HOST"
```

On the **AI Key**, check the OS and fan before running a workload.

```bash
uname -a
findmnt /
ip -br address
systemctl status cooling.service --no-pager
sudo journalctl -b -u cooling.service -n 10 --no-pager
sudo -i
id -u
exit
```

A working root shell prints `0`. SSH uses your public key. Direct root SSH and password SSH are disabled. Continue to the [GPU test](../gpu/README.md).

## 5. Update software over SSH

From your **client**, copy a script to the ordinary user's home directory. Run it without reopening the enclosure.

```bash
scp -i "$HOME/.ssh/ai-key" gpu/check.py maker@"$KEY_HOST":check-next.py
ssh -i "$HOME/.ssh/ai-key" maker@"$KEY_HOST" 'python3 check-next.py'
```

Keep application changes separate from boot changes. This builder puts the live kernel and initramfs on the EFI partition. Rebuilding a file under `/boot` alone won't update that partition. Use another spare to test boot changes. The pinned kernel is an older development baseline. Review [NVIDIA's release and package guidance](https://docs.nvidia.com/jetson/archives/r36.3/DeveloperGuide/SD/SoftwarePackagesAndTheUpdateMechanism.html) before changing it. Keep the device off untrusted networks.

## Troubleshooting and rollback

| Symptom | Check |
| --- | --- |
| No DHCP lease | Confirm the spare reads back correctly, the switch provides PoE++ and the correct VLAN offers DHCP. Check whether the board supports this EFI path. |
| Ethernet but no SSH | Check for a power cycle or cooling failure first. SSH depends on `cooling.service`. Confirm the exact public key supplied at build time. |
| Unit powers off | The [early fan script](early-fan) expects an ADT7475 at `1-002e`. Confirm the board revision. The [monitor](cooling.py) requires CPU and junction temperatures and two valid tachometer samples. |
| New SSH fingerprint | Each build generates fresh host keys. Compare against a trusted local build record before updating the client entry. |

The [ADT7475 driver](https://github.com/gregkh/linux/blob/v5.15.136/drivers/hwmon/adt7475.c) uses `pwm1_enable=0` for **forced full speed**. Writing zero to the duty register `pwm1` would have a different effect. The [driver documentation](https://docs.kernel.org/hwmon/adt7475.html) describes the sensor update interval. This example uses an 80 °C software shutdown policy, allows initial spin-up and requests poweroff if feedback is lost. It leaves hardware trip points alone. A failed boot can prevent software monitoring from running.

For a normal shutdown run `sudo poweroff` on the device. Wait for shutdown, disconnect power and reinstall the untouched original SSD to return to the appliance OS. A drive swap cannot restore changes to independent panel flash.
