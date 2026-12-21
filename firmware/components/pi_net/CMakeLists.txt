# Home Wi-Fi, the UDP link between units, and first-time setup (SoftAP,
# captive DNS, web form).
idf_component_register(SRCS "src/wifi.c" "src/link.c" "src/provision.c" "src/dns_server.c"
                       INCLUDE_DIRS "include"
                       REQUIRES pi_core esp_wifi esp_netif esp_event nvs_flash
                       PRIV_REQUIRES esp_http_server lwip esp_timer
                       EMBED_TXTFILES "src/setup_page.html")
