/* Home Wi-Fi (station). Settings live in NVS namespace "pi". */
#pragma once

#include <stdbool.h>
#include <stdint.h>

bool wifi_has_credentials(void);
void wifi_start_sta(void);          /* connects, and reconnects on loss */
bool wifi_connected(void);          /* has an IP address */
void wifi_power_save(bool on);      /* modem sleep on/off */
uint32_t wifi_self_id(void);        /* low 32 bits of the STA MAC */
