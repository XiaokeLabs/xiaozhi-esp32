set(BUILTIN_TEXT_FONT font_noto_sans_basic_20_4)
set(BUILTIN_ICON_FONT font_material_symbols_20_4)
set(DEFAULT_EMOJI_COLLECTION noto-color-emoji_64)
# Shared with m5stack/core-s3 rather than copied: this robot is built on that board, and the
# codec is the same AW88298 + ES7210 pair behind the same pins.
list(APPEND SOURCES "boards/m5stack/core-s3/cores3_audio_codec.cc")
