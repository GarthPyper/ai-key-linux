"""Execute the compiled test pattern on an emulated CPU with passive MMIO."""
import struct
from pathlib import Path

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_SP

cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
for start, size in [(0x08000000, 0x100000), (0x20000000, 0x10000),
                    (0x40000000, 0x24000), (0x60000000, 0x21000),
                    (0xa0000000, 4096), (0xe000e000, 4096)]:
    cpu.mem_map(start, size)
binary = Path("build/panel.bin").read_bytes()
cpu.mem_write(0x08000000, binary)
stack, entry = struct.unpack_from("<II", binary)
cpu.reg_write(UC_ARM_REG_SP, stack)
commands = []
payloads = []


def capture(machine, access, address, size, value, user):
    assert size == 2
    if address == 0x60000000:
        commands.append(value)
        payloads.append([])
    else:
        assert address == 0x60020000
        payloads[-1].append(value)


cpu.hook_add(UC_HOOK_MEM_WRITE, capture, begin=0x60000000, end=0x60020001)
cpu.emu_start(entry, 0, timeout=10_000_000)
assert commands == [0x11, 0x21, 0x3a, 0x36, 0x2a, 0x2b, 0x2c, 0x29], commands
assert payloads[2:6] == [[0x55], [0x60], [0, 0, 0, 239], [0, 0, 0, 239]]
row = [0xf800] * 60 + [0x07e0] * 60 + [0x001f] * 60 + [0xffff] * 60
assert payloads[6] == row * 240
assert int.from_bytes(cpu.mem_read(0x40000400, 4), 'little') == 1
print("Emulated 57,600 RGB565 pixel writes and backlight timer enable")
