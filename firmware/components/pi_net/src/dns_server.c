/* Captive-portal DNS: answers every query with 192.168.4.1. */
#include <string.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lwip/sockets.h"

void dns_server_start(void);

static void dns_task(void *arg)
{
    (void)arg;
    static const uint8_t answer[16] = {0xC0, 0x0C, 0, 1, 0, 1, 0, 0, 0, 60, 0, 4, 192, 168, 4, 1};
    static uint8_t buf[512];
    int s = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(53), .sin_addr.s_addr = htonl(INADDR_ANY)};
    bind(s, (struct sockaddr *)&a, sizeof a);
    for (;;) {
        struct sockaddr_in from;
        socklen_t fl = sizeof from;
        int n = recvfrom(s, buf, sizeof buf, 0, (struct sockaddr *)&from, &fl);
        if (n < 12 || (buf[2] & 0x80) || buf[4] != 0 || buf[5] != 1)
            continue;                      /* only plain queries with one question */
        int p = 12;
        while (p < n && buf[p] != 0)
            p += buf[p] + 1;
        p += 5;                            /* root label, QTYPE, QCLASS */
        if (p > n || p + (int)sizeof answer > (int)sizeof buf)
            continue;
        buf[2] = (uint8_t)(0x84 | (buf[2] & 0x79));   /* response, authoritative, keep opcode/RD */
        buf[3] = 0x80;                     /* recursion available, no error */
        buf[6] = 0;
        buf[7] = 1;                        /* one answer */
        memset(buf + 8, 0, 4);             /* no authority / additional records */
        memcpy(buf + p, answer, sizeof answer);
        sendto(s, buf, (size_t)p + sizeof answer, 0, (struct sockaddr *)&from, fl);
    }
}

void dns_server_start(void)
{
    xTaskCreate(dns_task, "dns", 3072, NULL, 5, NULL);
}
