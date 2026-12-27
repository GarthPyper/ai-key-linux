#!/usr/bin/python3
"""Send a single solid-color request to a matching stock internal panel."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import termios
import tty


def packet(color):
    if not re.fullmatch("[0-9a-fA-F]{6}", color):
        raise ValueError("Use six hex digits")
    body = {"ui": {"test": "lcd", "parameter": "0x" + color.upper()}}
    return (json.dumps(body, separators=(",", ":")) + "\n").encode("ascii")


def identify():
    port = Path("/sys/bus/usb/devices/1-2").resolve(strict=True)
    if [(port / f).read_text().strip() for f in ("idVendor", "idProduct")] != ["1f9b", "1581"]:
        raise RuntimeError("Stock panel identity mismatch")
    devices = [p for p in Path("/sys/class/tty").glob("ttyACM*")
               if port in p.resolve().parents]
    if len(devices) != 1:
        raise RuntimeError("Expected one serial port on the internal panel")
    return "/dev/" + devices[0].name


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("color", help="six RGB hex digits")
    parser.add_argument("--send", action="store_true")
    args = parser.parse_args()
    line = packet(args.color)
    if not args.send:
        print(line.decode(), end="")
    else:
        fd = os.open(identify(), os.O_RDWR | os.O_NOCTTY)
        original = termios.tcgetattr(fd)
        try:
            fcntl.ioctl(fd, termios.TIOCEXCL)
            tty.setraw(fd)
            mode = termios.tcgetattr(fd)
            mode[4] = mode[5] = termios.B9600
            termios.tcsetattr(fd, termios.TCSANOW, mode)
            if os.write(fd, line) != len(line):
                raise RuntimeError("Short serial write")
            termios.tcdrain(fd)
            print("Sent one request. Check the panel visually.")
        finally:
            termios.tcsetattr(fd, termios.TCSANOW, original)
            os.close(fd)
