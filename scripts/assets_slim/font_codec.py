"""Compact XiaoZhi CBIN font bitmaps while preserving all glyphs and metrics."""
import struct

GLYPH = struct.Struct('<IIHHhh')


def rle(pixels):
    bits = bytearray()
    pending, used = 0, 0

    def push(value, width):
        nonlocal pending, used
        pending = (pending << width) | value
        used += width
        while used >= 8:
            used -= 8
            bits.append(pending >> used)
            pending &= (1 << used) - 1

    previous = -1
    repeated = False
    position = 0
    while position < len(pixels):
        value = pixels[position]
        if not repeated:
            push(value, 4)
            repeated = previous == value
            previous = value
            position += 1
            continue
        end = position
        while end < min(position + 73, len(pixels)) and pixels[end] == previous:
            end += 1
        run = end - position
        if run < 11:
            push((1 << run) - 1, run)
            position = end
            if position == len(pixels):
                break
            push(0, 1)
        else:
            push(0xff, 8)
            push(0x7, 3)
            push(run - 10, 6)
            position = end
            if position == len(pixels):
                break
        push(pixels[position], 4)
        previous = pixels[position]
        position += 1
        repeated = False
    if used:
        bits.append(pending << (8 - used))
    return bytes(bits)


def decode_rle(data, count):
    value = int.from_bytes(data, 'big')
    remaining = len(data) * 8

    def read(bits):
        nonlocal remaining
        remaining -= bits
        assert remaining >= 0
        return (value >> remaining) & ((1 << bits) - 1)

    output = bytearray()
    previous = -1
    repeats = 0
    repeated, counter = False, False
    while len(output) < count:
        if counter:
            repeats -= 1
            if not repeats:
                previous = read(4)
                repeated, counter = False, False
        elif repeated:
            bit = read(1)
            repeats += 1
            if bit and repeats == 11:
                repeats = read(6)
                counter = repeats != 0
                if not counter:
                    previous = read(4)
                    repeated = False
            elif not bit:
                previous = read(4)
                repeated = False
        else:
            pixel = read(4)
            repeated = previous == pixel
            repeats = 0
            previous = pixel
        output.append(previous)
    return output


def filter_rows(pixels, width):
    return pixels[:width] + bytearray(current ^ above for current, above in zip(pixels[width:], pixels))


def unpack_a4(data, count):
    return bytearray(pixel for byte in data for pixel in (byte >> 4, byte & 15))[:count]


def compress_cbin(data, use_rle=True):
    descriptor, = struct.unpack_from('<I', data, 24)
    bitmap, glyph, cmap, kern, kern_scale, field, stride = struct.unpack_from('<IIIIHHB', data, descriptor)
    bpp = (field >> 9) & 15
    assert bpp in (1, 4) and field >> 14 == 0 and stride == 0
    assert 0 <= kern < bitmap < glyph < cmap and (cmap - glyph) % GLYPH.size == 0
    source_bitmap = data[descriptor + bitmap:descriptor + glyph]
    glyph_bytes = bytearray(data[descriptor + glyph:descriptor + cmap])
    new_bitmap = bytearray()
    offsets = {}
    glyph_count = len(glyph_bytes) // GLYPH.size
    use_rle = use_rle and bpp == 4
    for at in range(0, len(glyph_bytes), GLYPH.size):
        index, _, width, height, _, _ = GLYPH.unpack_from(glyph_bytes, at)
        count = width * height
        length = (count * bpp + 7) // 8
        raw = source_bitmap[index:index + length]
        assert len(raw) == length
        if use_rle and count:
            pixels = unpack_a4(raw, count)
            rows = filter_rows(pixels, width)
            packed = rle(rows)
            recovered = decode_rle(packed, count)
            for position in range(width, len(recovered)):
                recovered[position] ^= recovered[position - width]
            assert pixels == recovered
        else:
            packed = raw
        if packed not in offsets:
            offsets[packed] = len(new_bitmap)
            new_bitmap.extend(packed)
        struct.pack_into('<I', glyph_bytes, at, offsets[packed])
    # The LVGL bit reader may speculatively read the next byte at a boundary.
    new_bitmap.extend(bytes(4 - len(new_bitmap) % 4))
    offset_shift = len(new_bitmap) - (glyph - bitmap)
    header = bytearray(data[:descriptor + bitmap])
    struct.pack_into('<II', header, descriptor + 4, glyph + offset_shift, cmap + offset_shift)
    if use_rle:
        struct.pack_into('<H', header, descriptor + 18, field | 0x4000)
    output = bytes(header) + bytes(new_bitmap) + bytes(glyph_bytes) + data[descriptor + cmap:]
    if len(output) >= len(data):
        return data, glyph_count
    assert output[descriptor + cmap + offset_shift:] == data[descriptor + cmap:]
    return output, glyph_count
