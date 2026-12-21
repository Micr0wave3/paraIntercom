/* First-time setup: open SoftAP "paraIntercom-XXXX" (last two STA MAC
 * bytes), DNS answering everything with 192.168.4.1, and a web form that
 * stores ssid/pass/name in NVS namespace "pi", then reboots. */
#pragma once

void provision_start(void);
const char *provision_ap_ssid(void);
