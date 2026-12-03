// SPDX-License-Identifier: MIT
#include <driver/sdmmc_host.h>
#include <driver/spi_common.h>
#include <esp_lcd_panel_io.h>
#include <esp_lcd_panel_ops.h>
#include <esp_lcd_panel_vendor.h>
#include <esp_log.h>
#include <esp_vfs_fat.h>
#include <algorithm>
#include <memory>
#include "application.h"
#include "assets/lang_config.h"
#include "button.h"
#include "codecs/no_audio_codec.h"
#include "config.h"
#include "display/lcd_display.h"
#include "esp32_camera.h"
#include "wifi_board.h"

namespace {
constexpr char kTag[] = "BreadSt7789Square";

button_handle_t CreatePrimaryButton() {
    gpio_config_t input{};
    input.pin_bit_mask = (1ULL << BOOT_BUTTON_GPIO) | (1ULL << BOOT_ALIAS_GPIO);
    input.mode = GPIO_MODE_INPUT;
    input.pull_up_en = GPIO_PULLUP_ENABLE;
    ESP_ERROR_CHECK(gpio_config(&input));

    static button_driver_t driver{};
    driver.get_key_level = [](button_driver_t*) -> uint8_t {
        return gpio_get_level(BOOT_BUTTON_GPIO) == 0 || gpio_get_level(BOOT_ALIAS_GPIO) == 0;
    };
    const button_config_t config{.long_press_time = 3000, .short_press_time = 0};
    button_handle_t handle = nullptr;
    ESP_ERROR_CHECK(iot_button_create(&config, &driver, &handle));
    return handle;
}
}  // namespace

class BreadSt7789Square final : public WifiBoard {
    Button button_{CreatePrimaryButton()};
    Button volume_up_{VOLUME_UP_BUTTON_GPIO};
    Button volume_down_{VOLUME_DOWN_BUTTON_GPIO};
    void ChangeVolume(int delta) {
        Application::GetInstance().Schedule([this, delta] {
            auto* codec = GetAudioCodec();
            const int volume = std::clamp(codec->output_volume() + delta, 0, 100);
            codec->SetOutputVolume(volume);
            GetDisplay()->ShowNotification(Lang::Strings::VOLUME + std::to_string(volume));
        });
    }
    LcdDisplay* display_ = nullptr;
    std::unique_ptr<Esp32Camera> camera_;

    void InitializeCamera() {
        camera_config_t config{};
        config.pin_d0 = CAMERA_PIN_D0;
        config.pin_d1 = CAMERA_PIN_D1;
        config.pin_d2 = CAMERA_PIN_D2;
        config.pin_d3 = CAMERA_PIN_D3;
        config.pin_d4 = CAMERA_PIN_D4;
        config.pin_d5 = CAMERA_PIN_D5;
        config.pin_d6 = CAMERA_PIN_D6;
        config.pin_d7 = CAMERA_PIN_D7;
        config.pin_sccb_sda = CAMERA_PIN_SIOD;
        config.pin_sccb_scl = CAMERA_PIN_SIOC;
        config.pin_vsync = CAMERA_PIN_VSYNC;
        config.pin_href = CAMERA_PIN_HREF;
        config.pin_xclk = CAMERA_PIN_XCLK;
        config.pin_pclk = CAMERA_PIN_PCLK;
        config.pin_pwdn = GPIO_NUM_NC;
        config.pin_reset = GPIO_NUM_NC;
        config.xclk_freq_hz = CAMERA_XCLK_HZ;
        config.pixel_format = PIXFORMAT_RGB565;
        config.frame_size = FRAMESIZE_QVGA;
        config.jpeg_quality = 12;
        config.fb_count = 1;
        config.fb_location = CAMERA_FB_IN_PSRAM;
        config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
        camera_ = std::make_unique<Esp32Camera>(config);
        if (esp_camera_sensor_get() == nullptr) {
            camera_.reset();
        }
    }

