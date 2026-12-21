#include "pi_core/peers.h"

#include <string.h>

void peers_init(peers_t *t)
{
    memset(t, 0, sizeof *t);
}

static void set_name(peer_t *p, const char *name)
{
    size_t n = 0;
    while (n < PI_NAME_MAX && name[n] != '\0') {
        p->name[n] = name[n];
        n++;
    }
    p->name[n] = '\0';
}

/* Does name (cut to PI_NAME_MAX) equal the stored one? */
static bool same_name(const peer_t *p, const char *name)
{
    return strncmp(p->name, name, PI_NAME_MAX) == 0;
}

const peer_t *peers_find(const peers_t *t, uint32_t id)
{
    for (size_t i = 0; i < t->n; i++)
        if (t->p[i].id == id)
            return &t->p[i];
    return NULL;
}

bool peers_seen(peers_t *t, uint32_t id, const char *name, bool on_usb, uint32_t now_ms)
{
    peer_t *p = (peer_t *)peers_find(t, id);
    bool news = false;
    if (p == NULL) {
        if (t->n < PEERS_MAX) {
            p = &t->p[t->n++];
        } else {              /* full: replace the one heard least recently */
            p = &t->p[0];
            for (size_t i = 1; i < t->n; i++)
                if ((uint32_t)(now_ms - t->p[i].last_seen_ms) > (uint32_t)(now_ms - p->last_seen_ms))
                    p = &t->p[i];
        }
        p->id = id;
        p->name[0] = '\0';
        news = true;
    }
    if (!same_name(p, name)) {
        set_name(p, name);
        news = true;
    }
    p->on_usb = on_usb;
    p->last_seen_ms = now_ms;
    return news;
}

size_t peers_expire(peers_t *t, uint32_t now_ms)
{
    size_t kept = 0;
    for (size_t i = 0; i < t->n; i++)
        if ((uint32_t)(now_ms - t->p[i].last_seen_ms) <= PEER_TIMEOUT_MS)
            t->p[kept++] = t->p[i];
    size_t removed = t->n - kept;
    t->n = kept;
    return removed;
}

static int lower(int c)
{
    return (c >= 'A' && c <= 'Z') ? c - 'A' + 'a' : c;
}

/* <0, 0, >0 like strcmp: name case-insensitive, then id */
static int compare(const peer_t *a, const peer_t *b)
{
    for (size_t i = 0;; i++) {
        int ca = lower((unsigned char)a->name[i]), cb = lower((unsigned char)b->name[i]);
        if (ca != cb)
            return ca - cb;
        if (ca == '\0')
            break;
    }
    return (a->id > b->id) - (a->id < b->id);
}

size_t peers_sorted(const peers_t *t, const peer_t **out, size_t cap)
{
    const peer_t *all[PEERS_MAX];
    for (size_t i = 0; i < t->n; i++) {      /* insertion sort: at most 16 */
        size_t j = i;
        while (j > 0 && compare(all[j - 1], &t->p[i]) > 0) {
            all[j] = all[j - 1];
            j--;
        }
        all[j] = &t->p[i];
    }
    size_t n = t->n < cap ? t->n : cap;
    for (size_t i = 0; i < n; i++)
        out[i] = all[i];
    return n;
}
