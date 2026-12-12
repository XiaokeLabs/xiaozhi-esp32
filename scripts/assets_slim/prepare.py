#!/usr/bin/env python3
"""Generate the v2.6.0 build overlay in a new directory for an isolated SDK build."""
from argparse import ArgumentParser
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

from PIL import ImageFont

from formats import assets_entries, digest, partition_rows

SOURCE = Path(__file__).resolve().parents[2]

def boot_font(panel, font_source):
    width,height=panel['width'],panel['height']
    limit=38 if panel.get('screen')=='hub75' else height//2
    requested=min(80,max(34,round(min(width,height)*0.22)),width-10,limit)
    if requested<=30:
        return None
    face=ImageFont.truetype(str(font_source),size=requested)
    axes=face.get_variation_axes()
    if axes:
        face.set_variation_by_axes([400 if axis['name']==b'Weight' else axis['default'] for axis in axes])
    box=face.getmask('\uf5d0',mode='L')
    w,h=box.size
    assert 0<w<=width-8 and 0<h<=height//2 and max(box)>0
    pixels=[min(15,(v+8)//17) for v in box]
    if len(pixels)%2:
        pixels.append(0)
    encoded=[a*16+b for a,b in zip(pixels[::2],pixels[1::2])]
    lines=['    '+', '.join(f'0x{x:02x}' for x in encoded[i:i+16])+','
           for i in range(0,len(encoded),16)]
    return f'''#pragma once
#include "lvgl.h"

// Material Symbols Outlined, Robot 2. Rasterized from the outline at {requested} px.
static const uint8_t kSlimRobotPixels[] = {{
{chr(10).join(lines)}
}};
static const lv_font_fmt_txt_glyph_dsc_t kSlimRobotGlyphs[] = {{
    {{}},
    {{.bitmap_index = 0, .adv_w = {w*16}, .box_w = {w}, .box_h = {h}, .ofs_x = 0, .ofs_y = 0}},
}};
static const lv_font_fmt_txt_cmap_t kSlimRobotCmaps[] = {{
    {{.range_start = 0xf5d0, .range_length = 1, .glyph_id_start = 1,
      .type = LV_FONT_FMT_TXT_CMAP_FORMAT0_TINY}},
}};
static const lv_font_fmt_txt_dsc_t kSlimRobotDescriptor = {{
    .glyph_bitmap = kSlimRobotPixels,
    .glyph_dsc = kSlimRobotGlyphs,
    .cmaps = kSlimRobotCmaps,
    .cmap_num = 1,
    .bpp = 4,
    .bitmap_format = LV_FONT_FMT_TXT_PLAIN,
}};
static const lv_font_t kSlimBootRobot = {{
    .get_glyph_dsc = lv_font_get_glyph_dsc_fmt_txt,
    .get_glyph_bitmap = lv_font_get_bitmap_fmt_txt,
    .line_height = {h},
    .base_line = 0,
    .dsc = &kSlimRobotDescriptor,
}};
'''


def mono_emotion_font(panel, font_source, emoji_root):
    w,h=panel['width'],panel['height']
    size=min(62,max(34,round(min(w,h)*.22)),w-10,h//2)
    if size<=30:
        return None
    original=emoji_root/'mappings/emoji.json'
    codepoints=sorted({int(value,16) for value in json.loads(original.read_text()).values()})
    face=ImageFont.truetype(str(font_source),size=size)
    face.set_variation_by_axes([400 for _ in face.get_variation_axes()])
    data=bytearray()
    metrics=[]
    for cp in codepoints:
        shape=face.getmask(chr(cp),mode='L')
        width,height=shape.size
        assert 0<width<w and 0<height<h//2 and max(shape)>0
        current=[min(15,(v+8)//17) for v in shape]
        if len(current)%2:
            current.append(0)
        metrics.append((cp,len(data),width,height))
        data.extend(a*16+b for a,b in zip(current[::2],current[1::2]))
    pixels='\n'.join('    '+', '.join(f'0x{x:02x}' for x in data[i:i+16])+','
                     for i in range(0,len(data),16))
    glyphs='\n'.join(f'    {{.bitmap_index={offset}, .adv_w={width*16}, .box_w={width}, .box_h={height}}},'
                     for _,offset,width,height in metrics)
    cmaps='\n'.join(f'    {{.range_start=0x{point:x}, .range_length=1, .glyph_id_start={index}, .type=LV_FONT_FMT_TXT_CMAP_FORMAT0_TINY}},'
                    for index,(point,_,_,_) in enumerate(metrics,1))
    return f'''#pragma once
#include "lvgl.h"

// Noto Emoji, originally rasterized at {size} px, under the SIL Open Font License.
static const uint8_t kSlimEmotionPixels[] = {{
{pixels}
}};
static const lv_font_fmt_txt_glyph_dsc_t kSlimEmotionGlyphs[] = {{
    {{}},
{glyphs}
}};
static const lv_font_fmt_txt_cmap_t kSlimEmotionCmaps[] = {{
{cmaps}
}};
static const lv_font_fmt_txt_dsc_t kSlimEmotionDsc = {{
    .glyph_bitmap=kSlimEmotionPixels, .glyph_dsc=kSlimEmotionGlyphs, .cmaps=kSlimEmotionCmaps,
    .cmap_num={len(metrics)}, .bpp=4, .bitmap_format=LV_FONT_FMT_TXT_PLAIN,
}};
static const lv_font_t kSlimEmotionFont = {{
    .get_glyph_dsc=lv_font_get_glyph_dsc_fmt_txt, .get_glyph_bitmap=lv_font_get_bitmap_fmt_txt,
    .line_height={max(row[3] for row in metrics)}, .base_line=0, .dsc=&kSlimEmotionDsc,
}};
'''


def prepare(stage, board, panel, variant, extensions, robot_font, mono_font, emoji_root):
    script=stage/'scripts/build.py'
    original=(SOURCE/'scripts/build.py').read_text()
    anchor='        sdkconfig_append = _apply_auto_selects(sdkconfig_append)'
    assert original.count(anchor)==1
    overlay='\n        sdkconfig_append = _merge_sdkconfig_options(sdkconfig_append, ["CONFIG_LV_USE_FONT_COMPRESSED=y"])'
    stock_merge='        merge_bin(preview)'
    assert original.count(stock_merge)==1
    # sdkconfig and flash_args were emitted by the successful canonical IDF
    # build. Use the same merge command without repeating CMake and Ninja.
    merge='''        subprocess.run([
            sys.executable, "-m", "esptool", "--chip", target, "merge-bin",
            "-o", "merged-binary.bin", "-f", "raw", "@flash_args",
        ], cwd="build", check=True)'''
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(original.replace(anchor,anchor+overlay).replace(stock_merge,merge))
    manifest_path=Path('main/idf_component.yml')
    manifest=(SOURCE/manifest_path).read_text()
    board_config = json.loads((SOURCE/'main/boards'/variant['board']/'config.json').read_text())
    build, = (entry for entry in board_config['builds'] if entry['name'] == board)
    for component, version in build.get('slim_component_versions', {}).items():
        pattern = rf'^  {re.escape(component)}:\n(?:(?:    .*|)\n)+'
        match = re.search(pattern, manifest, re.M)
        if not match or not re.search(rf'^ +version: {re.escape(version)}$', match[0], re.M):
            raise ValueError(f'{component}: declared version {version} missing from component manifest')
        target = variant['target']
        selected = f'  {component}:\n    version: {version}\n    rules:\n    - if: target == {target}\n'
        manifest = manifest[:match.start()] + selected + manifest[match.end():]
    component_manifest=stage/manifest_path
    if manifest != (SOURCE/manifest_path).read_text():
        component_manifest.parent.mkdir(parents=True, exist_ok=True)
        component_manifest.write_text(manifest)
    lcd=stage/'main/display/lcd_display.cc'
    lcd.parent.mkdir(parents=True, exist_ok=True)
    normal=(SOURCE/'main/display/lcd_display.cc').read_text()
    geometry=panel and isinstance(panel.get('width'),int) and isinstance(panel.get('height'),int)
    logo=boot_font(panel, robot_font) if geometry and min(panel['width'],panel['height'])>=80 else None
    receipt={'boot_glyph':None,'mono_emotions':None,'board':board}
    if component_manifest.is_file():
        receipt['component_manifest_sha256']=digest(manifest.encode())
    if logo:
        declaration='    auto large_icon_font = lvgl_theme->large_icon_font()->font();\n'
        font_style='    lv_obj_set_style_text_font(emoji_label_, large_icon_font, 0);'
        assert normal.count(font_style)==2 and normal.count(declaration)==3
        normal=normal.replace(declaration,'',2)
        normal=normal.replace(font_style,'    lv_obj_set_style_text_font(emoji_label_, &kSlimBootRobot, 0);')
        normal=normal.replace('#include "board.h"','#include "board.h"\n#include "slim_boot_robot.hpp"')
        (lcd.parent/'slim_boot_robot.hpp').write_text(logo)
        receipt['boot_glyph']=digest(logo.encode())
    if panel.get('screen')=='hub75':
        matrix=Path('main/boards')/variant['board']/'rgb_matrix_display.cc'
        matrix_source=(SOURCE/matrix).read_text()
        logo=boot_font(panel, robot_font)
        assert logo
        (stage/matrix.parent).mkdir(parents=True, exist_ok=True)
        (stage/matrix.parent/'slim_boot_robot.hpp').write_text(logo)
        (stage/matrix).write_text(matrix_boot_display(matrix_source))
        receipt['boot_glyph']=digest(logo.encode())
        receipt['video_source_sha256']=digest((stage/matrix).read_bytes())
    if logo and extensions and not extensions.intersection(('.png','.gif','.eaf','.aaf')):
        emotion=mono_emotion_font(panel, mono_font, emoji_root)
        if emotion:
            anchor='const lv_font_t* emotion_font = lvgl_theme->emoji_font()->font();'
            assert normal.count(anchor)==1
            normal=normal.replace(anchor,'const lv_font_t* emotion_font = &kSlimEmotionFont;')
            normal=normal.replace('#include "slim_boot_robot.hpp"',
                                  '#include "slim_boot_robot.hpp"\n#include "slim_mono_emotion.hpp"')
            (lcd.parent/'slim_mono_emotion.hpp').write_text(emotion)
            receipt['mono_emotions']=digest(emotion.encode())
    lcd.write_text(normal)
    receipt['lcd_sha256']=digest(normal.encode())
    return receipt


def matrix_boot_display(source):
    anchor='    lv_obj_set_style_text_font(emotion_icon_label_, &font_material_symbols_30_4, 0);'
    fallback='    lv_label_set_text(emotion_icon_label_, MATERIAL_SYMBOLS_ROBOT_2);'
    assert source.count(anchor)==1 and source.count(fallback)==2
    source=source.replace(anchor,'    lv_obj_set_style_text_font(emotion_icon_label_, &kSlimBootRobot, 0);')
    index=source.rindex(fallback)
    source=source[:index]+anchor+'\n'+source[index:]
    return '#include "slim_boot_robot.hpp"\n'+source


def stock_extensions(stock):
    for part in partition_rows(stock):
        if part['type'] == 1 and part['label'] == 'assets' and stock[part['offset']:part['offset'] + 4] != b'\xff' * 4:
            offset = part['offset']
            length, = struct.unpack_from('<I', stock, offset + 8)
            entries = assets_entries(stock[offset:offset + 12 + length])
            return {Path(name).suffix for name in entries}
    return set()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--board', required=True, help='Exact build.name reported by scripts/build.py')
    parser.add_argument('--stock', type=Path, required=True, help='Unmodified stock merged BIN for the board')
    parser.add_argument('--width', type=int, required=True)
    parser.add_argument('--height', type=int, required=True)
    parser.add_argument('--screen', choices=('lcd', 'hub75', 'other'), default='lcd')
    parser.add_argument('--robot-font', type=Path, required=True, help='Material Symbols Outlined source TTF')
    parser.add_argument('--mono-font', type=Path, required=True, help='Noto Emoji source TTF')
    parser.add_argument('--emoji-root', type=Path, default=SOURCE / 'managed_components/78__xiaozhi-fonts')
    parser.add_argument('--output', type=Path, required=True, help='Create a new directory with the source overlay')
    args = parser.parse_args()
    if not __debug__:
        parser.error('Run with source compatibility assertions enabled')
    if min(args.width, args.height) < 0 or bool(args.width) != bool(args.height):
        parser.error('Use positive native dimensions, or 0 for both on a board without a screen')
    raw = subprocess.check_output([sys.executable, 'scripts/build.py', '--list-boards', '--json'], cwd=SOURCE)
    variants = [item for item in json.loads(raw) if item['name'] == args.board]
    if len(variants) != 1:
        parser.error('The build name must identify one board variant')
    variant = variants[0]
    extensions = stock_extensions(args.stock.read_bytes())
    panel = {'width': args.width, 'height': args.height, 'screen': args.screen}
    args.output.mkdir(parents=True)
    result = prepare(args.output, args.board, panel, variant, extensions,
                     args.robot_font, args.mono_font, args.emoji_root)
    result['build'] = {key: variant[key] for key in ('name', 'board', 'target')}
    (args.output / 'overlay-report.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