    void MountTfCard() {
        sdmmc_host_t host = SDMMC_HOST_DEFAULT();
        sdmmc_slot_config_t slot = SDMMC_SLOT_CONFIG_DEFAULT();
        slot.width = 1;
        slot.cmd = TF_CMD_GPIO;
        slot.clk = TF_CLK_GPIO;
        slot.d0 = TF_DAT0_GPIO;
        slot.flags |= SDMMC_SLOT_FLAG_INTERNAL_PULLUP;
        esp_vfs_fat_sdmmc_mount_config_t mount{};
        mount.format_if_mount_failed = false;
        mount.max_files = 4;
        sdmmc_card_t* card = nullptr;
        const auto err = esp_vfs_fat_sdmmc_mount("/sdcard", &host, &slot, &mount, &card);
        if (err == ESP_OK) {
            ESP_LOGI(kTag, "TF mounted at /sdcard");
        } else {
            ESP_LOGW(kTag, "TF mount unavailable: %s", esp_err_to_name(err));
        }
    }

public:
    BreadSt7789Square() {
        spi_bus_config_t bus{};
        bus.mosi_io_num = DISPLAY_MOSI_PIN;
        bus.miso_io_num = GPIO_NUM_NC;
        bus.sclk_io_num = DISPLAY_CLK_PIN;
        bus.quadwp_io_num = GPIO_NUM_NC;
        bus.quadhd_io_num = GPIO_NUM_NC;
        bus.max_transfer_sz = DISPLAY_WIDTH * 20 * sizeof(uint16_t);
        ESP_ERROR_CHECK(spi_bus_initialize(SPI3_HOST, &bus, SPI_DMA_CH_AUTO));
        esp_lcd_panel_io_spi_config_t io_config{};
        io_config.cs_gpio_num = DISPLAY_CS_PIN;
        io_config.dc_gpio_num = DISPLAY_DC_PIN;
        io_config.spi_mode = 0;
        io_config.pclk_hz = DISPLAY_CLOCK_HZ;
        io_config.trans_queue_depth = 10;
        io_config.lcd_cmd_bits = 8;
        io_config.lcd_param_bits = 8;
        esp_lcd_panel_io_handle_t io = nullptr;
        ESP_ERROR_CHECK(esp_lcd_new_panel_io_spi(SPI3_HOST, &io_config, &io));
        esp_lcd_panel_dev_config_t config{};
        config.reset_gpio_num = DISPLAY_RST_PIN;
        config.bits_per_pixel = 16;
        config.rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB;
        esp_lcd_panel_handle_t panel = nullptr;
        ESP_ERROR_CHECK(esp_lcd_new_panel_st7789(io, &config, &panel));
        ESP_ERROR_CHECK(esp_lcd_panel_reset(panel));
        ESP_ERROR_CHECK(esp_lcd_panel_init(panel));
        ESP_ERROR_CHECK(esp_lcd_panel_invert_color(panel, true));
        ESP_ERROR_CHECK(esp_lcd_panel_swap_xy(panel, true));
        ESP_ERROR_CHECK(esp_lcd_panel_mirror(panel, true, false));
        display_ =
            new SpiLcdDisplay(io, panel, DISPLAY_WIDTH, DISPLAY_HEIGHT, 0, 0, true, false, true);
        button_.OnClick([this] {
            auto& app = Application::GetInstance();
            if (app.GetDeviceState() == kDeviceStateStarting) {
                EnterWifiConfigMode();
                return;
            }
            app.ToggleChatState();
        });
        volume_up_.OnClick([this] { ChangeVolume(10); });
        volume_down_.OnClick([this] { ChangeVolume(-10); });
        button_.OnLongPress([] {
            Application::GetInstance().Schedule([] { Application::GetInstance().Reboot(); });
        });
        InitializeCamera();
        MountTfCard();
    }
    Display* GetDisplay() override { return display_; }
    Camera* GetCamera() override { return camera_.get(); }
    AudioCodec* GetAudioCodec() override {
        static NoAudioCodecDuplex codec(AUDIO_INPUT_SAMPLE_RATE, AUDIO_OUTPUT_SAMPLE_RATE,
                                        AUDIO_I2S_GPIO_BCLK, AUDIO_I2S_GPIO_WS, AUDIO_I2S_GPIO_DOUT,
                                        AUDIO_I2S_GPIO_DIN);
        return &codec;
    }
};
DECLARE_BOARD(BreadSt7789Square)
