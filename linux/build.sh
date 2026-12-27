#!/bin/bash
# Run in a disposable native ARM64 Ubuntu VM with a private copy of the repo.
set -euo pipefail
export LC_ALL=C DEBIAN_FRONTEND=noninteractive
if [[ $(uname -sm) != "Linux aarch64" || $EUID != 0 || $# != 1 ]]; then
    echo "Use sudo ./linux/build.sh /path/to/ed25519.pub on ARM64 Linux" >&2
    exit 1
fi
if [[ ! -f $1 || $1 != *.pub ]] || ! ssh-keygen -lf "$1" >/dev/null; then
    echo "Supply one Ed25519 public key" >&2
    exit 1
fi
key=$(awk 'NR==1 && $1=="ssh-ed25519" {print $1,$2}' "$1")
[[ -n $key ]] || exit 1
if [[ ${PRIVATE_MOUNTS:-} != yes ]]; then
    exec unshare --mount --propagation private env PRIVATE_MOUNTS=yes "$0" "$1"
fi
cd "$(dirname "$0")/.."
src=$PWD
packages=$src/work/packages
(cd "$packages" && sha256sum -c "$src"/linux/{nvidia,hwmon}.sha256)
out=$(mktemp -d "$src/work/image.XXXXXXXX")
echo "Private build directory $out"
root=$out/root
vendor=$out/bsp
kernel=5.15.136-tegra
run() { chroot "$root" /usr/bin/env PATH=/usr/sbin:/usr/bin:/sbin:/bin "$@"; }

debootstrap --arch=arm64 --merged-usr --variant=minbase --include=ca-certificates \
    jammy "$root" https://ports.ubuntu.com/ubuntu-ports
for fs in dev proc sys; do mount --rbind "/$fs" "$root/$fs"; done
printf '#!/bin/sh\nexit 101\n' > "$root/usr/sbin/policy-rc.d"
chmod 755 "$root/usr/sbin/policy-rc.d"
for suite in jammy jammy-updates jammy-security; do
    echo "deb https://ports.ubuntu.com/ubuntu-ports $suite main universe"
done > "$root/etc/apt/sources.list"
run apt-get update
run apt-get -y dist-upgrade
run apt-get -y --no-install-recommends install systemd-sysv udev openssh-server sudo \
    python3 iproute2 initramfs-tools busybox kmod build-essential libssl-dev libelf-dev \
    bc usbutils dfu-util gpiod python3-libgpiod libegl1 libexpat1 libvulkan1 libxext6 \
    libnuma1 libdrm2 pciutils e2fsprogs zstd
run apt-get clean
rm "$root/usr/sbin/policy-rc.d"

# Extract payloads only. Never run vendor post-install scripts on this carrier.
while read -r digest path; do
    dpkg-deb -x "$packages/$path" "$vendor"
done < linux/nvidia.sha256
cp -a "$vendor"/usr/src/. "$root/usr/src/"
cp -a "$vendor"/lib/modules "$vendor"/lib/firmware "$root/usr/lib/"
cp -a "$vendor"/usr/lib/modules/. "$root/usr/lib/modules/"
cp -a "$vendor"/usr/lib/aarch64-linux-gnu/nvidia "$root/usr/lib/aarch64-linux-gnu/"
echo /usr/lib/aarch64-linux-gnu/nvidia > "$root/etc/ld.so.conf.d/jetson.conf"
install -Dm644 "$vendor/etc/udev/rules.d/99-tegra-devices.rules" "$root/etc/udev/rules.d/99-tegra-devices.rules"
run groupadd -f debug
run ldconfig
run python3 -c 'import ctypes; ctypes.CDLL("libcuda.so.1"); ctypes.CDLL("libnvidia-ptxjitcompiler.so.1")'

# Compile the missing hwmon drivers against this exact NVIDIA kernel.
mkdir "$root/usr/src/blower"
cp "$packages"/{hwmon-vid,adt7475}.c "$root/usr/src/blower/"
echo 'obj-m := hwmon-vid.o adt7475.o' > "$root/usr/src/blower/Makefile"
headers=$(run find /usr/src -name Module.symvers -printf '%h')
test -d "$root/$headers"
run make -C "$headers" M=/usr/src/blower ARCH=arm64 modules
install -Dm644 -t "$root/lib/modules/$kernel/extra" "$root"/usr/src/blower/*.ko
run depmod -a "$kernel"
early='tegra-bpmp-thermal hwmon-vid adt7475 phy-tegra194-p2u pcie-tegra194 nvme-core nvme'
late='r8168 cdc-acm host1x mc-utils nvsciipc nvmap nvgpu'
for module in $early $late; do
    run modprobe --set-version "$kernel" --show-depends "$module"
done
[[ $(run modinfo -k "$kernel" -n host1x) == */updates/* ]]
printf '%s\n' $early >> "$root/etc/initramfs-tools/modules"
printf '%s\n' $late > "$root/etc/modules-load.d/jetson.conf"
echo 'blacklist r8169' > "$root/etc/modprobe.d/ethernet.conf"
install -Dm755 linux/early-fan "$root/etc/initramfs-tools/scripts/init-premount/early-fan"
install -Dm755 linux/cooling.py "$root/usr/local/sbin/check-cooling"
install -Dm644 linux/cooling.service "$root/etc/systemd/system/cooling.service"
install -Dm755 gpu/check.py "$root/usr/local/bin/check-gpu"
mkdir -p "$root/etc/systemd/system/ssh.service.d" "$root/etc/systemd/network"
printf '[Unit]\nRequires=cooling.service\nAfter=cooling.service\n' > "$root/etc/systemd/system/ssh.service.d/cooling.conf"
printf '[Match]\nName=eth* en*\n[Network]\nDHCP=ipv4\n' > "$root/etc/systemd/network/20-wired.network"
echo ai-key > "$root/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 ai-key\n::1 localhost\n' > "$root/etc/hosts"
run useradd -m -s /bin/bash -G sudo,video,render maker
run passwd -l root
run install -d -m700 -o maker -g maker /home/maker/.ssh
echo "$key" > "$root/home/maker/.ssh/authorized_keys"
run chown maker:maker /home/maker/.ssh/authorized_keys
run chmod 600 /home/maker/.ssh/authorized_keys
cat > "$root/etc/ssh/sshd_config.d/00-local.conf" <<'CONF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
AuthenticationMethods publickey
CONF
if [[ -t 0 ]]; then
    echo "Choose a local password for maker to use with sudo"
    run passwd maker
else
    echo 'Non-interactive test build. Keeping maker locked.'
    run passwd -l maker
fi
run ssh-keygen -A
run mkdir -p /run/sshd
run /usr/sbin/sshd -t -f /etc/ssh/sshd_config
run systemctl enable systemd-networkd systemd-resolved cooling.service ssh.service
run systemd-analyze --man=no verify cooling.service ssh.service
ln -sf /run/systemd/resolve/stub-resolv.conf "$root/etc/resolv.conf"
: > "$root/etc/machine-id"
rm -f "$root/var/lib/dbus/machine-id"

uuid=$(uuidgen)
printf 'UUID=%s / ext4 defaults 0 1\n' "$uuid" > "$root/etc/fstab"
cp "$root/$headers/.config" "$root/boot/config-$kernel"
run mkinitramfs -c gzip -o /boot/initrd "$kernel"
lsinitramfs "$root/boot/initrd" > "$out/contents"
for item in early-fan adt7475.ko nvme.ko pcie-tegra194.ko tegra-bpmp-thermal.ko; do
    grep -F "/$item" "$out/contents"
done
for fs in sys proc dev; do umount -R "$root/$fs"; done

# All filesystem tools below operate on fresh ordinary files.
cd "$out"
truncate -s 256M esp.img
mkfs.vfat -F32 -n AIKEY esp.img
fat=$(blkid -p -s UUID -o value esp.img)
sed -e "s/@ESP@/$fat/g" -e "s/@ROOT@/$uuid/g" "$src/linux/grub.cfg" > grub.cfg
grub-mkstandalone -O arm64-efi -o BOOTAA64.EFI "boot/grub/grub.cfg=grub.cfg"
mmd -i esp.img ::/EFI ::/EFI/BOOT
mcopy -i esp.img BOOTAA64.EFI ::/EFI/BOOT/
mcopy -i esp.img "$vendor/boot/Image" "$root/boot/initrd" ::/
mdir -i esp.img ::/
fsck.fat -n esp.img
truncate -s 8G root.img
mkfs.ext4 -F -O ^orphan_file -U "$uuid" -L linux -d "$root" root.img
e2fsck -fn root.img
truncate -s 8450M ai-key.img
sfdisk ai-key.img <<'GPT'
label: gpt
start=2048,size=524288,type=U
start=526336,size=16777216,type=L
GPT
dd if=esp.img of=ai-key.img bs=1M seek=1 conv=notrunc,sparse
dd if=root.img of=ai-key.img bs=1M seek=257 conv=notrunc,sparse
sgdisk -v ai-key.img
cmp -n 268435456 esp.img ai-key.img 0 1048576
cmp -n 8589934592 root.img ai-key.img 0 269484032
sha256sum ai-key.img > SHA256SUMS
echo "Private disk image $out/ai-key.img"
echo "Compare this host fingerprint on first login"
ssh-keygen -lf "$root/etc/ssh/ssh_host_ed25519_key.pub"
