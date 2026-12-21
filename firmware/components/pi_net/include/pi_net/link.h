/* UDP between units on PI_PORT: unicast to each unit's last-seen address,
 * HELLO broadcast at start, every 30 s, and as a unicast reply to a unit
 * heard for the first time. */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "pi_core/protocol.h"

typedef void (*link_rx_fn)(uint32_t from, const pi_msg_t *m);

/* rx runs in the link's receive task. */
void link_start(const char *self_name, link_rx_fn rx);
/* Unicast to a unit heard before (dropped if unknown); PI_ID_EVERYONE broadcasts. */
void link_send(uint32_t to, const pi_msg_t *m);
void link_hello_now(void);
void link_set_on_usb(bool on_usb);  /* carried in HELLO */
