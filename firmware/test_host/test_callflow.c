#include <string.h>

#include "minitest.h"
#include "pi_core/callflow.h"

/* ---- recording callbacks ------------------------------------------------ */

typedef struct { uint32_t from, to, t; pi_msg_t m; } sent_t;
typedef struct { uint32_t self, peer, t; cf_event_t ev; uint16_t seq; int16_t sample; } evrec_t;

#define MAX_SENT 1024
static sent_t sent[MAX_SENT];
static size_t nsent;
static evrec_t evs[256];
static size_t nev;
static uint32_t now;

typedef struct { uint32_t self; } who_t;

static void rec_send(void *ctx, uint32_t to, const pi_msg_t *m)
{
    if (nsent < MAX_SENT) {
        sent[nsent].from = ((who_t *)ctx)->self;
        sent[nsent].to = to;
        sent[nsent].t = now;
        sent[nsent].m = *m;
        nsent++;
    }
}

static void rec_event(void *ctx, cf_event_t ev, uint32_t peer, const pi_msg_t *m)
{
    evrec_t *e = &evs[nev++];
    e->self = ((who_t *)ctx)->self;
    e->ev = ev;
    e->peer = peer;
    e->t = now;
    e->seq = m ? m->seq : 0;
    e->sample = m ? m->u.audio.pcm[0] : 0;
}

static cf_t a, b;
static who_t wa = {1}, wb = {2};

static void reset(void)
{
    nsent = 0;
    nev = 0;
    now = 0;
    cf_init(&a, 1, rec_send, rec_event, &wa);
    cf_init(&b, 2, rec_send, rec_event, &wb);
}

static size_t count_sent(uint32_t from, uint32_t to, pi_type_t type)
{
    size_t n = 0;
    for (size_t i = 0; i < nsent; i++)
        if (sent[i].from == from && sent[i].to == to && sent[i].m.type == type)
            n++;
    return n;
}

static size_t count_ev(uint32_t self, cf_event_t ev, uint32_t peer)
{
    size_t n = 0;
    for (size_t i = 0; i < nev; i++)
        if (evs[i].self == self && evs[i].ev == ev && evs[i].peer == peer)
            n++;
    return n;
}

static const sent_t *last_sent(uint32_t from, uint32_t to, pi_type_t type)
{
    for (size_t i = nsent; i-- > 0;)
        if (sent[i].from == from && sent[i].to == to && sent[i].m.type == type)
            return &sent[i];
    return NULL;
}

static pi_msg_t msg(pi_type_t type, uint32_t sender, uint16_t call_id)
{
    pi_msg_t m;
    memset(&m, 0, sizeof m);
    m.type = type;
    m.sender = sender;
    m.u.call.call_id = call_id;
    return m;
}

static pi_msg_t call_start(uint32_t sender, uint32_t target, uint16_t call_id)
{
    pi_msg_t m = msg(PI_CALL_START, sender, 0);
    m.u.call_start.target = target;
    m.u.call_start.call_id = call_id;
    return m;
}

static pi_msg_t audio(uint32_t sender, uint16_t call_id, uint16_t seq)
{
    pi_msg_t m = msg(PI_AUDIO, sender, 0);
    m.seq = seq;
    m.u.audio.call_id = call_id;
    m.u.audio.pcm[0] = (int16_t)(seq + 1000);
    return m;
}

static int16_t frame[PI_FRAME_SAMPLES];

static void talk_frame(cf_t *cf, int16_t marker)
{
    frame[0] = marker;
    cf_talk_audio(cf, frame, now);
}

static uint16_t a_call_id(void)
{
    for (size_t i = 0; i < nsent; i++)
        if (sent[i].from == 1 && sent[i].m.type == PI_CALL_START)
            return sent[i].m.u.call_start.call_id;
    return 0;
}

/* ---- caller side --------------------------------------------------------- */

