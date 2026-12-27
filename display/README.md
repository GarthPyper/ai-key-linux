# Make the front display your own

The screen boots independently of Linux. A stock panel presents a USB serial interface to the Jetson. Replacing its application changes what appears even with no SSD installed. You can stop after the color test or build your own splash without connecting any hardware.

**Scope** — The source targets the `11-10349-03` carrier and `11-04731-06` display board with a **GD32F470VGT6**. Check both boards and the actual chip marking. Do not infer a pinout from screen size, a ribbon label or a different product. The exact glass controller suffix is unconfirmed.

## Try a color first

This works only with compatible stock panel firmware. From your **client**, in the repository root, copy the helper to the AI Key. Use the SSH address and key from the [Linux walkthrough](../linux/README.md).

```bash
scp -i "$HOME/.ssh/ai-key" display/stock.py maker@"$KEY_HOST":
ssh -i "$HOME/.ssh/ai-key" maker@"$KEY_HOST"
```

On the **AI Key**, inspect the USB identity and preview a blue color request.

```bash
lsusb -d 1f9b:1581
ls -l /sys/class/tty/ttyACM*/device
python3 stock.py 0066FF
```

The helper defaults to printing the request. On the independent OS, when no other process is driving the matching panel, send one line.

```bash
sudo python3 stock.py 0066FF --send
```

