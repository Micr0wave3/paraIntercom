/* 128 x 64 SSD1306 over I2C, white text on black, via esp_lvgl_port. */
#pragma once

#include <stdbool.h>

#include "pi_core/peers.h"
#include "pi_core/ui.h"

void display_init(void);
/* Screen power: off stops LVGL, sleeps the panel and cuts its rail. */
void display_set_on(bool on);
void display_set_dim(bool dim);
void display_render(const ui_t *ui, const peers_t *peers, int battery_pct, bool charging,
                    bool wifi_ok, const char *self_name);
void display_setup_screen(const char *ap_ssid);
void display_selftest(int enc, bool key, int mic_level);
