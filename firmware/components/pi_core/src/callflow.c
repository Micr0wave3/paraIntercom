#include "pi_core/callflow.h"

#include <string.h>

enum { TGT_PENDING, TGT_ACKED, TGT_BUSY, TGT_NO_ANSWER };

void cf_init(cf_t *cf, uint32_t self_id, cf_send_fn send, cf_event_fn on_event, void *ctx)
{
    memset(cf, 0, sizeof *cf);
    cf->self = self_id;
    cf->send = send;
    cf->on_event = on_event;
    cf->ctx = ctx;
    /* start call ids somewhere unit-specific, so a unit that reboots
     * mid-call is unlikely to reuse the id the receiver is still holding */
    cf->next_call_id = (uint16_t)((self_id * 2654435761u) >> 16);
}

static void emit(cf_t *cf, cf_event_t ev, uint32_t peer, const pi_msg_t *m)
{
    cf->on_event(cf->ctx, ev, peer, m);
}

/* Send a message whose payload is just a call_id (ACK, END, BUSY). */
static void send_call(cf_t *cf, uint32_t to, pi_type_t type, uint16_t call_id)
{
    memset(&cf->out, 0, sizeof cf->out);
    cf->out.type = type;
    cf->out.sender = cf->self;
    cf->out.u.call.call_id = call_id;
    cf->send(cf->ctx, to, &cf->out);
}

static void send_start(cf_t *cf, cf_target_t *t)
{
    memset(&cf->out, 0, sizeof cf->out);
    cf->out.type = PI_CALL_START;
    cf->out.sender = cf->self;
    cf->out.u.call_start.target = cf->call_target;
    cf->out.u.call_start.call_id = cf->call_id;
    cf->send(cf->ctx, t->id, &cf->out);
    t->starts_sent++;
}

/* Send a connected target every retained frame it has not had yet. */
static void send_frames(cf_t *cf, cf_target_t *t)
{
    uint32_t oldest = cf->frames > CF_BACKLOG_FRAMES ? cf->frames - CF_BACKLOG_FRAMES : 0;
    if (t->next_frame < oldest)
        t->next_frame = oldest;
    for (; t->next_frame < cf->frames; t->next_frame++) {
        cf->out.type = PI_AUDIO;
        cf->out.sender = cf->self;
        cf->out.seq = (uint16_t)t->next_frame;
        cf->out.u.audio.call_id = cf->call_id;
        memcpy(cf->out.u.audio.pcm, cf->ring[t->next_frame % CF_BACKLOG_FRAMES],
               sizeof cf->out.u.audio.pcm);
        cf->send(cf->ctx, t->id, &cf->out);
    }
}

static cf_target_t *find_target(cf_t *cf, uint32_t id)
{
    for (size_t i = 0; i < cf->ntgt; i++)
        if (cf->tgt[i].id == id)
            return &cf->tgt[i];
    return NULL;
}

void cf_talk_start(cf_t *cf, const uint32_t *targets, size_t n, uint32_t now_ms)
{
    if (cf->talking || cf->receiving)
        return;
    cf->talking = true;
    cf->call_id = cf->next_call_id++;
    cf->call_target = n == 1 ? targets[0] : PI_ID_EVERYONE;
    cf->talk_t0 = now_ms;
    cf->frames = 0;
    cf->ntgt = 0;
    for (size_t i = 0; i < n && cf->ntgt < CF_MAX_TARGETS; i++) {
        if (targets[i] == cf->self || find_target(cf, targets[i]) != NULL)
            continue;
        cf_target_t *t = &cf->tgt[cf->ntgt++];
        t->id = targets[i];
        t->state = TGT_PENDING;
        t->starts_sent = 0;
        t->next_frame = 0;
        send_start(cf, t);
    }
}

void cf_talk_audio(cf_t *cf, const int16_t pcm[PI_FRAME_SAMPLES], uint32_t now_ms)
{
    (void)now_ms;
    if (!cf->talking)
        return;
    memcpy(cf->ring[cf->frames % CF_BACKLOG_FRAMES], pcm, sizeof cf->ring[0]);
    cf->frames++;
    for (size_t i = 0; i < cf->ntgt; i++)
        if (cf->tgt[i].state == TGT_ACKED)
            send_frames(cf, &cf->tgt[i]);
}

