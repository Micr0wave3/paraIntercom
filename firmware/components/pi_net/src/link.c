#include "pi_net/link.h"

#include <string.h>

#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "lwip/sockets.h"
#include "pi_net/wifi.h"

#define HELLO_PERIOD_US (30 * 1000 * 1000LL)
#define ADDRS 16

static const char *TAG = "link";
static int sock = -1;
static link_rx_fn rx_cb;
static char name[PI_NAME_MAX + 1];
static bool on_usb;
static uint32_t self;

/* where each unit was last heard from */
static struct { uint32_t id; uint32_t ip; int64_t seen_us; } addrs[ADDRS];
static SemaphoreHandle_t addrs_lock;

/* Returns true if id was not known. */
static bool remember(uint32_t id, uint32_t ip)
{
    int slot = 0;
    bool fresh = true;
    xSemaphoreTake(addrs_lock, portMAX_DELAY);
    for (int i = 0; i < ADDRS; i++) {
        if (addrs[i].id == id) {
            slot = i;
            fresh = false;
            break;
        }
        if (addrs[i].seen_us < addrs[slot].seen_us)
            slot = i;                  /* oldest (or empty) */
    }
    addrs[slot].id = id;
    addrs[slot].ip = ip;
    addrs[slot].seen_us = esp_timer_get_time();
    xSemaphoreGive(addrs_lock);
    return fresh;
}

static bool lookup(uint32_t id, uint32_t *ip)
{
    bool found = false;
    xSemaphoreTake(addrs_lock, portMAX_DELAY);
    for (int i = 0; i < ADDRS; i++)
        if (addrs[i].seen_us != 0 && addrs[i].id == id) {
            *ip = addrs[i].ip;
            found = true;
        }
    xSemaphoreGive(addrs_lock);
    return found;
}

static void send_to(uint32_t ip, const pi_msg_t *m)
{
    uint8_t buf[PI_PKT_MAX];
    size_t n = pi_encode(m, buf, sizeof buf);
    if (n == 0 || sock < 0)
        return;
    struct sockaddr_in to = {.sin_family = AF_INET, .sin_port = htons(PI_PORT), .sin_addr.s_addr = ip};
    sendto(sock, buf, n, 0, (struct sockaddr *)&to, sizeof to);
}

static void hello_to(uint32_t ip)
{
    pi_msg_t m;
    memset(&m, 0, sizeof m);
    m.type = PI_HELLO;
    m.sender = self;
    strncpy(m.u.hello.name, name, PI_NAME_MAX);
    m.u.hello.on_usb = on_usb;
    send_to(ip, &m);
}

void link_send(uint32_t to, const pi_msg_t *m)
{
    uint32_t ip;
    if (to == PI_ID_EVERYONE)
        send_to(htonl(INADDR_BROADCAST), m);
    else if (lookup(to, &ip))
        send_to(ip, m);
}

void link_hello_now(void) { hello_to(htonl(INADDR_BROADCAST)); }
void link_set_on_usb(bool usb) { on_usb = usb; }

static void rx_task(void *arg)
{
    (void)arg;
    static uint8_t buf[PI_PKT_MAX + 1];
    static pi_msg_t m;
    for (;;) {
        struct sockaddr_in from;
        socklen_t fl = sizeof from;
        int n = recvfrom(sock, buf, sizeof buf, 0, (struct sockaddr *)&from, &fl);
        if (n <= 0 || pi_decode(buf, (size_t)n, &m) != PI_OK || m.sender == self)
            continue;
        if (remember(m.sender, from.sin_addr.s_addr) && m.type == PI_HELLO)
            hello_to(from.sin_addr.s_addr);      /* let a newcomer know us at once */
        rx_cb(m.sender, &m);
    }
}

static void hello_timer(void *arg)
{
    (void)arg;
    link_hello_now();
}

void link_start(const char *self_name, link_rx_fn rx)
{
    rx_cb = rx;
    self = wifi_self_id();
    strncpy(name, self_name, PI_NAME_MAX);
    addrs_lock = xSemaphoreCreateMutex();

    sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    int yes = 1;
    setsockopt(sock, SOL_SOCKET, SO_BROADCAST, &yes, sizeof yes);
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(PI_PORT), .sin_addr.s_addr = htonl(INADDR_ANY)};
    if (bind(sock, (struct sockaddr *)&a, sizeof a) != 0)
        ESP_LOGE(TAG, "bind %d failed", PI_PORT);
    xTaskCreate(rx_task, "link_rx", 4096, NULL, 12, NULL);

    const esp_timer_create_args_t t = {.callback = hello_timer, .name = "hello"};
    esp_timer_handle_t timer;
    ESP_ERROR_CHECK(esp_timer_create(&t, &timer));
    ESP_ERROR_CHECK(esp_timer_start_periodic(timer, HELLO_PERIOD_US));
    link_hello_now();
}
