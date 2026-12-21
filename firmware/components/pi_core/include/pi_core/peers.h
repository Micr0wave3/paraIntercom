/* Table of the other units heard on the network (from their HELLOs). */
#ifndef PI_PEERS_H
#define PI_PEERS_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "pi_core/protocol.h"

#define PEERS_MAX 16
#define PEER_TIMEOUT_MS 120000u

typedef struct {
    uint32_t id;
    char name[PI_NAME_MAX + 1];
    uint32_t last_seen_ms;
    bool on_usb;
} peer_t;

typedef struct {
    peer_t p[PEERS_MAX];
    size_t n;
} peers_t;

void peers_init(peers_t *t);

/* Record a HELLO. Returns true if the unit is new or its name changed.
 * When the table is full a new unit replaces the one heard least recently.
 * Names longer than PI_NAME_MAX are cut. */
bool peers_seen(peers_t *t, uint32_t id, const char *name, bool on_usb, uint32_t now_ms);

/* Remove units not heard for more than PEER_TIMEOUT_MS (wrap-safe).
 * Returns how many were removed. */
size_t peers_expire(peers_t *t, uint32_t now_ms);

/* Up to cap pointers into the table, sorted by name (ASCII case-insensitive),
 * ties by id. Returns how many were written. */
size_t peers_sorted(const peers_t *t, const peer_t **out, size_t cap);

const peer_t *peers_find(const peers_t *t, uint32_t id);

#endif
