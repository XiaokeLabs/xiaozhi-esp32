// SPDX-License-Identifier: MIT
#pragma once

#include <driver/gpio.h>

constexpr int AUDIO_INPUT_SAMPLE_RATE = 16000;
constexpr int AUDIO_OUTPUT_SAMPLE_RATE = AUDIO_INPUT_SAMPLE_RATE;
constexpr gpio_num_t AUDIO_I2S_GPIO_WS = GPIO_NUM_1;
constexpr gpio_num_t AUDIO_I2S_GPIO_BCLK = GPIO_NUM_2;
constexpr gpio_num_t AUDIO_I2S_GPIO_DIN = GPIO_NUM_42;
constexpr gpio_num_t AUDIO_I2S_GPIO_DOUT = GPIO_NUM_41;

constexpr gpio_num_t BOOT_BUTTON_GPIO = GPIO_NUM_0;
constexpr gpio_num_t VOLUME_UP_BUTTON_GPIO = GPIO_NUM_3;
constexpr gpio_num_t VOLUME_DOWN_BUTTON_GPIO = GPIO_NUM_46;
constexpr gpio_num_t BOOT_ALIAS_GPIO = GPIO_NUM_14;

constexpr gpio_num_t DISPLAY_CLK_PIN = GPIO_NUM_19;
constexpr gpio_num_t DISPLAY_MOSI_PIN = GPIO_NUM_20;
constexpr gpio_num_t DISPLAY_RST_PIN = GPIO_NUM_21;
constexpr gpio_num_t DISPLAY_DC_PIN = GPIO_NUM_47;
constexpr gpio_num_t DISPLAY_CS_PIN = GPIO_NUM_45;
constexpr int DISPLAY_WIDTH = 240;
constexpr int DISPLAY_HEIGHT = 240;
constexpr int DISPLAY_CLOCK_HZ = 20 * 1000 * 1000;

constexpr gpio_num_t CAMERA_PIN_D0 = GPIO_NUM_11;
constexpr gpio_num_t CAMERA_PIN_D1 = GPIO_NUM_9;
constexpr gpio_num_t CAMERA_PIN_D2 = GPIO_NUM_8;
constexpr gpio_num_t CAMERA_PIN_D3 = GPIO_NUM_10;
constexpr gpio_num_t CAMERA_PIN_D4 = GPIO_NUM_12;
constexpr gpio_num_t CAMERA_PIN_D5 = GPIO_NUM_18;
constexpr gpio_num_t CAMERA_PIN_D6 = GPIO_NUM_17;
constexpr gpio_num_t CAMERA_PIN_D7 = GPIO_NUM_16;
constexpr gpio_num_t CAMERA_PIN_SIOD = GPIO_NUM_4;
constexpr gpio_num_t CAMERA_PIN_SIOC = GPIO_NUM_5;
constexpr gpio_num_t CAMERA_PIN_VSYNC = GPIO_NUM_6;
constexpr gpio_num_t CAMERA_PIN_HREF = GPIO_NUM_7;
constexpr gpio_num_t CAMERA_PIN_XCLK = GPIO_NUM_15;
constexpr gpio_num_t CAMERA_PIN_PCLK = GPIO_NUM_13;
// This assembly drops RGB565 frames at 20 MHz.
constexpr int CAMERA_XCLK_HZ = 10 * 1000 * 1000;

constexpr gpio_num_t TF_CMD_GPIO = GPIO_NUM_38;
constexpr gpio_num_t TF_CLK_GPIO = GPIO_NUM_39;
constexpr gpio_num_t TF_DAT0_GPIO = GPIO_NUM_40;
