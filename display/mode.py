#!/usr/bin/python3
"""Select the panel's application or factory USB boot mode. No flash writes."""
import argparse
from pathlib import Path
import subprocess
import time


def find(name):
    chip, offset = subprocess.check_output(["gpiofind", name], text=True).split()
    return chip, int(offset)


def select(mode):
    import gpiod  # Jammy libgpiod 1.x
    reset_chip, reset = find("PP.06")
    boot_chip, boot = find("PQ.05")
    chip = gpiod.Chip(reset_chip)
    if reset_chip != boot_chip or chip.label() != "tegra234-gpio" or reset == boot:
        raise RuntimeError("Unexpected GPIO controller")
    lines = chip.get_lines([reset, boot])
    strap = int(mode == "dfu")
    # Active-low reset. Assert reset with boot selected, then release reset.
    lines.request(consumer="panel-mode", type=gpiod.LINE_REQ_DIR_OUT,
                  default_vals=[0, strap])
    try:
        time.sleep(0.1)
        lines.set_values([1, strap])
        time.sleep(0.5)
        lines.set_values([1, 0])
    finally:
        lines.release()
        chip.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["dfu", "app"])
    parser.add_argument("--verified-pair", required=True,
                        choices=["11-10349-03/11-04731-06"])
    args = parser.parse_args()
    if b"nvidia,tegra234" not in Path("/proc/device-tree/compatible").read_bytes():
        parser.error("Requires a matching Tegra234 carrier")
    select(args.mode)
