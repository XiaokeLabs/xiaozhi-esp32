#!/usr/bin/env python3
"""Compact a stock v2.6.0 assets partition and package a rebuilt App for XiaoKe Core."""
from argparse import ArgumentParser
from functools import lru_cache
from hashlib import md5
from io import BytesIO
import json
from pathlib import Path
import struct
import sys

from PIL import Image, ImageChops

from font_codec import compress_cbin
from formats import assets_entries, digest, partition_rows

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_default_assets import pack_assets_entries

SDK_SUBTYPE = {1: 'phy', 2: 'nvs', 0x81: 'fat', 0x82: 'spiffs', 0x83: 'littlefs'}


@lru_cache(maxsize=12)
def compact_font(data, allow_rle):
    return compress_cbin(data, allow_rle)


def compact_assets(original, panel, emoji_root, preserve_emotion_size=False):
    before = assets_entries(original)
    after = before.copy()
    info = json.loads(before['index.json'][0])
    image_changes = []
    processed_images = set()
    emote = any(name.endswith(('.eaf', '.aaf')) for name in before)
    font = info.get('text_font')
    if font:
        binary, width, height = before[font]
        slim, _ = compact_font(binary, not emote)
        after[font] = (slim, width, height)
    for item in info.get('emoji_collection', []):
        name = item.get('file', '')
        if not name.endswith('.png') or name not in after or name in processed_images:
            continue
        processed_images.add(name)
        data, width, height = before[name]
        with Image.open(BytesIO(data)) as picture:
            original_image = picture.convert('RGBA')
        native = original_image
        if not preserve_emotion_size and panel['width'] and panel['height']:
            short_side = min(panel['width'], panel['height'])
            original_size = max(native.size)
            limit = min(128, int(short_side * .42), int(panel['height'] * .40))
            target = min(limit, max(round(original_size * 1.22), round(short_side * .20)))
            if target > original_size and 3 * original_size < short_side:
                for size in (32, 64, 128):
                    master_path = emoji_root / f'png/noto-color-emoji_{size}' / name
                    if size < target or not master_path.is_file():
                        continue
                    with Image.open(master_path) as master:
                        if max(master.size) >= target:
                            native = master.convert('RGBA')
                            native.thumbnail((target, target), Image.Resampling.LANCZOS)
                    break
        with BytesIO() as stream:
            native.save(stream, format='PNG', optimize=True)
            rebuilt = stream.getvalue()
        if native.size == original_image.size:
            assert ImageChops.difference(native, original_image).getbbox(alpha_only=False) is None
            rebuilt = min((data, rebuilt), key=len)
        after[name] = (rebuilt, width, height)
        image_changes.append({'file': name, 'old': list(original_image.size), 'new': list(native.size)})
    packed = pack_assets_entries(after)
    if len(packed) >= len(original):
        # Keep any savings already proven for the font when the particular
        # board's PNG increase would outweigh all of the savings.
        for image in image_changes:
            name = image['file']
            after[name] = before[name]
            image['new'] = image['old']
        packed = pack_assets_entries(after)
    assert assets_entries(packed) == after and before.keys() == after.keys()
    assert len(packed) <= len(original)
    for name, value in before.items():
        if name != font and name not in processed_images:
            assert after[name] == value
    return packed, {
        'old_bytes': len(original),
        'new_bytes': len(packed),
        'font_bytes': [len(before[font][0]), len(after[font][0])] if font else None,
        'images': image_changes,
        'emote': emote,
    }


def source_table(parts):
    rows = b''.join(
        struct.pack('<HBBII16sI', 0x50aa, part['type'], part['subtype'], part['offset'],
                    part['size'], part['label'].encode(), part['flags'])
        for part in parts
    )
    return (rows + b'\xeb\xeb' + b'\xff' * 14 + md5(rows).digest()).ljust(4096, b'\xff')


def align_to_sector(offset):
    return (offset + 4095) & ~4095


def assets_reservation(stock_size, stock_bytes, packed_bytes):
    # Preserve enough room to reinstall the original shipped resources and
    # allow a quarter MiB for ordinary asset updates. Align to an MMU page.
    minimum = max(stock_bytes, packed_bytes)
    target = (minimum + 256 * 1024 + 0xffff) & ~0xffff
    reserved = min(stock_size, target)
    assert minimum <= reserved <= stock_size
    return reserved