The helper checks internal USB path `1-2`, vendor/product `1f9b:1581` and a single associated ACM port. Check the result visually. A successful write only confirms the host sent the bytes. A normal power cycle should return the stock display. The [community notes on serial UI messages](https://github.com/riptidewave93/UNVR-NAS/issues/6) cover related devices. A color request cannot carry a bitmap.

## Build a splash

On an **Ubuntu 24.04 development computer** from the repository root, install the embedded toolchain and build a red, green, blue and white test pattern.

```bash
sudo apt-get update
sudo apt-get install -y --no-install-recommends make gcc-arm-none-eabi binutils-arm-none-eabi python3-pil
make -C display
python3 display/verify.py build/panel.bin
```

For your own design, use an image you have permission to use. The path must be absolute or relative to `display/`.

```bash
make -C display IMAGE="$HOME/Pictures/splash.png"
python3 display/verify.py build/panel.bin
```

[convert.py](convert.py) applies photo orientation, composites transparent pixels on black, crops to a centered square and resamples to 240 × 240. Keep important details near the center. It encodes each pixel with five red bits, six green bits and five blue bits. The resulting 115,200 bytes live in flash. [panel.c](panel.c) sends them directly from flash, one pixel at a time. Building again without `IMAGE` restores the test pattern in the output file.

| Output | Purpose |
| --- | --- |
| `build/pixels.h` | Generated pixel array |
| `build/panel.elf` | Linked program with symbols |
| `build/panel.bin` | Raw Cortex-M application for this board only |

The build checks the initial stack, Thumb vectors and size. [The CPU emulation test](../tests/panel.py) checks LCD command ordering, pixel count, test colors and a timer write. It cannot validate electrical behavior, actual timing, glass orientation or flash recovery.

## How the example drives the panel

| Signal | Example mapping |
| --- | --- |
| External memory bus, AF12 | PD14–15, PD0–1, PE7–15, PD8–10 carry D0–D15 |
| Read, write, select, A16 | PD4, PD5, PD7, PD11 |
| LCD reset | PD6, high → low → high |
| Backlight | PC6, AF2, TIMER2 channel 0, 50% duty |
| Command and data | 16-bit stores to `0x60000000` and `0x60020000` |

The [GD32F470 datasheet](https://www.gd32mcu.com/data/documents/datasheet/GD32F470xx%20Datasheet_Rev2.1.pdf) and [GD32F4xx reference manual](https://raw.githubusercontent.com/CommunityGD32Cores/gigadevice-firmware-and-docs/main/GD32F4xx/GD32F4xx_User_Manual_Rev2.5.pdf#page=780) describe the MCU peripherals. The example uses an [ST7789-compatible command set](https://www.crystalfontz.com/controllers/Sitronix/ST7789V/470/), an initial orientation of `0x60` and a 0–239 window on each axis. These are board-specific choices. A shifted picture on other glass does not establish a universal 80-pixel offset.

## Optional persistent installation

> **This replaces the panel application.** The example only displays a splash. It omits the stock menus, touch handling, USB application and progress display. A programming error can leave the screen blank or unusable. Reinstalling the factory SSD cannot undo it. There is no verified universal recovery procedure. Keep the stock application if you need those features.

Proceed only on a matching unit you own, with stable power, a working independent OS, verified pin routing and a separate working recovery method. Do not rely on an external Micro-USB connector as a recovery interface. Stop if a device is protected, a GPIO is busy or any descriptor differs. Do not change protection settings.

### Check the route

On your **client**, compare the build hash with the one you will compute on the AI Key.

```bash
sha256sum build/panel.bin
scp -i "$HOME/.ssh/ai-key" display/mode.py display/verify.py build/panel.bin maker@"$KEY_HOST":
ssh -i "$HOME/.ssh/ai-key" maker@"$KEY_HOST"
```

On the **AI Key**, with the factory panel application still running, check the USB path, chip label and line ownership.

```bash
python3 verify.py panel.bin
lsusb -d 1f9b:1581
cat /sys/bus/usb/devices/1-2/{idVendor,idProduct}
sudo gpiodetect
sudo gpioinfo | grep -E 'PP\.06|PQ\.05'
dfu-util --version
```

On this carrier `tegra234-gpio` line `PP.06` is the active-low panel reset and `PQ.05` is the boot selection. Both must be unused. The [mode helper](mode.py) uses the two lines together via libgpiod 1.x. The board argument is your assertion of compatibility. Software cannot verify the markings. Entering USB firmware update mode alone does not write flash.

```bash
PAIR=11-10349-03/11-04731-06
sudo python3 mode.py dfu --verified-pair "$PAIR"
sleep 2
sudo dfu-util -l -d 28e9:0189 -p 1-2
```

Expect exactly one matching device, alternate 0, internal flash at `0x08000000` with `512*002Kg` (1 MiB). The path is the Jetson's internal USB port. An unrelated device or an STM32 example with a different USB ID is a reason to stop.

### Save two matching readbacks

From the same AI Key shell, create a new private directory and read the full panel flash twice. [dfu-util](https://dfu-util.sourceforge.net/dfu-util.1.html) calls a device-to-file transfer an **upload** (`-U`).

```bash
umask 077
SAVE=$(mktemp -d "$HOME/panel-backup.XXXXXXXX")
echo "$SAVE"
sudo dfu-util -d 28e9:0189 -p 1-2 -a 0 -s 0x08000000:1048576 -U "$SAVE/first.bin"
sudo dfu-util -d 28e9:0189 -p 1-2 -a 0 -s 0x08000000:1048576 -U "$SAVE/second.bin"
sudo chown "$USER" "$SAVE/"*.bin
test "$(stat -c %s "$SAVE/first.bin")" = 1048576 &&
cmp "$SAVE/first.bin" "$SAVE/second.bin" &&
sha256sum "$SAVE/"*.bin
```

Stop unless both reads succeeded, the full size is correct and both digests match. Blank or obviously invalid data is unusable. Keep a verified private backup off the device. Matching reads alone cannot prove recoverability. Do not publish factory images.

Before writing, test return to the application with `sudo python3 mode.py app --verified-pair "$PAIR"`. Confirm the original screen and serial device return. If anything is uncertain, end here.

### Program your build

Only after checking the above, enter update mode again and reconfirm the exact target.

```bash
sudo python3 mode.py dfu --verified-pair "$PAIR"
sleep 2
sudo dfu-util -l -d 28e9:0189 -p 1-2
python3 verify.py panel.bin
```

The **next command overwrites the panel program**. The `-D` direction is file to device. Keep power connected. Use only your own verified `panel.bin`.

```bash
sudo dfu-util -d 28e9:0189 -p 1-2 -a 0 -s 0x08000000 -D panel.bin
```

After successful completion, read back the programmed range. Do not start the application if verification fails. Use your independent recovery setup in that case.

```bash
SIZE=$(stat -c %s panel.bin)
sudo dfu-util -d 28e9:0189 -p 1-2 -a 0 -s "0x08000000:$SIZE" -U "$SAVE/check.bin" &&
sudo cmp panel.bin "$SAVE/check.bin" &&
sudo python3 mode.py app --verified-pair "$PAIR"
```

Check the image visually. After a normal Linux shutdown, cycle power and confirm that the splash appears without waiting for SSH. The simple splash application does not enumerate as a stock serial device. The Jetson and its GPU operate separately.
