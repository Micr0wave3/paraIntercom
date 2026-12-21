#include <string.h>

#include "minitest.h"
#include "pi_core/jitter.h"

static jb_t jb;
static int16_t frame[PI_FRAME_SAMPLES];
static int16_t out[PI_FRAME_SAMPLES];

/* every frame carries a non-zero marker derived from its seq */
static int16_t marker(uint16_t seq) { return (int16_t)(seq % 30000 + 1); }

static void push(uint16_t seq)
{
    for (int i = 0; i < PI_FRAME_SAMPLES; i++)
        frame[i] = marker(seq);
    jb_push(&jb, seq, frame);
}

/* pop one frame; returns its seq marker, 0 for silence, -1 for "no frame" */
static int pop(void)
{
    memset(out, 0x55, sizeof out);
    if (!jb_pop(&jb, out))
        return -1;
    for (int i = 1; i < PI_FRAME_SAMPLES; i++)
        if (out[i] != out[0])
            return -2;       /* mixed frame: never expected */
    return out[0];
}

TEST(test_priming)
{
    jb_reset(&jb);
    CHECK_EQ_INT(pop(), -1);
    push(0);
    push(1);
    CHECK_EQ_INT(pop(), -1);
    push(2);
    CHECK_EQ_INT(pop(), marker(0));
}

TEST(test_in_order)
{
    jb_reset(&jb);
    for (uint16_t s = 0; s < 3; s++)
        push(s);
    for (uint16_t s = 3; s < 40; s++) {
        CHECK_EQ_INT(pop(), marker((uint16_t)(s - 3)));
        push(s);
    }
}

TEST(test_reorder)
{
    jb_reset(&jb);
    push(0);
    push(2);
    push(1);
    CHECK_EQ_INT(pop(), marker(0));
    CHECK_EQ_INT(pop(), marker(1));
    CHECK_EQ_INT(pop(), marker(2));
}

TEST(test_loss_gives_silence)
{
    jb_reset(&jb);
    push(0);
    push(1);
    push(3);
    CHECK_EQ_INT(pop(), marker(0));
    CHECK_EQ_INT(pop(), marker(1));
    CHECK_EQ_INT(pop(), 0);
    CHECK_EQ_INT(pop(), marker(3));
    CHECK_EQ_INT(pop(), 0);           /* ran dry: keeps playing silence */
}

TEST(test_duplicate_ignored)
{
    jb_reset(&jb);
    push(0);
    push(0);
    push(1);
    CHECK_EQ_INT(pop(), -1);          /* the duplicate did not count toward priming */
    push(2);
    CHECK_EQ_INT(pop(), marker(0));
    CHECK_EQ_INT(pop(), marker(1));
    CHECK_EQ_INT(pop(), marker(2));
    CHECK_EQ_INT(pop(), 0);
}

TEST(test_late_frame_dropped)
{
    jb_reset(&jb);
    push(0);
    push(1);
    push(2);
    CHECK_EQ_INT(pop(), marker(0));
    push(0);                          /* already played */
    CHECK_EQ_INT(pop(), marker(1));
    CHECK_EQ_INT(pop(), marker(2));
    CHECK_EQ_INT(pop(), 0);
    for (int i = 0; i < 70; i++)      /* it never resurfaces */
        CHECK_EQ_INT(pop(), 0);
}

TEST(test_too_far_ahead_dropped)
{
    jb_reset(&jb);
    push(0);
    push(1);
    push(2);
    push(JB_SLOTS);                   /* 64 ahead of the next frame to play */
    push(JB_SLOTS - 1);               /* 63 ahead: kept */
    CHECK_EQ_INT(pop(), marker(0));
    CHECK_EQ_INT(pop(), marker(1));
    CHECK_EQ_INT(pop(), marker(2));
    for (int s = 3; s < JB_SLOTS - 1; s++)
        CHECK_EQ_INT(pop(), 0);
    CHECK_EQ_INT(pop(), marker(JB_SLOTS - 1));
    CHECK_EQ_INT(pop(), 0);           /* seq 64 was dropped */
}

TEST(test_seq_wraparound)
{
    jb_reset(&jb);
    push(65534);
    push(65535);
    push(0);
    push(1);
    CHECK_EQ_INT(pop(), marker(65534));
    CHECK_EQ_INT(pop(), marker(65535));
    CHECK_EQ_INT(pop(), marker(0));
    CHECK_EQ_INT(pop(), marker(1));
}

TEST(test_burst_of_backlog_frames_buffered)
{
    jb_reset(&jb);
    for (uint16_t s = 100; s < 115; s++)
        push(s);
    for (uint16_t s = 100; s < 115; s++)
        CHECK_EQ_INT(pop(), marker(s));
    CHECK_EQ_INT(pop(), 0);
}

TEST(test_reset_starts_a_new_call)
{
    jb_reset(&jb);
    push(500);
    push(501);
    push(502);
    CHECK_EQ_INT(pop(), marker(500));
    jb_reset(&jb);
    CHECK_EQ_INT(pop(), -1);
    push(0);                          /* a new call restarts at 0 */
    push(1);
    push(2);
    CHECK_EQ_INT(pop(), marker(0));
}

int main(void)
{
    RUN(test_priming);
    RUN(test_in_order);
    RUN(test_reorder);
    RUN(test_loss_gives_silence);
    RUN(test_duplicate_ignored);
    RUN(test_late_frame_dropped);
    RUN(test_too_far_ahead_dropped);
    RUN(test_seq_wraparound);
    RUN(test_burst_of_backlog_frames_buffered);
    RUN(test_reset_starts_a_new_call);
    return minitest_done();
}