void cf_talk_stop(cf_t *cf, uint32_t now_ms)
{
    (void)now_ms;
    if (!cf->talking)
        return;
    /* every target but a busy one may be holding the call (a "no answer"
     * one may have accepted with its ACKs lost): free them now */
    for (size_t i = 0; i < cf->ntgt; i++)
        if (cf->tgt[i].state != TGT_BUSY)
            send_call(cf, cf->tgt[i].id, PI_CALL_END, cf->call_id);
    cf->talking = false;
    cf->ntgt = 0;
}

static void on_call_start(cf_t *cf, uint32_t from, const pi_msg_t *m, uint32_t now_ms)
{
    uint32_t target = m->u.call_start.target;
    uint16_t id = m->u.call_start.call_id;
    if (target != cf->self && target != PI_ID_EVERYONE)
        return;
    if (cf->receiving && from == cf->caller && id == cf->rx_call_id) {
        cf->rx_last_ms = now_ms;          /* our ACK was lost: ACK again */
        send_call(cf, from, PI_CALL_ACK, id);
        return;
    }
    if (cf->talking || cf->receiving) {
        send_call(cf, from, PI_BUSY, id);
        return;
    }
    cf->receiving = true;
    cf->caller = from;
    cf->rx_call_id = id;
    cf->rx_last_ms = now_ms;
    send_call(cf, from, PI_CALL_ACK, id);
    emit(cf, CFE_CALL_IN, from, NULL);
}

static bool current_call(const cf_t *cf, uint32_t from, uint16_t call_id)
{
    return cf->receiving && from == cf->caller && call_id == cf->rx_call_id;
}

void cf_on_msg(cf_t *cf, uint32_t from, const pi_msg_t *m, uint32_t now_ms)
{
    if (from == cf->self)
        return;
    cf_target_t *t;
    switch (m->type) {
    case PI_CALL_START:
        on_call_start(cf, from, m, now_ms);
        break;
    case PI_CALL_ACK:
        if (!cf->talking || m->u.call.call_id != cf->call_id)
            break;
        t = find_target(cf, from);
        if (t != NULL && (t->state == TGT_PENDING || t->state == TGT_NO_ANSWER)) {
            t->state = TGT_ACKED;
            emit(cf, CFE_CONNECTED, from, NULL);
            send_frames(cf, t);
        }
        break;
    case PI_BUSY:
        if (!cf->talking || m->u.call.call_id != cf->call_id)
            break;
        t = find_target(cf, from);
        if (t != NULL && t->state == TGT_PENDING) {
            t->state = TGT_BUSY;
            emit(cf, CFE_BUSY, from, NULL);
        }
        break;
    case PI_AUDIO:
        if (current_call(cf, from, m->u.audio.call_id)) {
            cf->rx_last_ms = now_ms;
            emit(cf, CFE_AUDIO, from, m);
        }
        break;
    case PI_CALL_END:
        if (current_call(cf, from, m->u.call.call_id)) {
            cf->receiving = false;
            emit(cf, CFE_CALL_END, from, NULL);
        }
        break;
    default:
        break;
    }
}

void cf_tick(cf_t *cf, uint32_t now_ms)
{
    if (cf->talking) {
        uint32_t elapsed = now_ms - cf->talk_t0;
        for (size_t i = 0; i < cf->ntgt; i++) {
            cf_target_t *t = &cf->tgt[i];
            if (t->state != TGT_PENDING)
                continue;
            if (elapsed >= CF_GIVEUP_MS) {
                t->state = TGT_NO_ANSWER;
                emit(cf, CFE_NO_ANSWER, t->id, NULL);
            } else if (elapsed >= t->starts_sent * CF_RETRY_MS) {
                send_start(cf, t);
            }
        }
    }
    if (cf->receiving && now_ms - cf->rx_last_ms >= CF_RX_TIMEOUT_MS) {
        cf->receiving = false;
        emit(cf, CFE_CALL_END, cf->caller, NULL);
    }
}

bool cf_busy(const cf_t *cf)
{
    return cf->talking || cf->receiving;
}