TEST(test_call_start_retries)
{
    const uint32_t to[] = {2};
    reset();
    cf_talk_start(&a, to, 1, now);
    for (now = 0; now < CF_GIVEUP_MS; now += 10)
        cf_tick(&a, now);
    CHECK_EQ_INT(count_sent(1, 2, PI_CALL_START), 10);
    size_t k = 0;
    for (size_t i = 0; i < nsent; i++) {
        if (sent[i].m.type != PI_CALL_START)
            continue;
        CHECK_EQ_INT(sent[i].t, k * CF_RETRY_MS);
        CHECK_EQ_INT(sent[i].m.sender, 1);
        CHECK_EQ_INT(sent[i].m.u.call_start.target, 2);
        CHECK_EQ_INT(sent[i].m.u.call_start.call_id, a_call_id());
        k++;
    }
    CHECK(cf_busy(&a));
}

TEST(test_no_answer_after_giveup)
{
    const uint32_t to[] = {2};
    reset();
    cf_talk_start(&a, to, 1, now);
    for (now = 0; now < CF_GIVEUP_MS; now += 10)
        cf_tick(&a, now);
    CHECK_EQ_INT(count_ev(1, CFE_NO_ANSWER, 2), 0);
    for (; now <= 2000; now += 10)
        cf_tick(&a, now);
    CHECK_EQ_INT(count_ev(1, CFE_NO_ANSWER, 2), 1);
    CHECK_EQ_INT(evs[0].t, CF_GIVEUP_MS);
    CHECK_EQ_INT(count_sent(1, 2, PI_CALL_START), 10);    /* no more retries */
    CHECK(cf_busy(&a));                  /* still talking until released */
    cf_talk_stop(&a, now);
    CHECK(!cf_busy(&a));
}

TEST(test_ack_connects)
{
    const uint32_t to[] = {2};
    reset();
    cf_talk_start(&a, to, 1, now);
    now = 150;
    cf_tick(&a, now);
    pi_msg_t wrong = msg(PI_CALL_ACK, 2, (uint16_t)(a_call_id() + 1));
    cf_on_msg(&a, 2, &wrong, now);
    CHECK_EQ_INT(count_ev(1, CFE_CONNECTED, 2), 0);
    pi_msg_t ack = msg(PI_CALL_ACK, 2, a_call_id());
    cf_on_msg(&a, 2, &ack, now);
    CHECK_EQ_INT(count_ev(1, CFE_CONNECTED, 2), 1);
    cf_on_msg(&a, 2, &ack, now);         /* a repeated ACK is not news */
    CHECK_EQ_INT(count_ev(1, CFE_CONNECTED, 2), 1);
    for (; now <= 1500; now += 10)
        cf_tick(&a, now);
    CHECK_EQ_INT(count_sent(1, 2, PI_CALL_START), 2);    /* at 0 and 100 */
    CHECK_EQ_INT(count_ev(1, CFE_NO_ANSWER, 2), 0);
    cf_talk_stop(&a, now);
    CHECK_EQ_INT(count_sent(1, 2, PI_CALL_END), 1);
    CHECK_EQ_INT(last_sent(1, 2, PI_CALL_END)->m.u.call.call_id, a_call_id());
}

TEST(test_backlog_delivered_after_late_ack)
{
    const uint32_t to[] = {2};
    reset();
    cf_talk_start(&a, to, 1, now);
    for (int i = 0; i < 5; i++) {
        now = 20 * (uint32_t)(i + 1);
        cf_tick(&a, now);
        talk_frame(&a, (int16_t)(100 + i));
    }
    CHECK_EQ_INT(count_sent(1, 2, PI_AUDIO), 0);
    now = 250;
    size_t before = nsent;
    pi_msg_t ack = msg(PI_CALL_ACK, 2, a_call_id());
    cf_on_msg(&a, 2, &ack, now);
    CHECK_EQ_INT(nsent - before, 5);
    for (int i = 0; i < 5; i++) {
        const pi_msg_t *m = &sent[before + (size_t)i].m;
        CHECK_EQ_INT(m->type, PI_AUDIO);
        CHECK_EQ_INT(sent[before + (size_t)i].to, 2);
        CHECK_EQ_INT(m->seq, i);
        CHECK_EQ_INT(m->u.audio.call_id, a_call_id());
        CHECK_EQ_INT(m->u.audio.pcm[0], 100 + i);
    }
    now = 260;
    talk_frame(&a, 105);
    CHECK_EQ_INT(sent[nsent - 1].m.type, PI_AUDIO);
    CHECK_EQ_INT(sent[nsent - 1].m.seq, 5);
    CHECK_EQ_INT(sent[nsent - 1].m.u.audio.pcm[0], 105);
}

