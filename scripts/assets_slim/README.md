# 小智 v2.6.0 资源瘦身构建

这套脚本以小智 v2.6.0（`4de00ae`）的板型发布包和同板型源码为输入，生成供 XiaoKe Core 安装的 App BIN。按发布包的 assets 内容重打包，保留资源索引、字体字形和字形度量，并根据原版及压缩后的资源大小重新计算 assets 分区预留。

适合居中显示的小表情从更大尺寸的源图缩小到目标像素。开机机器人直接从矢量字体按屏幕空间栅格化。整屏 Emote、EAF、AAF 和 GIF 保留原始资源。小表情放大后会挡住字幕的板型，在打包时加 `--preserve-emotion-size`。

## 准备输入

- 按仓库说明启用 ESP-IDF，并在同一 Python 环境安装 Pillow。例如 `python3 -m pip install Pillow==11.3.0`。
- 用 `python3 scripts/build.py --list-boards --json` 查询板型目录和精确的构建名。准备对应板型和版本的原版发布包，用其中的 `merged-binary.bin`。对于仓库自定义板型，需要先有对应的板型源码。请使用原始发布包，避免把含设备私有数据的 Flash 转储作为输入。
- 存放本次生成的大尺寸 PNG 所需的 `78__xiaozhi-fonts` 资源目录，须含 `png/` 和 `mappings/`。默认使用仓库的 `managed_components/78__xiaozhi-fonts`，也可在两步中用 `--emoji-root` 指向对应版本的组件目录。
- 下载 [Material Symbols Outlined](https://raw.githubusercontent.com/google/material-design-icons/master/variablefont/MaterialSymbolsOutlined%5BFILL%2CGRAD%2Copsz%2Cwght%5D.ttf)（[Apache 2.0](licenses/material-symbols-LICENSE)）和 [Noto Emoji](https://raw.githubusercontent.com/google/fonts/main/ofl/notoemoji/NotoEmoji%5Bwght%5D.ttf)（[SIL OFL 1.1](licenses/noto-emoji-OFL.txt)）源字体。复现已验证构建时，用 `shasum -a 256` 核对这两个输入的 SHA-256，依次为 `f7837ba8573d9a7a74931618ced8307bc81f96d49af296bf6c8052c772ed5282` 和 `de6c18832938afc99caf132b39d6a30a19bac7f2e812e28db2535b4608d27551`。

## 构建与打包

以下命令在仓库根目录执行。准备一份同版本、含对应板型的独立源码目录 `BUILD_SOURCE`。将文件和目录变量设为绝对路径，`OVERLAY` 和 `OUTPUT` 指向尚不存在的目录。`BOARD_NAME` 是精确的构建名，`BOARD_PATH` 是 `main/boards/` 下的板型目录，`WIDTH` 和 `HEIGHT` 使用该板型界面的原生物理像素。无屏板型两者均填 `0`，HUB75 加 `--screen hub75`。

```sh
python3 scripts/assets_slim/prepare.py \
  --board "$BOARD_NAME" --stock "$STOCK_BIN" \
  --width "$WIDTH" --height "$HEIGHT" \
  --robot-font "$ROBOT_FONT" --mono-font "$MONO_FONT" --output "$OVERLAY"

cp -R "$OVERLAY/scripts/." "$BUILD_SOURCE/scripts/"
cp -R "$OVERLAY/main/." "$BUILD_SOURCE/main/"
(
  cd "$BUILD_SOURCE" && python3 scripts/build.py "$BOARD_PATH" --name "$BOARD_NAME"
)

python3 scripts/assets_slim/pack.py \
  --stock "$STOCK_BIN" --sdk-image "$BUILD_SOURCE/build/merged-binary.bin" \
  --executable "$BUILD_SOURCE/build/xiaozhi.bin" \
  --width "$WIDTH" --height "$HEIGHT" --output "$OUTPUT"
```

根据原版构建选择语言、唤醒词及其他配置。命令默认启用完整性检查，应以普通 Python 模式运行。`overlay-report.json` 记录生成的显示代码和板型信息，`$OUTPUT` 中的 `app.bin` 是 Core 安装包，`source.tbl` 和 `package-report.json` 记录安装偏移、容量、摘要和资源变化。准备和打包命令均在本地生成文件。
