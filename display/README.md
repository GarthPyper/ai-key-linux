# Make the front display your own

The screen has its own microcontroller. You can [build a splash offline](#build-a-splash) with no device connected. The Linux and GPU examples work independently of the panel project.

> Read the [legal and interoperability notice](../LEGAL.md) before interacting with the installed software or changing the panel. The steps here require no factory firmware image. Use only hardware and software you have permission to work with.

**Scope** — The source targets the `11-10349-03` carrier and `11-04731-06` display board with a **GD32F470VGT6**. Check both boards and the actual chip marking. Do not infer a pinout from screen size, a ribbon label or a different product. The exact glass controller suffix is unconfirmed.

## Try a color first

This optional example sends a single color request to a compatible stock panel over USB serial. Skip it if you only want to build your own image. From your **client**, in the repository root, copy the helper to the AI Key. Use the SSH address and key from the [Linux walkthrough](../linux/README.md).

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

The helper checks internal USB path `1-2`, vendor/product `1f9b:1581` and a single associated ACM port. Check the result visually. A successful write only confirms the host sent the bytes. The [community notes on serial UI messages](https://github.com/riptidewave93/UNVR-NAS/issues/6) cover related devices. A color request cannot carry a bitmap.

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

**Stop here unless you have permission to replace the panel application and a tested, authorized recovery method independent of the SSD.** The project supplies no factory restore image. Returning to the running application before a write only tests the reset path.

Use a matching unit with stable power, a working independent OS and verified pin routing. Do not rely on an external Micro-USB connector as a recovery interface. Stop if a device is protected, a GPIO is busy or any descriptor differs. Do not change protection settings.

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

### Test the return path without writing

Run the following from the same shell. Check that the original display and serial device return. If either check fails, stop.

```bash
sudo python3 mode.py app --verified-pair "$PAIR"
sleep 2
lsusb -d 1f9b:1581
```

### Program your build

Only after checking the above, enter update mode again and reconfirm the exact target.

```bash
sudo python3 mode.py dfu --verified-pair "$PAIR"
sleep 2
sudo dfu-util -l -d 28e9:0189 -p 1-2
python3 verify.py panel.bin
```

Check the hash against your local build. **The next block overwrites the panel application.** Use only your own verified `panel.bin` and keep power connected. Run the block as a unit in Bash. It uses [dfu-util](https://dfu-util.sourceforge.net/dfu-util.1.html) to write your build, then compares exactly the bytes just programmed. It starts the application only after a match.

```bash
(
  set -eu
  test "$PAIR" = "11-10349-03/11-04731-06"
  umask 077
  tmp=$(mktemp -d)
  trap 'rm -f "$tmp/check.bin" "$tmp/panel.bin" && rmdir "$tmp"' EXIT
  cp panel.bin "$tmp/panel.bin"
  python3 verify.py "$tmp/panel.bin"
  size=$(wc -c < "$tmp/panel.bin" | tr -d "[:space:]")
  test "$size" -gt 0
  sudo dfu-util -d 28e9:0189 -p 1-2 -a 0 -s 0x08000000 -D "$tmp/panel.bin"
  sudo dfu-util -d 28e9:0189 -p 1-2 -a 0 -s "0x08000000:$size" -U "$tmp/check.bin"
  sudo cmp "$tmp/panel.bin" "$tmp/check.bin"
  sudo python3 mode.py app --verified-pair "$PAIR"
)
```

If programming or verification fails, stop and use your independent recovery method. Do not retry individual lines.

Check the image visually. After a normal Linux shutdown, cycle power and confirm that the splash appears without waiting for SSH. The simple splash application does not enumerate as a stock serial device. The Jetson and its GPU operate separately.