TEST(test_backlog_keeps_last_50_frames)
{
    const uint32_t to[] = {2};
    reset();
    cf_talk_start(&a, to, 1, now);
    for (int i = 0; i < 60; i++)          /* a fast producer: 60 frames before the ACK */
        talk_frame(&a, (int16_t)i);
    size_t before = nsent;
    pi_msg_t ack = msg(PI_CALL_ACK, 2, a_call_id());
    cf_on_msg(&a, 2, &ack, now);
    CHECK_EQ_INT(nsent - before, CF_BACKLOG_FRAMES);
    CHECK_EQ_INT(sent[before].m.seq, 10);
    CHECK_EQ_INT(sent[before].m.u.audio.pcm[0], 10);
    CHECK_EQ_INT(sent[nsent - 1].m.seq, 59);
}

TEST(test_everyone_with_one_dead_peer)
{
    const uint32_t to[] = {2, 3, 4};
    uint16_t next[5] = {0};
    reset();
    cf_talk_start(&a, to, 3, now);
    CHECK_EQ_INT(sent[0].m.u.call_start.target, PI_ID_EVERYONE);
    for (now = 0; now <= 1100; now += 10) {
        cf_tick(&a, now);
        if (now == 50 || now == 120) {
            pi_msg_t ack = msg(PI_CALL_ACK, now == 50 ? 2 : 3, a_call_id());
            cf_on_msg(&a, ack.sender, &ack, now);
        }
        if (now % 20 == 0)
            talk_frame(&a, (int16_t)(now / 20));
    }
    /* 2 and 3 each received every frame, in order, exactly once */
    for (size_t i = 0; i < nsent; i++) {
        if (sent[i].m.type != PI_AUDIO)
            continue;
        uint32_t t = sent[i].to;
        CHECK(t == 2 || t == 3);
        CHECK_EQ_INT(sent[i].m.seq, next[t]);
        CHECK_EQ_INT(sent[i].m.u.audio.pcm[0], next[t]);
        next[t]++;
    }
    CHECK_EQ_INT(next[2], 56);
    CHECK_EQ_INT(next[3], 56);
    CHECK_EQ_INT(count_ev(1, CFE_CONNECTED, 2), 1);
    CHECK_EQ_INT(count_ev(1, CFE_CONNECTED, 3), 1);
    CHECK_EQ_INT(count_ev(1, CFE_NO_ANSWER, 4), 1);
    CHECK_EQ_INT(count_ev(1, CFE_NO_ANSWER, 2) + count_ev(1, CFE_NO_ANSWER, 3), 0);
    cf_talk_stop(&a, now);
    CHECK_EQ_INT(count_sent(1, 2, PI_CALL_END), 1);
    CHECK_EQ_INT(count_sent(1, 3, PI_CALL_END), 1);
    CHECK_EQ_INT(count_sent(1, 4, PI_CALL_END), 1);
}

TEST(test_busy_reply_stops_retries)
{
    const uint32_t to[] = {2};
    reset();
    cf_talk_start(&a, to, 1, now);
    pi_msg_t busy = msg(PI_BUSY, 2, a_call_id());
    now = 30;
    cf_on_msg(&a, 2, &busy, now);
    CHECK_EQ_INT(count_ev(1, CFE_BUSY, 2), 1);
    for (; now <= 2000; now += 10)
        cf_tick(&a, now);
    CHECK_EQ_INT(count_sent(1, 2, PI_CALL_START), 1);
    CHECK_EQ_INT(count_ev(1, CFE_NO_ANSWER, 2), 0);
    cf_talk_stop(&a, now);
    CHECK_EQ_INT(count_sent(1, 2, PI_CALL_END), 0);   /* it never joined */
    CHECK(!cf_busy(&a));
}

