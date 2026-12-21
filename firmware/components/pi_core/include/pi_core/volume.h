/* Speaker volume: 11 levels, 3 dB apart; 9 is unity, 10 is +3 dB. */
#ifndef PI_VOLUME_H
#define PI_VOLUME_H

#include <stddef.h>
#include <stdint.h>

#define VOLUME_MAX 10
#define VOLUME_DEFAULT 6

/* Scale n samples in place by the level's Q8 gain, saturating to int16.
 * Levels outside 0..VOLUME_MAX are clamped. */
void volume_apply(int16_t *pcm, size_t n, int level);

#endif
