# XiaoZhi on the 240×240 four-key S3 board

This variant uses the wiring specified by the matching Core adapter in
`xiaoke-esp32-core/main/boards/xiaoke/bread-s3cam-st7789-240-4key/README.zh-CN.md`.
It has a 240×240 ST7789 with fixed 3.3 V backlight, an OV2640 and a built-in TF
socket. GPIO3 and GPIO46 adjust volume. GPIO0 and GPIO14 both control chat on a
short press and reboot the device on a three-second hold.

The OV2640 captures 320×240 RGB565 at a 10 MHz XCLK for the on-screen preview.

The INMP441 and MAX98357A share 16 kHz I²S clocks on GPIO2 and GPIO1. Audio
input uses GPIO42 and output uses GPIO41. The TF card is mounted at `/sdcard`
over 1-bit SDMMC on GPIO38 (CMD), GPIO39 (CLK) and GPIO40 (DAT0). Mount failure
leaves the card untouched and the App continues to start.

Use the TTL USB connector for flashing and logs. GPIO19 and GPIO20 drive the
LCD, so the application uses UART0 without a secondary USB Serial/JTAG console.
The pins and board ID match Core. Board sources retain the project's MIT
license. See `provenance.json` for the files used to derive this adapter.

The LCD image is rotated 180 degrees from the original panel orientation.
The panel driver offsets the row address by 80 to cover the full 240×240 viewing area in this orientation.
