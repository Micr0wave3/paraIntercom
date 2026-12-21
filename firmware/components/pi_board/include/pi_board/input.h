/* Knob (EC11 encoder + push) and talk key, delivered as UI events:
 * EV_TURN, EV_PRESS, EV_LONG_PRESS (10 s), EV_KEY_DOWN, EV_KEY_UP.
 * Each of the four pins also wakes the chip from light sleep. */
#pragma once

#include "pi_core/ui.h"

typedef void (*input_cb_t)(const ui_event_t *ev);

/* Starts the input task; cb runs in that task. */
void input_init(input_cb_t cb);

/* For the self-test: raw encoder count and key level. */
int input_raw_count(void);
bool input_key_down(void);
