#include "pi_core/protocol.h"

#include <string.h>

#define HEADER_LEN 12

static void put_u16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)(v & 0xFF);
    p[1] = (uint8_t)(v >> 8);
}

static void put_u32(uint8_t *p, uint32_t v)
{
    put_u16(p, (uint16_t)(v & 0xFFFF));
    put_u16(p + 2, (uint16_t)(v >> 16));
}

static uint16_t get_u16(const uint8_t *p)
{
    return (uint16_t)(p[0] | (p[1] << 8));
}

static uint32_t get_u32(const uint8_t *p)
{
    return (uint32_t)get_u16(p) | ((uint32_t)get_u16(p + 2) << 16);
}

static int16_t to_i16(uint16_t v)
{
    return (int16_t)(v < 0x8000 ? (int32_t)v : (int32_t)v - 0x10000);
}

static size_t name_len(const char *s)     /* strnlen is not C99 */
{
    size_t n = 0;
    while (n <= PI_NAME_MAX && s[n] != '\0')
        n++;
    return n;
}

/* Payload length for a message, or 0 if it cannot be encoded. */
static size_t payload_len(const pi_msg_t *m)
{
    switch (m->type) {
    case PI_HELLO: {
        size_t n = name_len(m->u.hello.name);
        return (n >= 1 && n <= PI_NAME_MAX) ? 1 + n + 1 : 0;
    }
    case PI_CALL_START:
        return 6;
    case PI_CALL_ACK:
    case PI_CALL_END:
    case PI_BUSY:
        return 2;
    case PI_AUDIO:
        return 2 + 2 * PI_FRAME_SAMPLES;
    default:
        return 0;
    }
}

size_t pi_encode(const pi_msg_t *m, uint8_t *buf, size_t cap)
{
    size_t plen = payload_len(m);
    if (plen == 0 || HEADER_LEN + plen > cap)
        return 0;

    buf[0] = 'P';
    buf[1] = 'I';
    buf[2] = PI_VERSION;
    buf[3] = (uint8_t)m->type;
    put_u32(buf + 4, m->sender);
    put_u16(buf + 8, m->type == PI_AUDIO ? m->seq : 0);
    put_u16(buf + 10, (uint16_t)plen);

    uint8_t *p = buf + HEADER_LEN;
    switch (m->type) {
    case PI_HELLO: {
        size_t n = plen - 2;
        p[0] = (uint8_t)n;
        memcpy(p + 1, m->u.hello.name, n);
        p[1 + n] = m->u.hello.on_usb ? 1 : 0;
        break;
    }
    case PI_CALL_START:
        put_u32(p, m->u.call_start.target);
        put_u16(p + 4, m->u.call_start.call_id);
        break;
    case PI_AUDIO:
        put_u16(p, m->u.audio.call_id);
        for (int i = 0; i < PI_FRAME_SAMPLES; i++)
            put_u16(p + 2 + 2 * i, (uint16_t)m->u.audio.pcm[i]);
        break;
    default:     /* ACK, END, BUSY */
        put_u16(p, m->u.call.call_id);
        break;
    }
    return HEADER_LEN + plen;
}

pi_err_t pi_decode(const uint8_t *buf, size_t len, pi_msg_t *out)
{
    if (len < HEADER_LEN)
        return PI_E_SHORT;
    if (buf[0] != 'P' || buf[1] != 'I')
        return PI_E_MAGIC;
    if (buf[2] != PI_VERSION)
        return PI_E_VERSION;
    uint8_t type = buf[3];
    if (type < PI_HELLO || type > PI_BUSY)
        return PI_E_TYPE;
    size_t plen = get_u16(buf + 10);
    if (plen != len - HEADER_LEN)
        return PI_E_LEN;

    const uint8_t *p = buf + HEADER_LEN;
    out->type = (pi_type_t)type;
    out->sender = get_u32(buf + 4);
    out->seq = get_u16(buf + 8);

    switch (out->type) {
    case PI_HELLO: {
        if (plen < 1)
            return PI_E_LEN;
        size_t n = p[0];
        if (n < 1 || n > PI_NAME_MAX)
            return PI_E_NAME;
        if (plen != 1 + n + 1)
            return PI_E_LEN;
        if (memchr(p + 1, 0, n) != NULL)
            return PI_E_NAME;
        memcpy(out->u.hello.name, p + 1, n);
        out->u.hello.name[n] = '\0';
        out->u.hello.on_usb = p[1 + n] ? 1 : 0;
        return PI_OK;
    }
    case PI_CALL_START:
        if (plen != 6)
            return PI_E_LEN;
        out->u.call_start.target = get_u32(p);
        out->u.call_start.call_id = get_u16(p + 4);
        return PI_OK;
    case PI_AUDIO:
        if (plen != 2 + 2 * PI_FRAME_SAMPLES)
            return PI_E_LEN;
        out->u.audio.call_id = get_u16(p);
        for (int i = 0; i < PI_FRAME_SAMPLES; i++)
            out->u.audio.pcm[i] = to_i16(get_u16(p + 2 + 2 * i));
        return PI_OK;
    default:     /* ACK, END, BUSY */
        if (plen != 2)
            return PI_E_LEN;
        out->u.call.call_id = get_u16(p);
        return PI_OK;
    }
}
