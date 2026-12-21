#include "pi_board/audio.h"

#include "driver/i2s_std.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "pi_board/pins.h"
#include "pi_board/power.h"

#define RATE 16000
#define MIC_SHIFT 14               /* 24-bit mic data in a 32-bit slot, +12 dB */

static const char *TAG = "audio";
static i2s_chan_handle_t tx, rx;
static bool tx_on, rx_on;
static int32_t dc_x, dc_y;         /* mic DC blocker state */

void audio_init(void)
{
    i2s_chan_config_t tcfg = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    tcfg.auto_clear = true;        /* silence, not a repeated buffer, on underrun */
    ESP_ERROR_CHECK(i2s_new_channel(&tcfg, &tx, NULL));
    i2s_std_config_t tstd = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {
            .mclk = I2S_GPIO_UNUSED, .bclk = PIN_AMP_BCLK, .ws = PIN_AMP_LRCLK,
            .dout = PIN_AMP_DIN, .din = I2S_GPIO_UNUSED,
        },
    };
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(tx, &tstd));

    i2s_chan_config_t rcfg = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_1, I2S_ROLE_MASTER);
    ESP_ERROR_CHECK(i2s_new_channel(&rcfg, NULL, &rx));
    i2s_std_config_t rstd = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO),
        .gpio_cfg = {
            .mclk = I2S_GPIO_UNUSED, .bclk = PIN_MIC_SCK, .ws = PIN_MIC_WS,
            .dout = I2S_GPIO_UNUSED, .din = PIN_MIC_SD,
        },
    };
    rstd.slot_cfg.slot_mask = I2S_STD_SLOT_LEFT;   /* mic L/R pin tied to GND */
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(rx, &rstd));
}

void audio_speaker_enable(bool on)
{
    if (on == tx_on)
        return;
    if (on) {                      /* clocks first, then the amp: no pop */
        ESP_ERROR_CHECK(i2s_channel_enable(tx));
        power_amp(true);
    } else {
        power_amp(false);
        ESP_ERROR_CHECK(i2s_channel_disable(tx));
    }
    tx_on = on;
}

void audio_mic_enable(bool on)
{
    if (on == rx_on)
        return;
    if (on) {
        power_mic(true);
        dc_x = dc_y = 0;
        ESP_ERROR_CHECK(i2s_channel_enable(rx));
    } else {
        ESP_ERROR_CHECK(i2s_channel_disable(rx));
        power_mic(false);
    }
    rx_on = on;
}

void audio_play_frame(const int16_t pcm[PI_FRAME_SAMPLES])
{
    static int16_t stereo[2 * PI_FRAME_SAMPLES];
    audio_speaker_enable(true);
    for (int i = 0; i < PI_FRAME_SAMPLES; i++)
        stereo[2 * i] = stereo[2 * i + 1] = pcm[i];
    size_t written = 0;
    esp_err_t err = i2s_channel_write(tx, stereo, sizeof stereo, &written, pdMS_TO_TICKS(100));
    if (err != ESP_OK)
        ESP_LOGW(TAG, "speaker write: %s", esp_err_to_name(err));
}

bool audio_mic_frame(int16_t out[PI_FRAME_SAMPLES])
{
    static int32_t raw[PI_FRAME_SAMPLES];
    if (!rx_on)
        return false;
    size_t got = 0;
    if (i2s_channel_read(rx, raw, sizeof raw, &got, pdMS_TO_TICKS(100)) != ESP_OK || got != sizeof raw)
        return false;
    for (int i = 0; i < PI_FRAME_SAMPLES; i++) {
        int32_t x = raw[i] >> MIC_SHIFT;
        dc_y = x - dc_x + (dc_y * 255) / 256;      /* one-pole DC blocker */
        dc_x = x;
        int32_t v = dc_y;
        out[i] = (int16_t)(v > INT16_MAX ? INT16_MAX : v < INT16_MIN ? INT16_MIN : v);
    }
    return true;
}