TEST(test_new_call_gets_new_call_id)
{
    const uint32_t to[] = {2};
    reset();
    cf_talk_start(&a, to, 1, now);
    uint16_t first = sent[0].m.u.call_start.call_id;
    cf_talk_stop(&a, now);
    cf_talk_start(&a, to, 1, now);
    CHECK(sent[nsent - 1].m.type == PI_CALL_START);
    CHECK(sent[nsent - 1].m.u.call_start.call_id != first);
}

/* ---- receiver side ------------------------------------------------------- */

TEST(test_receive_flow)
{
    reset();
    pi_msg_t start = call_start(1, 2, 7);
    cf_on_msg(&b, 1, &start, now);
    CHECK_EQ_INT(count_sent(2, 1, PI_CALL_ACK), 1);
    CHECK_EQ_INT(last_sent(2, 1, PI_CALL_ACK)->m.u.call.call_id, 7);
    CHECK_EQ_INT(count_ev(2, CFE_CALL_IN, 1), 1);
    CHECK(cf_busy(&b));
    now = 20;
    pi_msg_t au = audio(1, 7, 0);
    cf_on_msg(&b, 1, &au, now);
    CHECK_EQ_INT(count_ev(2, CFE_AUDIO, 1), 1);
    CHECK_EQ_INT(evs[nev - 1].seq, 0);
    CHECK_EQ_INT(evs[nev - 1].sample, 1000);
    pi_msg_t other = audio(1, 8, 1);         /* a different call: ignored */
    cf_on_msg(&b, 1, &other, now);
    CHECK_EQ_INT(count_ev(2, CFE_AUDIO, 1), 1);
    pi_msg_t end = msg(PI_CALL_END, 1, 7);
    cf_on_msg(&b, 1, &end, now);
    CHECK_EQ_INT(count_ev(2, CFE_CALL_END, 1), 1);
    CHECK(!cf_busy(&b));
}

TEST(test_everyone_call_accepted)
{
    reset();
    pi_msg_t start = call_start(1, PI_ID_EVERYONE, 7);
    cf_on_msg(&b, 1, &start, now);
    CHECK_EQ_INT(count_ev(2, CFE_CALL_IN, 1), 1);
}

TEST(test_call_for_someone_else_ignored)
{
    reset();
    pi_msg_t start = call_start(1, 3, 7);
    cf_on_msg(&b, 1, &start, now);
    CHECK_EQ_INT(nsent, 0);
    CHECK_EQ_INT(nev, 0);
    CHECK(!cf_busy(&b));
}

TEST(test_duplicate_call_start_reacked_once)
{
    reset();
    pi_msg_t start = call_start(1, 2, 7);
    cf_on_msg(&b, 1, &start, now);
    now = 100;
    cf_on_msg(&b, 1, &start, now);
    CHECK_EQ_INT(count_sent(2, 1, PI_CALL_ACK), 2);
    CHECK_EQ_INT(count_ev(2, CFE_CALL_IN, 1), 1);
}

TEST(test_busy_when_receiving_other)
{
    reset();
    pi_msg_t start = call_start(1, 2, 7);
    cf_on_msg(&b, 1, &start, now);
    pi_msg_t intruder = call_start(3, 2, 9);
    cf_on_msg(&b, 3, &intruder, now);
    CHECK_EQ_INT(count_sent(2, 3, PI_BUSY), 1);
    CHECK_EQ_INT(last_sent(2, 3, PI_BUSY)->m.u.call.call_id, 9);
    CHECK_EQ_INT(count_ev(2, CFE_CALL_IN, 3), 0);
    pi_msg_t au = audio(3, 9, 0);
    cf_on_msg(&b, 3, &au, now);
    CHECK_EQ_INT(count_ev(2, CFE_AUDIO, 3), 0);
    pi_msg_t end = msg(PI_CALL_END, 3, 9);       /* not its call to end */
    cf_on_msg(&b, 3, &end, now);
    CHECK(cf_busy(&b));
    au = audio(1, 7, 0);
    cf_on_msg(&b, 1, &au, now);
    CHECK_EQ_INT(count_ev(2, CFE_AUDIO, 1), 1);
}

