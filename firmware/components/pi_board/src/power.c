#include "pi_board/power.h"

#include "driver/gpio.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_log.h"
#include "esp_pm.h"
#include "esp_sleep.h"
#include "esp_wifi.h"
#include "pi_board/pins.h"
#include "pi_core/battery.h"

static const char *TAG = "power";
static adc_oneshot_unit_handle_t adc;
static adc_channel_t vbat_chan;
static adc_cali_handle_t cali;
static bool cali_ok;

void power_init(void)
{
    /* rails off before the pins become outputs (the gates' pull-ups and the
     * amp's pull-down already hold them off) */
    gpio_set_level(PIN_OLED_PWR_N, 1);
    gpio_set_level(PIN_MIC_PWR_N, 1);
    gpio_set_level(PIN_AMP_CTRL, 0);
    gpio_config_t out = {
        .pin_bit_mask = BIT64(PIN_OLED_PWR_N) | BIT64(PIN_MIC_PWR_N) | BIT64(PIN_AMP_CTRL),
        .mode = GPIO_MODE_OUTPUT,
    };
    ESP_ERROR_CHECK(gpio_config(&out));
    gpio_config_t in = {          /* external pull-ups / dividers on all three */
        .pin_bit_mask = BIT64(PIN_VBUS_SENSE) | BIT64(PIN_CHG_N) | BIT64(PIN_STDBY_N),
        .mode = GPIO_MODE_INPUT,
    };
    ESP_ERROR_CHECK(gpio_config(&in));

    adc_unit_t unit;
    ESP_ERROR_CHECK(adc_oneshot_io_to_channel(PIN_VBAT_SENSE, &unit, &vbat_chan));
    adc_oneshot_unit_init_cfg_t ucfg = {.unit_id = unit};
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&ucfg, &adc));
    adc_oneshot_chan_cfg_t ccfg = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT};
    ESP_ERROR_CHECK(adc_oneshot_config_channel(adc, vbat_chan, &ccfg));
    adc_cali_curve_fitting_config_t cal = {
        .unit_id = unit, .chan = vbat_chan, .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    cali_ok = adc_cali_create_scheme_curve_fitting(&cal, &cali) == ESP_OK;
    if (!cali_ok)
        ESP_LOGW(TAG, "no ADC calibration in eFuse: battery reading is approximate");
}

int power_battery_mv(void)
{
    int sum = 0, n = 0;
    for (int i = 0; i < 8; i++) {
        int raw, mv;
        if (adc_oneshot_read(adc, vbat_chan, &raw) != ESP_OK)
            continue;
        if (!cali_ok || adc_cali_raw_to_voltage(cali, raw, &mv) != ESP_OK)
            mv = raw * 3100 / 4095;
        sum += mv;
        n++;
    }
    return n ? battery_mv_from_adc(sum / n) : 0;
}

bool power_usb_present(void) { return gpio_get_level(PIN_VBUS_SENSE) != 0; }
bool power_charging(void) { return gpio_get_level(PIN_CHG_N) == 0; }
bool power_charged(void) { return gpio_get_level(PIN_STDBY_N) == 0; }
void power_oled(bool on) { gpio_set_level(PIN_OLED_PWR_N, on ? 0 : 1); }
void power_mic(bool on) { gpio_set_level(PIN_MIC_PWR_N, on ? 0 : 1); }
void power_amp(bool on) { gpio_set_level(PIN_AMP_CTRL, on ? 1 : 0); }

void power_set_mode_usb(bool usb)
{
    esp_pm_config_t pm = {
        .max_freq_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
        .min_freq_mhz = 40,
        .light_sleep_enable = !usb,
    };
    esp_err_t err = esp_pm_configure(&pm);
    if (err != ESP_OK)
        ESP_LOGW(TAG, "esp_pm_configure: %s", esp_err_to_name(err));
    err = esp_wifi_set_ps(usb ? WIFI_PS_NONE : WIFI_PS_MIN_MODEM);
    if (err != ESP_OK && err != ESP_ERR_WIFI_NOT_INIT)
        ESP_LOGW(TAG, "esp_wifi_set_ps: %s", esp_err_to_name(err));
}

void power_deep_sleep(void)
{
    power_amp(false);
    power_mic(false);
    power_oled(false);
    /* the S3's EXT1 uses one level for all its pins, so USB uses EXT0 */
    ESP_ERROR_CHECK(esp_sleep_enable_ext0_wakeup(PIN_VBUS_SENSE, 1));
    ESP_ERROR_CHECK(esp_sleep_enable_ext1_wakeup_io(BIT64(PIN_TALK_KEY), ESP_EXT1_WAKEUP_ANY_LOW));
    ESP_LOGI(TAG, "deep sleep");
    esp_deep_sleep_start();
}
