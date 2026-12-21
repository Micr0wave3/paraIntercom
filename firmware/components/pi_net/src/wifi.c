#include "pi_net/wifi.h"

#include <string.h>

#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "nvs.h"

#define CONNECTED BIT0

static const char *TAG = "wifi";
static EventGroupHandle_t events;

bool wifi_has_credentials(void)
{
    nvs_handle_t h;
    size_t len = 0;
    if (nvs_open("pi", NVS_READONLY, &h) != ESP_OK)
        return false;
    bool ok = nvs_get_str(h, "ssid", NULL, &len) == ESP_OK && len > 1;
    nvs_close(h);
    return ok;
}

static void on_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    (void)arg;
    (void)data;
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        xEventGroupClearBits(events, CONNECTED);
        esp_wifi_connect();
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        xEventGroupSetBits(events, CONNECTED);
        ESP_LOGI(TAG, "connected");
    }
}

void wifi_start_sta(void)
{
    events = xEventGroupCreate();
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_t *netif = esp_netif_create_default_wifi_sta();
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_event, NULL));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_event, NULL));

    wifi_config_t wc = {0};
    nvs_handle_t h;
    if (nvs_open("pi", NVS_READONLY, &h) == ESP_OK) {
        size_t len = sizeof wc.sta.ssid;
        nvs_get_str(h, "ssid", (char *)wc.sta.ssid, &len);
        len = sizeof wc.sta.password;
        nvs_get_str(h, "pass", (char *)wc.sta.password, &len);
        nvs_close(h);
    }
    wc.sta.threshold.authmode = wc.sta.password[0] ? WIFI_AUTH_WPA2_PSK : WIFI_AUTH_OPEN;
    char host[24];
    uint32_t id = wifi_self_id();
    snprintf(host, sizeof host, "paraintercom-%04x", (unsigned)(id & 0xFFFF));
    esp_netif_set_hostname(netif, host);
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wc));
    ESP_ERROR_CHECK(esp_wifi_start());
}

bool wifi_connected(void)
{
    return events != NULL && (xEventGroupGetBits(events) & CONNECTED);
}

void wifi_power_save(bool on)
{
    esp_wifi_set_ps(on ? WIFI_PS_MIN_MODEM : WIFI_PS_NONE);
}

uint32_t wifi_self_id(void)
{
    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    return ((uint32_t)mac[2] << 24) | ((uint32_t)mac[3] << 16) | ((uint32_t)mac[4] << 8) | mac[5];
}
