"""Check the linked image before considering any programming operation."""
import hashlib
import struct
import sys
from pathlib import Path


def inspect(blob):
    if not 115264 <= len(blob) <= 1048576:
        raise ValueError("Unexpected size")
    stack, *vectors = struct.unpack_from("<16I", blob)
    if stack != 0x20010000:
        raise ValueError("Unexpected stack location")
    for address in vectors:
        if not (address & 1 and 0x08000040 <= address < 0x08000000 + len(blob)):
            raise ValueError("Invalid Thumb vector")
    return hashlib.sha256(blob).hexdigest()


if __name__ == "__main__":
    print("Panel SHA256", inspect(Path(sys.argv[1]).read_bytes()))
