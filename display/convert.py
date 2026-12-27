"""Pack a local image as RGB565, one scan line per row of C source."""
import sys


def rgb565(red, green, blue):
    return (red >> 3) << 11 | (green >> 2) << 5 | (blue >> 3)


def rows(path=None):
    if not path:
        colors = [0xf800, 0x07e0, 0x001f, 0xffff]
        for _ in range(240):
            yield [colors[x // 60] for x in range(240)]
        return
    from PIL import Image, ImageOps
    with Image.open(path) as original:
        image = ImageOps.exif_transpose(original).convert("RGBA")
        base = Image.new("RGB", image.size, "black")
        base.paste(image, mask=image.getchannel("A"))
        square = ImageOps.fit(base, (240, 240), method=Image.Resampling.LANCZOS)
        for y in range(240):
            yield [rgb565(*square.getpixel((x, y))) for x in range(240)]


if __name__ == "__main__":
    print("static const uint16_t pixels[240 * 240] = {")
    for row in rows(*sys.argv[1:]):
        print(",".join(f"0x{pixel:04x}" for pixel in row) + ",")
    print("};")
