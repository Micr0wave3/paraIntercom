/* Call set-up and teardown for one unit, as caller and as receiver.
 *
 * Caller: cf_talk_start sends CALL_START to each target every CF_RETRY_MS
 * until it ACKs or replies BUSY; a target silent for CF_GIVEUP_MS gets
 * CFE_NO_ANSWER (a later ACK still connects it). Audio frames are kept in a
 * ring of the last CF_BACKLOG_FRAMES; a target that ACKs first receives the
 * retained frames from the start of the call, then live frames, so wake-up
 * delays on the far end lose nothing. cf_talk_stop sends CALL_END to every
 * target that did not reply BUSY.
 *
 * Receiver: a CALL_START for this unit (or for everyone) while idle is
 * ACKed and raises CFE_CALL_IN; the same CALL_START again is re-ACKed
 * silently; any other CALL_START while busy gets BUSY. AUDIO of the current
 * call raises CFE_AUDIO; CALL_END or CF_RX_TIMEOUT_MS without audio raises
 * CFE_CALL_END.
 *
 * Callbacks run inside these functions and must not call back into them.
 * Times are a free-running millisecond clock (wrap-safe). */
#ifndef PI_CALLFLOW_H
#define PI_CALLFLOW_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "pi_core/peers.h"
#include "pi_core/protocol.h"

#define CF_RETRY_MS 100u
#define CF_GIVEUP_MS 1000u
#define CF_BACKLOG_FRAMES 50
#define CF_RX_TIMEOUT_MS 1000u
#define CF_MAX_TARGETS PEERS_MAX

typedef enum {
    CFE_CONNECTED,   /* a target ACKed */
    CFE_NO_ANSWER,   /* a target did not answer within CF_GIVEUP_MS */
    CFE_BUSY,        /* a target is in another call */
    CFE_CALL_IN,     /* an incoming call started */
    CFE_AUDIO,       /* a frame of the incoming call */
    CFE_CALL_END     /* the incoming call ended */
} cf_event_t;

typedef void (*cf_send_fn)(void *ctx, uint32_t to, const pi_msg_t *m);
/* m is non-NULL only for CFE_AUDIO */
typedef void (*cf_event_fn)(void *ctx, cf_event_t ev, uint32_t peer, const pi_msg_t *m);

typedef struct {
    uint32_t id;
    uint8_t state;           /* pending, acked, busy, no answer */
    uint8_t starts_sent;
    uint32_t next_frame;     /* next frame to send once ACKed */
} cf_target_t;

typedef struct {
    uint32_t self;
    cf_send_fn send;
    cf_event_fn on_event;
    void *ctx;
    uint16_t next_call_id;
    /* caller side */
    bool talking;
    uint16_t call_id;
    uint32_t call_target;    /* CALL_START's target: one id or PI_ID_EVERYONE */
    uint32_t talk_t0;
    cf_target_t tgt[CF_MAX_TARGETS];
    size_t ntgt;
    uint32_t frames;         /* frames produced in this call */
    int16_t ring[CF_BACKLOG_FRAMES][PI_FRAME_SAMPLES];
    /* receiver side */
    bool receiving;
    uint32_t caller;
    uint16_t rx_call_id;
    uint32_t rx_last_ms;
    pi_msg_t out;            /* outgoing message scratch */
} cf_t;

void cf_init(cf_t *cf, uint32_t self_id, cf_send_fn send, cf_event_fn on_event, void *ctx);

/* Start a call to n targets (one unit, or every online unit for "Everyone").
 * Ignored while already talking or receiving. */
void cf_talk_start(cf_t *cf, const uint32_t *targets, size_t n, uint32_t now_ms);
void cf_talk_audio(cf_t *cf, const int16_t pcm[PI_FRAME_SAMPLES], uint32_t now_ms);
void cf_talk_stop(cf_t *cf, uint32_t now_ms);

void cf_on_msg(cf_t *cf, uint32_t from, const pi_msg_t *m, uint32_t now_ms);
void cf_tick(cf_t *cf, uint32_t now_ms);

/* Talking or receiving. */
bool cf_busy(const cf_t *cf);

#endif
