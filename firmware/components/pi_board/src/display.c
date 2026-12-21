#include "pi_board/display.h"

#include <stdio.h>
#include <string.h>

#include "driver/i2c_master.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_panel_ssd1306.h"
#include "esp_lvgl_port.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lvgl.h"
#include "pi_board/pins.h"
#include "pi_board/power.h"
#include "pi_core/battery.h"
#include "pi_core/text.h"
#include "pi_core/volume.h"

#define W 128
#define H 64
#define ROTATE_180 1               /* module mounted pin header down; 0 if upside down */

static i2c_master_bus_handle_t bus;
static esp_lcd_panel_io_handle_t io;
static esp_lcd_panel_handle_t panel;
static lv_obj_t *top_left, *top_right, *body, *foot;
static bool on;
static bool dimmed;

static void panel_start(void)
{
    ESP_ERROR_CHECK(esp_lcd_panel_reset(panel));
    ESP_ERROR_CHECK(esp_lcd_panel_init(panel));
    ESP_ERROR_CHECK(esp_lcd_panel_mirror(panel, ROTATE_180, ROTATE_180));
    ESP_ERROR_CHECK(esp_lcd_panel_disp_on_off(panel, true));
    dimmed = false;                /* init restores full contrast */
}

static lv_obj_t *label(const lv_font_t *font, lv_align_t align, int y, int width, lv_label_long_mode_t mode)
{
    lv_obj_t *l = lv_label_create(lv_screen_active());
    lv_obj_set_style_text_font(l, font, 0);
    lv_obj_set_style_text_color(l, lv_color_white(), 0);
    lv_obj_set_width(l, width);
    lv_label_set_long_mode(l, mode);
    lv_obj_align(l, align, 0, y);
    lv_label_set_text(l, "");
    return l;
}

void display_init(void)
{
    power_oled(true);
    vTaskDelay(pdMS_TO_TICKS(20));
    i2c_master_bus_config_t bc = {
        .i2c_port = I2C_NUM_0,
        .sda_io_num = PIN_I2C_SDA,
        .scl_io_num = PIN_I2C_SCL,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = false,   /* pull-ups sit on the gated rail */
    };
    ESP_ERROR_CHECK(i2c_new_master_bus(&bc, &bus));
    esp_lcd_panel_io_i2c_config_t ic = {
        .dev_addr = 0x3C,
        .scl_speed_hz = 400000,
        .control_phase_bytes = 1,
        .dc_bit_offset = 6,
        .lcd_cmd_bits = 8,
        .lcd_param_bits = 8,
    };
    ESP_ERROR_CHECK(esp_lcd_new_panel_io_i2c(bus, &ic, &io));
    esp_lcd_panel_ssd1306_config_t sc = {.height = H};
    esp_lcd_panel_dev_config_t pc = {.bits_per_pixel = 1, .reset_gpio_num = -1, .vendor_config = &sc};
    ESP_ERROR_CHECK(esp_lcd_new_panel_ssd1306(io, &pc, &panel));
    panel_start();

    lvgl_port_cfg_t lc = ESP_LVGL_PORT_INIT_CONFIG();
    ESP_ERROR_CHECK(lvgl_port_init(&lc));
    lvgl_port_display_cfg_t dc = {
        .io_handle = io,
        .panel_handle = panel,
        .buffer_size = W * H,
        .hres = W,
        .vres = H,
        .monochrome = true,
        .color_format = LV_COLOR_FORMAT_RGB565,
        .rotation = {.swap_xy = false, .mirror_x = ROTATE_180, .mirror_y = ROTATE_180},
    };
    lvgl_port_add_disp(&dc);

    lvgl_port_lock(0);
    lv_obj_set_style_bg_color(lv_screen_active(), lv_color_black(), 0);
    top_left = label(&lv_font_unscii_8, LV_ALIGN_TOP_LEFT, 0, 72, LV_LABEL_LONG_MODE_CLIP);
    top_right = label(&lv_font_unscii_8, LV_ALIGN_TOP_RIGHT, 0, 56, LV_LABEL_LONG_MODE_CLIP);
    lv_obj_set_style_text_align(top_right, LV_TEXT_ALIGN_RIGHT, 0);
    body = label(&lv_font_unscii_16, LV_ALIGN_TOP_LEFT, 16, W, LV_LABEL_LONG_MODE_DOTS);
    foot = label(&lv_font_unscii_8, LV_ALIGN_TOP_LEFT, 40, W, LV_LABEL_LONG_MODE_WRAP);
    lvgl_port_unlock();
    on = true;
}

