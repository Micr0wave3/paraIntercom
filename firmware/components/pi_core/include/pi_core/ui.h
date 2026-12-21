/* What the screen shows and what the controls do: a pure state machine.
 * The app feeds it events and carries out the actions it returns. */
#ifndef PI_UI_H
#define PI_UI_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "pi_core/peers.h"

#define UI_SCREEN_TIMEOUT_MS 10000u   /* battery: screen off */
#define UI_DIM_TIMEOUT_MS    30000u   /* USB: screen dims, stays on */
#define UI_VOLUME_TIMEOUT_MS  5000u
#define UI_REPLY_WINDOW_MS   30000u
#define UI_LONG_PRESS_MS     10000u
#define UI_BANNER_MS          3000u

typedef enum { UI_DARK, UI_BROWSE, UI_VOLUME, UI_TALK, UI_RECEIVE, UI_REPLY, UI_SETUP, UI_CHARGE_ME } ui_state_t;
typedef enum { EV_TURN, EV_PRESS, EV_LONG_PRESS, EV_KEY_DOWN, EV_KEY_UP, EV_CALL_IN, EV_CALL_END,
               EV_NO_ANSWER, EV_BUSY, EV_TICK, EV_BATTERY_CRITICAL, EV_USB } ui_ev_type_t;

typedef struct {
    ui_ev_type_t type;
    int32_t steps;     /* EV_TURN: detents, + clockwise */
    uint32_t peer;     /* EV_CALL_IN, EV_NO_ANSWER, EV_BUSY */
    bool usb;          /* EV_USB: now on USB power */
    uint32_t now_ms;
} ui_event_t;

typedef struct {
    bool screen_on, screen_dim, start_talk, stop_talk, enter_setup, deep_sleep, save_volume, save_target;
    uint32_t talk_target;   /* with start_talk: a unit id or PI_ID_EVERYONE */
} ui_actions_t;

typedef struct {
    ui_state_t state;
    int volume;
    uint32_t target, last_used, reply_to, last_input_ms, state_since_ms;
    bool usb;
    char banner[24];        /* "No answer", "Busy" or "" */
    uint32_t banner_since_ms;
} ui_t;

void ui_init(ui_t *ui, int volume, uint32_t last_target, bool usb, uint32_t now_ms);
void ui_step(ui_t *ui, const peers_t *peers, const ui_event_t *ev, ui_actions_t *out);

/* The target list: online units sorted by name, then PI_ID_EVERYONE. */
size_t ui_targets(const ui_t *ui, const peers_t *peers, uint32_t *ids, size_t cap);

#endif
