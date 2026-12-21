#include <math.h>

#include "pi_board/audio.h"
#include "pi_core/volume.h"

#define RATE 16000
#define TONE_FRAMES 6              /* 6 x 20 ms = 120 ms */
#define FADE 80                    /* 5 ms fade in/out against clicks */
#define LEVEL 8000.0f

void audio_chime(int volume)
{
    static const float freqs[2] = {880.0f, 1320.0f};
    static int16_t frame[PI_FRAME_SAMPLES];
    const int total = TONE_FRAMES * PI_FRAME_SAMPLES;
    for (int t = 0; t < 2; t++) {
        for (int k = 0; k < TONE_FRAMES; k++) {
            for (int i = 0; i < PI_FRAME_SAMPLES; i++) {
                int n = k * PI_FRAME_SAMPLES + i;
                float env = n < FADE ? (float)n / FADE : n > total - FADE ? (float)(total - n) / FADE : 1.0f;
                frame[i] = (int16_t)(LEVEL * env * sinf(2.0f * (float)M_PI * freqs[t] * (float)n / RATE));
            }
            volume_apply(frame, PI_FRAME_SAMPLES, volume);
            audio_play_frame(frame);
        }
    }
}