void display_set_on(bool want)
{
    if (want == on)
        return;
    if (want) {
        power_oled(true);
        vTaskDelay(pdMS_TO_TICKS(20));
        panel_start();
        lvgl_port_resume();
        lvgl_port_lock(0);
        lv_obj_invalidate(lv_screen_active());
        lvgl_port_unlock();
    } else {
        lvgl_port_lock(0);
        lvgl_port_stop();
        esp_lcd_panel_disp_on_off(panel, false);
        lvgl_port_unlock();
        power_oled(false);
    }
    on = want;
}

void display_set_dim(bool dim)
{
    if (!on || dim == dimmed)
        return;
    dimmed = dim;
    uint8_t contrast = dim ? 0x01 : 0xCF;
    esp_lcd_panel_io_tx_param(io, 0x81, &contrast, 1);
}

/* Labels change only when their text does, so an unchanged screen costs
 * no redraw and no I2C traffic. */
static void set_one(lv_obj_t *l, const char *text)
{
    if (strcmp(lv_label_get_text(l), text) != 0)
        lv_label_set_text(l, text);
}

static void set_texts(const char *tl, const char *tr, const char *b, const char *f)
{
    lvgl_port_lock(0);
    set_one(top_left, tl);
    set_one(top_right, tr);
    set_one(body, b);
    set_one(foot, f);
    lvgl_port_unlock();
}

static void unit_name(const peers_t *peers, uint32_t id, char *out, size_t cap)
{
    if (id == PI_ID_EVERYONE) {
        snprintf(out, cap, "Everyone");
        return;
    }
    const peer_t *p = peers_find(peers, id);
    text_ascii(p ? p->name : "(offline)", out, cap);
}

void display_render(const ui_t *ui, const peers_t *peers, int battery_pct, bool charging,
                    bool wifi_ok, const char *self_name)
{
    char me[PI_NAME_MAX + 1], who[PI_NAME_MAX + 1], status[16], b[40], f[48];
    text_ascii(self_name, me, sizeof me);
    snprintf(status, sizeof status, "%s %s%d%%%s", wifi_ok ? "W" : "-",
             battery_pct < BATTERY_LOW_PCT ? "LOW " : "", battery_pct, charging ? "+" : "");
    f[0] = '\0';
    switch (ui->state) {
    case UI_VOLUME: {
        char bar[VOLUME_MAX + 1];
        for (int i = 0; i < VOLUME_MAX; i++)
            bar[i] = i < ui->volume ? '#' : '-';
        bar[VOLUME_MAX] = '\0';
        snprintf(b, sizeof b, "VOL %s", bar);
        snprintf(f, sizeof f, "turn to adjust");
        break;
    }
    case UI_TALK:
        unit_name(peers, ui->target, who, sizeof who);
        snprintf(b, sizeof b, "TALK>%s", who);
        break;
    case UI_RECEIVE:
        unit_name(peers, ui->reply_to, who, sizeof who);
        snprintf(b, sizeof b, "From: %s", who);
        break;
    case UI_REPLY:
        unit_name(peers, ui->reply_to, who, sizeof who);
        snprintf(b, sizeof b, "> %s", who);
        snprintf(f, sizeof f, "hold key to reply");
        break;
    case UI_SETUP:
        snprintf(b, sizeof b, "Setup");
        break;
    case UI_CHARGE_ME:
        snprintf(b, sizeof b, "Charge me");
        snprintf(f, sizeof f, "battery empty");
        break;
    default:                       /* browse (and dark, not shown) */
        unit_name(peers, ui->target, who, sizeof who);
        snprintf(b, sizeof b, "> %s", who);
        snprintf(f, sizeof f, "hold key to talk");
        break;
    }
    if (ui->banner[0] != '\0')
        snprintf(f, sizeof f, "%s", ui->banner);
    set_texts(me, status, b, f);
}

void display_setup_screen(const char *ap_ssid)
{
    char f[64];
    snprintf(f, sizeof f, "Join Wi-Fi %s then open 192.168.4.1", ap_ssid);
    set_texts("paraIntercom", "", "Setup", f);
}

void display_selftest(int enc, bool key, int mic_level)
{
    char b[24], f[48], bar[17];
    int n = mic_level < 0 ? 0 : mic_level > 16 ? 16 : mic_level;
    memset(bar, '#', (size_t)n);
    bar[n] = '\0';
    snprintf(b, sizeof b, "E%d K%s", enc, key ? "DN" : "UP");
    snprintf(f, sizeof f, "mic %s", bar);
    set_texts("SELF-TEST", "", b, f);
}
