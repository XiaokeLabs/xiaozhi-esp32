#include <driver/spi_common.h>
#include <esp_lcd_panel_io.h>
#include <esp_lcd_panel_ops.h>
#include <algorithm>
#include "application.h"
#include "assets/lang_config.h"
#include "button.h"
#include "codecs/no_audio_codec.h"
#include "config.h"
#include "display/lcd_display.h"
#include "st7735_panel.hpp"
#include "wifi_board.h"

class BreadSt7735 final : public WifiBoard {
    BootButton button_{BOOT_BUTTON_GPIO};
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

public:
    BreadSt7735() {
        spi_bus_config_t bus{};
        bus.mosi_io_num = DISPLAY_MOSI_PIN;
        bus.miso_io_num = GPIO_NUM_NC;
        bus.sclk_io_num = DISPLAY_CLK_PIN;
        bus.quadwp_io_num = GPIO_NUM_NC;
        bus.quadhd_io_num = GPIO_NUM_NC;
        bus.max_transfer_sz = xiaoke_st7735::kWidth * 20 * sizeof(uint16_t);
        ESP_ERROR_CHECK(spi_bus_initialize(SPI3_HOST, &bus, SPI_DMA_CH_AUTO));
        esp_lcd_panel_io_spi_config_t io_config{};
        io_config.cs_gpio_num = DISPLAY_CS_PIN;
        io_config.dc_gpio_num = DISPLAY_DC_PIN;
        io_config.spi_mode = 0;
        io_config.pclk_hz = xiaoke_st7735::kClockHz;
        io_config.trans_queue_depth = 10;
        io_config.lcd_cmd_bits = 8;
        io_config.lcd_param_bits = 8;
        esp_lcd_panel_io_handle_t io = nullptr;
        ESP_ERROR_CHECK(esp_lcd_new_panel_io_spi(SPI3_HOST, &io_config, &io));
        esp_lcd_panel_dev_config_t config{};
        config.reset_gpio_num = DISPLAY_RST_PIN;
        config.bits_per_pixel = 16;
        config.rgb_ele_order =
            xiaoke_st7735::kBgr ? LCD_RGB_ELEMENT_ORDER_BGR : LCD_RGB_ELEMENT_ORDER_RGB;
        esp_lcd_panel_handle_t panel = nullptr;
        ESP_ERROR_CHECK(xiaoke_st7735::CreatePanel(io, &config, &panel));
        ESP_ERROR_CHECK(esp_lcd_panel_reset(panel));
        ESP_ERROR_CHECK(esp_lcd_panel_init(panel));
        ESP_ERROR_CHECK(esp_lcd_panel_invert_color(panel, xiaoke_st7735::kInvert));
        ESP_ERROR_CHECK(esp_lcd_panel_swap_xy(panel, xiaoke_st7735::kSwapXY));
        ESP_ERROR_CHECK(
            esp_lcd_panel_mirror(panel, xiaoke_st7735::kMirrorX, xiaoke_st7735::kMirrorY));
        ESP_ERROR_CHECK(esp_lcd_panel_disp_on_off(panel, true));
        display_ = new SpiLcdDisplay(io, panel, xiaoke_st7735::kWidth, xiaoke_st7735::kHeight,
                                     xiaoke_st7735::kOffsetX, xiaoke_st7735::kOffsetY,
                                     xiaoke_st7735::kMirrorX, xiaoke_st7735::kMirrorY,
                                     xiaoke_st7735::kSwapXY);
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
        GetBacklight()->RestoreBrightness();
    }
    Display* GetDisplay() override { return display_; }
    Backlight* GetBacklight() override {
        static PwmBacklight backlight(DISPLAY_BACKLIGHT_PIN, false);
        return &backlight;
    }
    AudioCodec* GetAudioCodec() override {
        static NoAudioCodecSimplex codec(AUDIO_INPUT_SAMPLE_RATE, AUDIO_OUTPUT_SAMPLE_RATE,
                                         AUDIO_I2S_SPK_GPIO_BCLK, AUDIO_I2S_SPK_GPIO_LRCK,
                                         AUDIO_I2S_SPK_GPIO_DOUT, AUDIO_I2S_MIC_GPIO_SCK,
                                         AUDIO_I2S_MIC_GPIO_WS, AUDIO_I2S_MIC_GPIO_DIN);
        return &codec;
    }
};
DECLARE_BOARD(BreadSt7735)
