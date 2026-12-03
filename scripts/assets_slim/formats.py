"""Readers for the stock assets container and ESP-IDF partition table."""
from hashlib import sha256
import struct


def digest(data):
    return sha256(data).hexdigest()


def assets_entries(blob, name_width=32):
    count, checksum, length = struct.unpack_from('<III', blob)
    entry = struct.Struct(f'<{name_width}sIIHH')
    table_size = count * entry.size
    assert 0 < count <= 512 and 0 < table_size <= length <= len(blob) - 12
    payload = blob[12:12 + length]
    assert sum(payload) & 0xffff == checksum
    result = {}
    end_next = table_size
    for pos in range(0, table_size, entry.size):
        raw, size, data_offset, width, height = entry.unpack_from(payload, pos)
        name = raw.split(b'\0', 1)[0].decode()
        start = table_size + data_offset
        end = start + 2 + size
        assert name and name not in result and table_size <= start < end <= length
        assert payload[start:start + 2] == b'ZZ'
        end_next = max(end_next, end)
        result[name] = (payload[start + 2:end], width, height)
    assert end_next == length
    return result


def partition_rows(image):
    layout = image[0x8000:0x9000]
    data = []
    for at in range(0, len(layout), 32):
        marker, section, subtype, offset, size, name, flags = struct.unpack_from('<HBBII16sI', layout, at)
        if marker != 0x50AA:
            break
        data.append(dict(label=name.split(b'\0', 1)[0].decode(), type=section,
                         subtype=subtype, offset=offset, size=size, flags=flags))
    assert data
    return data
