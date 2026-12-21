#include "pi_net/provision.h"

#include <stdio.h>
#include <string.h>

#include "esp_event.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs.h"
#include "pi_core/setup_form.h"

#define BODY_MAX 1024

void dns_server_start(void);

extern const char page_start[] asm("_binary_setup_page_html_start");
extern const char page_end[] asm("_binary_setup_page_html_end");

static const char *TAG = "provision";
static char ap_ssid[24];

const char *provision_ap_ssid(void) { return ap_ssid; }

/* The form page, with err in place of %ERROR%. */
static esp_err_t send_page(httpd_req_t *req, const char *err)
{
    static const char mark[] = "%ERROR%";
    size_t len = (size_t)(page_end - page_start);
    const char *at = strstr(page_start, mark);    /* the embedded text is NUL-terminated */
    httpd_resp_set_type(req, "text/html");
    if (at == NULL)
        return httpd_resp_send(req, page_start, (ssize_t)len);
    httpd_resp_send_chunk(req, page_start, at - page_start);
    httpd_resp_send_chunk(req, err, HTTPD_RESP_USE_STRLEN);
    const char *rest = at + sizeof mark - 1;
    httpd_resp_send_chunk(req, rest, (ssize_t)strlen(rest));
    return httpd_resp_send_chunk(req, NULL, 0);
}

static esp_err_t get_root(httpd_req_t *req) { return send_page(req, ""); }

static void reboot_task(void *arg)
{
    (void)arg;
    vTaskDelay(pdMS_TO_TICKS(1500));
    esp_restart();
}

static esp_err_t post_save(httpd_req_t *req)
{
    static char body[BODY_MAX + 1];
    if (req->content_len > BODY_MAX)
        return send_page(req, setup_form_error_text(FORM_E_SSID));
    size_t got = 0;
    while (got < req->content_len) {
        int r = httpd_req_recv(req, body + got, req->content_len - got);
        if (r == HTTPD_SOCK_ERR_TIMEOUT)
            continue;
        if (r <= 0)
            return ESP_FAIL;
        got += (size_t)r;
    }
    body[got] = '\0';

    setup_form_t form;
    form_err_t e = setup_form_parse(body, &form);
    if (e != FORM_OK)
        return send_page(req, setup_form_error_text(e));

    nvs_handle_t h;
    esp_err_t err = nvs_open("pi", NVS_READWRITE, &h);
    if (err == ESP_OK) {
        nvs_set_str(h, "ssid", form.ssid);
        nvs_set_str(h, "pass", form.pass);
        nvs_set_str(h, "name", form.name);
        err = nvs_commit(h);
        nvs_close(h);
    }
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "saving settings: %s", esp_err_to_name(err));
        return send_page(req, "Could not save the settings. Try again.");
    }
    httpd_resp_set_type(req, "text/html");
    httpd_resp_sendstr(req, "<!DOCTYPE html><html><body style=\"background:#000;color:#fff;"
                            "font-family:monospace\"><h1>Saved</h1><p>The unit restarts and joins "
                            "your Wi-Fi.</p></body></html>");
    xTaskCreate(reboot_task, "reboot", 2048, NULL, 5, NULL);
    return ESP_OK;
}

/* Anything else (phones' connectivity checks included) goes to the form. */
static esp_err_t redirect(httpd_req_t *req)
{
    httpd_resp_set_status(req, "302 Found");
    httpd_resp_set_hdr(req, "Location", "http://192.168.4.1/");
    return httpd_resp_send(req, NULL, 0);
}

void provision_start(void)
{
    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    snprintf(ap_ssid, sizeof ap_ssid, "paraIntercom-%02X%02X", mac[4], mac[5]);

    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_t *ap = esp_netif_create_default_wifi_ap();
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    wifi_config_t wc = {.ap = {.channel = 1, .max_connection = 4, .authmode = WIFI_AUTH_OPEN}};
    memcpy(wc.ap.ssid, ap_ssid, strlen(ap_ssid));
    wc.ap.ssid_len = (uint8_t)strlen(ap_ssid);
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_AP));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_AP, &wc));
    ESP_ERROR_CHECK(esp_wifi_start());

    /* tell DHCP clients this is a captive portal (RFC 8910) */
    static const char uri[] = "http://192.168.4.1/";
    esp_netif_dhcps_stop(ap);
    esp_netif_dhcps_option(ap, ESP_NETIF_OP_SET, ESP_NETIF_CAPTIVEPORTAL_URI, (void *)uri, strlen(uri));
    esp_netif_dhcps_start(ap);
    dns_server_start();

    httpd_handle_t srv;
    httpd_config_t hc = HTTPD_DEFAULT_CONFIG();
    hc.uri_match_fn = httpd_uri_match_wildcard;
    hc.lru_purge_enable = true;
    ESP_ERROR_CHECK(httpd_start(&srv, &hc));
    static const httpd_uri_t routes[] = {
        {.uri = "/", .method = HTTP_GET, .handler = get_root},
        {.uri = "/save", .method = HTTP_POST, .handler = post_save},
        {.uri = "/*", .method = HTTP_GET, .handler = redirect},
    };
    for (size_t i = 0; i < sizeof routes / sizeof routes[0]; i++)
        httpd_register_uri_handler(srv, &routes[i]);
    ESP_LOGI(TAG, "setup network %s", ap_ssid);
}
