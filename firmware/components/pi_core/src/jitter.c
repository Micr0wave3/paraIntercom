#include "pi_core/jitter.h"

#include <string.h>

void jb_reset(jb_t *jb)
{
    memset(jb->present, 0, sizeof jb->present);
    jb->next = 0;
    jb->count = 0;
    jb->have_next = false;
    jb->playing = false;
}

void jb_push(jb_t *jb, uint16_t seq, const int16_t pcm[PI_FRAME_SAMPLES])
{
    if (!jb->have_next) {          /* the first frame of the call sets the start */
        jb->next = seq;
        jb->have_next = true;
    }
    uint16_t ahead = (uint16_t)(seq - jb->next);    /* already played: wraps huge */
    if (ahead >= JB_SLOTS)
        return;
    unsigned slot = seq % JB_SLOTS;
    if (jb->present[slot])         /* only seq can live here: a duplicate */
        return;
    memcpy(jb->pcm[slot], pcm, sizeof jb->pcm[slot]);
    jb->seq[slot] = seq;
    jb->present[slot] = true;
    jb->count++;
}

bool jb_pop(jb_t *jb, int16_t out[PI_FRAME_SAMPLES])
{
    if (!jb->playing) {
        if (jb->count < JB_START_FRAMES)
            return false;
        jb->playing = true;
    }
    unsigned slot = jb->next % JB_SLOTS;
    if (jb->present[slot] && jb->seq[slot] == jb->next) {
        memcpy(out, jb->pcm[slot], sizeof jb->pcm[slot]);
        jb->present[slot] = false;
        jb->count--;
    } else {
        memset(out, 0, sizeof(int16_t) * PI_FRAME_SAMPLES);
    }
    jb->next++;
    return true;
}
