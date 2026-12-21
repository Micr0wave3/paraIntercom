/* Receive-side jitter buffer for one call's AUDIO frames.
 *
 * Frames are filed by their seq (wrap-safe, 16-bit). Playback starts once
 * JB_START_FRAMES frames are buffered (about 60 ms); from then on every
 * pop yields a frame, silence where one is missing or late. */
#ifndef PI_JITTER_H
#define PI_JITTER_H

#include <stdbool.h>
#include <stdint.h>

#include "pi_core/protocol.h"

#define JB_SLOTS 64            /* a power of two dividing 65536 */
#define JB_START_FRAMES 3

typedef struct {
    int16_t pcm[JB_SLOTS][PI_FRAME_SAMPLES];
    uint16_t seq[JB_SLOTS];
    bool present[JB_SLOTS];
    uint16_t next;             /* seq of the next frame to play */
    uint16_t count;            /* frames buffered */
    bool have_next;            /* a frame has arrived since the reset */
    bool playing;              /* primed: pops always yield a frame */
} jb_t;

void jb_reset(jb_t *jb);

/* File a frame. Duplicates, frames already played and frames JB_SLOTS or
 * more ahead of the next one to play are dropped. */
void jb_push(jb_t *jb, uint16_t seq, const int16_t pcm[PI_FRAME_SAMPLES]);

/* False until JB_START_FRAMES frames are buffered; then true on every call,
 * with zeros for a missing frame. */
bool jb_pop(jb_t *jb, int16_t out[PI_FRAME_SAMPLES]);

#endif
