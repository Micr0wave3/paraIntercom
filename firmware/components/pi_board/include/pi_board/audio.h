/* I2S0 -> NS4168 amp (16 kHz, 16-bit stereo); I2S1 <- I2S MEMS mic
 * (16 kHz, 32-bit left slot). Enabled I2S channels block light sleep, so
 * each side runs only while needed. */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "pi_core/protocol.h"

void audio_init(void);
/* Speaker side on/off: I2S TX and the amp (AMP_CTRL). */
void audio_speaker_enable(bool on);
/* Mic side on/off: mic rail and I2S RX. */
void audio_mic_enable(bool on);
/* Play one 20 ms frame (mono, duplicated to L/R); enables the speaker. */
void audio_play_frame(const int16_t pcm[PI_FRAME_SAMPLES]);
/* Read one 20 ms frame from the mic; false if the mic is off or short. */
bool audio_mic_frame(int16_t out[PI_FRAME_SAMPLES]);
/* Two 120 ms tones (880 Hz, 1320 Hz) at the given volume level. */
void audio_chime(int volume);
