/* Power path, battery sense and the gated rails (OLED, mic, amp). */
#pragma once

#include <stdbool.h>

void power_init(void);
int power_battery_mv(void);
bool power_usb_present(void);
bool power_charging(void);      /* TP4056 CHRG low */
bool power_charged(void);       /* TP4056 STDBY low */
void power_oled(bool on);
void power_mic(bool on);
void power_amp(bool on);
/* usb: no light sleep, Wi-Fi power-save off; battery: automatic light
 * sleep and Wi-Fi modem sleep (the latter once Wi-Fi is up) */
void power_set_mode_usb(bool usb);
/* Rails off, then deep sleep until the talk key is pressed or USB power
 * appears (EXT1 low on TALK_KEY, EXT0 high on VBUS_SENSE). */
void power_deep_sleep(void);
