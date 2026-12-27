#!/usr/bin/python3
"""Validate cooling before SSH and keep checking it while Linux is up."""
import os
import socket
import sys
import time
from pathlib import Path

BUS = Path("/sys/bus/i2c/devices/1-002e")
ZONES = Path("/sys/class/thermal")
LIMIT = 80_000  # Bench policy in millicelsius. Leave hardware trip points alone.


def read(path):
    # One read. An idle accelerator can return EAGAIN.
    with path.open("rb", buffering=0) as f:
        return os.pread(f.fileno(), 128, 0).decode("ascii").strip()


def hottest(root):
    values = {}
    for zone in root.glob("thermal_zone*"):
        try:
            name = read(zone / "type")
            temperature = int(read(zone / "temp"))
        except (OSError, ValueError):
            continue
        if temperature > 0:
            values[name] = temperature
    if not {"cpu-thermal", "tj-thermal"} <= values.keys():
        raise RuntimeError("CPU or junction reading unavailable")
    peak = max(values.values())
    if peak >= LIMIT:
        raise RuntimeError(f"High temperature {peak / 1000:.1f} C")
    return peak


def locate(bus):
    if read(bus / "name") != "adt7475" or (bus / "driver").resolve(strict=True).name != "adt7475":
        raise RuntimeError("Wrong controller")
    monitor, = (bus / "hwmon").glob("hwmon*")
    if read(monitor / "name") != "adt7475":
        raise RuntimeError("Unexpected monitor")
    return monitor


def notify(text):
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as channel:
        channel.connect(os.environ["NOTIFY_SOCKET"].replace("@", "\0", 1))
        channel.sendall(text.encode())


def supervise(monitor):
    # This specific driver defines enable=0 as forced full speed.
    # Never put a zero in the duty register.
    (monitor / "pwm1_enable").write_text("0\n")
    streak = 0
    ready = False
    deadline = time.monotonic() + 16
    while True:
        time.sleep(2.25)
        peak = hottest(ZONES)
        if read(monitor / "pwm1_enable") != "0":
            raise RuntimeError("Controller changed modes")
        speed = int(read(monitor / "fan1_input"))
        print(f"{speed} RPM, {peak / 1000:.1f} C", flush=True)
        if 1000 <= speed <= 30000:
            streak += 1
        else:
            streak = 0
        if ready and not streak:
            raise RuntimeError("Lost fan feedback")
        if not ready and time.monotonic() >= deadline:
            raise RuntimeError("No stable fan speed")
        if not ready and streak >= 2:
            notify("READY=1")
            ready = True
        if ready:
            notify(f"WATCHDOG=1\nSTATUS={speed} RPM, {peak / 1000:.1f} C")


if __name__ == "__main__":
    try:
        supervise(locate(BUS))
    except Exception as error:
        sys.exit(f"Cooling failed. {error}")
