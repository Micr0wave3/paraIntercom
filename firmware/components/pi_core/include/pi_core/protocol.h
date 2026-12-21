/* paraIntercom wire protocol: UDP datagrams on PI_PORT, little-endian.
 *
 * Header (12 bytes): 'P' 'I', version u8, type u8, sender u32, seq u16,
 * payload_len u16. Payloads:
 *   HELLO       name_len u8 (1-15), name (UTF-8, no NUL), on_usb u8
 *   CALL_START  target u32 (a unit id or PI_ID_EVERYONE), call_id u16
 *   CALL_ACK, CALL_END, BUSY   call_id u16
 *   AUDIO       call_id u16, PI_FRAME_SAMPLES x int16 (16 kHz mono, 20 ms)
 * AUDIO's seq is the frame index within the call; other types send seq 0.
 */
#ifndef PI_PROTOCOL_H
#define PI_PROTOCOL_H

#include <stddef.h>
#include <stdint.h>

#define PI_PORT 47800
#define PI_VERSION 1
#define PI_ID_EVERYONE 0xFFFFFFFFu
#define PI_FRAME_SAMPLES 320
#define PI_NAME_MAX 15
#define PI_PKT_MAX 700

typedef enum {
    PI_HELLO = 1,
    PI_CALL_START = 2,
    PI_CALL_ACK = 3,
    PI_AUDIO = 4,
    PI_CALL_END = 5,
    PI_BUSY = 6
} pi_type_t;

typedef enum {
    PI_OK = 0,
    PI_E_SHORT,    /* shorter than the header */
    PI_E_MAGIC,
    PI_E_VERSION,
    PI_E_TYPE,
    PI_E_LEN,      /* payload length wrong for the datagram or the type */
    PI_E_NAME      /* HELLO name empty, too long or containing NUL */
} pi_err_t;

typedef struct {
    pi_type_t type;
    uint32_t sender;
    uint16_t seq;
    union {
        struct { char name[PI_NAME_MAX + 1]; uint8_t on_usb; } hello;
        struct { uint32_t target; uint16_t call_id; } call_start;
        struct { uint16_t call_id; } call;               /* ACK, END, BUSY */
        struct { uint16_t call_id; int16_t pcm[PI_FRAME_SAMPLES]; } audio;
    } u;
} pi_msg_t;

/* Bytes written, or 0 if the message is invalid or cap is too small. */
size_t pi_encode(const pi_msg_t *m, uint8_t *buf, size_t cap);

/* Parse one datagram. On PI_OK *out holds the message (HELLO's name is
 * NUL-terminated, on_usb is 0 or 1); otherwise *out is unspecified. */
pi_err_t pi_decode(const uint8_t *buf, size_t len, pi_msg_t *out);

#endif