def envelope(sdk, executable, stock, panel, emoji_root, preserve_emotion_size=False):
    old_rows = partition_rows(stock)
    new_rows = partition_rows(sdk)
    old_app = next(part for part in old_rows if part['type'] == 0)
    new_app = next(part for part in new_rows if part['type'] == 0)
    assert new_app == old_app and len(executable) <= new_app['size']
    start = old_app['offset']
    assert stock[start] == executable[0] == 0xe9
    assert stock[start + 12:start + 19] == executable[12:19], 'Chip or revision compatibility differs from the original'
    old_data = {part['label']: part for part in old_rows if part['type'] == 1}
    assert old_data == {part['label']: part for part in new_rows if part['type'] == 1}
    parts = []
    payloads = [(new_app['offset'], executable)]
    resources = []
    review = {'old_bytes': 0, 'new_bytes': 0, 'images': [], 'assets_partition': None}
    for row in old_rows:
        if row['type'] == 0:
            if row != old_app:
                continue
        elif row['subtype'] != 0:
            start = row['offset']
            binary = stock[start:start + row['size']].rstrip(b'\xff')
            if row['label'] == 'assets' and binary:
                limit = 12 + struct.unpack_from('<I', stock, start + 8)[0]
                assert limit <= row['size'], 'Assets data exceeds its stock partition'
                resources_bytes = stock[start:start + limit]
                binary, review = compact_assets(resources_bytes, panel, emoji_root, preserve_emotion_size)
                reserved = assets_reservation(row['size'], len(resources_bytes), len(binary))
                review['assets_partition'] = {'original': row['size'], 'reserved': reserved}
                # The source table describes package bytes. The Core planner
                # lays out the target partition independently.
                row = {**row, 'offset': align_to_sector(new_app['offset'] + new_app['size']), 'size': reserved}
            if binary:
                payloads.append((row['offset'], binary))
            resources.append({
                'type': 'data', 'subtype': SDK_SUBTYPE[row['subtype']], 'label': row['label'],
                'source_offset': row['offset'], 'size': row['size'], 'copy_size': len(binary),
                'sha256': digest(binary),
            })
        parts.append(row)
    parts.sort(key=lambda part: part['offset'])
    assert all(first['offset'] + first['size'] <= second['offset'] for first, second in zip(parts, parts[1:]))
    assert all(part['flags'] == 0 for part in parts)
    table = source_table(parts)
    size = max(offset + len(payload) for offset, payload in payloads)
    packed = bytearray(b'\xff' * size)
    packed[:0x8000] = sdk[:0x8000]
    packed[0x8000:0x9000] = table
    for offset, payload in payloads:
        packed[offset:offset + len(payload)] = payload
    packed = bytes(packed)
    assert partition_rows(packed) == parts
    for resource in resources:
        if resource['label'] == 'assets' and resource['copy_size']:
            start = resource['source_offset']
            assets_entries(packed[start:start + resource['copy_size']])
    app = {
        'label': new_app['label'], 'source_offset': new_app['offset'], 'partition_size': new_app['size'],
        'image_size': len(executable), 'sha256': digest(executable),
    }
    return packed, table, app, resources, review


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True, help='Unmodified stock merged BIN for the board')
    parser.add_argument('--sdk-image', type=Path, required=True, help='Rebuilt merged BIN or its first 0x9000 bytes')
    parser.add_argument('--executable', type=Path, required=True, help='Standalone xiaozhi.bin from the same build')
    parser.add_argument('--width', type=int, required=True)
    parser.add_argument('--height', type=int, required=True)
    parser.add_argument('--emoji-root', type=Path, default=ROOT / 'managed_components/78__xiaozhi-fonts')
    parser.add_argument('--preserve-emotion-size', action='store_true', help='Keep the original PNG sizes for a constrained layout')
    parser.add_argument('--output', type=Path, required=True, help='Create a new directory for the BIN and its report')
    args = parser.parse_args()
    if not __debug__:
        parser.error('Run with binary integrity assertions enabled')
    if min(args.width, args.height) < 0 or bool(args.width) != bool(args.height):
        parser.error('Use positive native dimensions, or 0 for both on a board without a screen')
    stock = args.stock.read_bytes()
    sdk_image = args.sdk_image.read_bytes()
    executable = args.executable.read_bytes()
    if len(executable) < 24 or executable[0] != 0xe9:
        parser.error('The standalone executable must contain an ESP image header')
    if len(sdk_image) != 0x9000:
        app_start = next(row['offset'] for row in partition_rows(sdk_image) if row['type'] == 0)
        if sdk_image[app_start:app_start + len(executable)] != executable:
            parser.error('The standalone executable does not match the rebuilt merged image')
    panel = {'width': args.width, 'height': args.height}
    firmware, table, app, resources, assets = envelope(
        sdk_image, executable, stock, panel, args.emoji_root, args.preserve_emotion_size,
    )
    args.output.mkdir(parents=True)
    (args.output / 'app.bin').write_bytes(firmware)
    (args.output / 'source.tbl').write_bytes(table)
    report = {'size': len(firmware), 'sha256': digest(firmware), 'install': {'app': app, 'partitions': resources},
              'assets': assets}
    (args.output / 'package-report.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