TEST(test_rx_timeout_ends_call)
{
    reset();
    pi_msg_t start = call_start(1, 2, 7);
    cf_on_msg(&b, 1, &start, now);
    now = 500;
    pi_msg_t au = audio(1, 7, 0);
    cf_on_msg(&b, 1, &au, now);
    for (now = 500; now < 500 + CF_RX_TIMEOUT_MS; now += 10)
        cf_tick(&b, now);
    CHECK_EQ_INT(count_ev(2, CFE_CALL_END, 1), 0);
    now = 500 + CF_RX_TIMEOUT_MS;
    cf_tick(&b, now);
    CHECK_EQ_INT(count_ev(2, CFE_CALL_END, 1), 1);
    CHECK(!cf_busy(&b));
    au = audio(1, 7, 1);                         /* a straggler after the end */
    cf_on_msg(&b, 1, &au, now);
    CHECK_EQ_INT(count_ev(2, CFE_AUDIO, 1), 1);
}

/* ---- two units ----------------------------------------------------------- */

/* deliver every message sent since *done between a and b */
static void deliver(size_t *done)
{
    while (*done < nsent) {
        sent_t s = sent[(*done)++];
        cf_on_msg(s.to == 1 ? &a : &b, s.from, &s.m, now);
    }
}

TEST(test_glare_both_busy_then_idle)
{
    const uint32_t to_b[] = {2}, to_a[] = {1};
    size_t done = 0;
    reset();
    cf_talk_start(&a, to_b, 1, now);
    cf_talk_start(&b, to_a, 1, now);
    deliver(&done);
    CHECK_EQ_INT(count_ev(1, CFE_BUSY, 2), 1);
    CHECK_EQ_INT(count_ev(2, CFE_BUSY, 1), 1);
    CHECK_EQ_INT(count_ev(1, CFE_CALL_IN, 2) + count_ev(2, CFE_CALL_IN, 1), 0);
    for (now = 0; now <= 1200; now += 10) {
        cf_tick(&a, now);
        cf_tick(&b, now);
        deliver(&done);
    }
    cf_talk_stop(&a, now);
    cf_talk_stop(&b, now);
    deliver(&done);
    CHECK(!cf_busy(&a));
    CHECK(!cf_busy(&b));
    /* a new call from a now goes through */
    cf_talk_start(&a, to_b, 1, now);
    deliver(&done);
    CHECK_EQ_INT(count_ev(1, CFE_CONNECTED, 2), 1);
    CHECK_EQ_INT(count_ev(2, CFE_CALL_IN, 1), 1);
    talk_frame(&a, 42);
    deliver(&done);
    CHECK_EQ_INT(count_ev(2, CFE_AUDIO, 1), 1);
    CHECK_EQ_INT(evs[nev - 1].sample, 42);
    cf_talk_stop(&a, now);
    deliver(&done);
    CHECK_EQ_INT(count_ev(2, CFE_CALL_END, 1), 1);
    CHECK(!cf_busy(&a));
    CHECK(!cf_busy(&b));
}

int main(void)
{
    RUN(test_call_start_retries);
    RUN(test_no_answer_after_giveup);
    RUN(test_ack_connects);
    RUN(test_backlog_delivered_after_late_ack);
    RUN(test_backlog_keeps_last_50_frames);
    RUN(test_everyone_with_one_dead_peer);
    RUN(test_busy_reply_stops_retries);
    RUN(test_new_call_gets_new_call_id);
    RUN(test_receive_flow);
    RUN(test_everyone_call_accepted);
    RUN(test_call_for_someone_else_ignored);
    RUN(test_duplicate_call_start_reacked_once);
    RUN(test_busy_when_receiving_other);
    RUN(test_rx_timeout_ends_call);
    RUN(test_glare_both_busy_then_idle);
    return minitest_done();
}
