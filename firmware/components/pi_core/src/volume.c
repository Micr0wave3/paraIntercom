#include "pi_core/volume.h"

static const int32_t gain_q8[VOLUME_MAX + 1] = {0, 16, 23, 32, 45, 64, 91, 128, 181, 256, 362};

void volume_apply(int16_t *pcm, size_t n, int level)
{
    if (level < 0)
        level = 0;
    if (level > VOLUME_MAX)
        level = VOLUME_MAX;
    int32_t g = gain_q8[level];
    for (size_t i = 0; i < n; i++) {
        int32_t v = (int32_t)pcm[i] * g / 256;
        if (v > INT16_MAX)
            v = INT16_MAX;
        if (v < INT16_MIN)
            v = INT16_MIN;
        pcm[i] = (int16_t)v;
    }
}
