#include "pi_core/ui.h"

#include <string.h>

static void set_state(ui_t *ui, ui_state_t s, uint32_t now_ms)
{
    if (ui->state != s) {
        ui->state = s;
        ui->state_since_ms = now_ms;
    }
}

void ui_init(ui_t *ui, int volume, uint32_t last_target, bool usb, uint32_t now_ms)
{
    memset(ui, 0, sizeof *ui);
    ui->state = UI_BROWSE;        /* show the screen at boot; timeouts apply */
    ui->volume = volume;
    ui->target = last_target;
    ui->last_used = last_target;
    ui->usb = usb;
    ui->last_input_ms = now_ms;
    ui->state_since_ms = now_ms;
}

size_t ui_targets(const ui_t *ui, const peers_t *peers, uint32_t *ids, size_t cap)
{
    (void)ui;
    const peer_t *sorted[PEERS_MAX];
    size_t n = peers_sorted(peers, sorted, PEERS_MAX);
    size_t k = 0;
    for (size_t i = 0; i < n && k + 1 < cap; i++)
        ids[k++] = sorted[i]->id;
    if (k < cap)
        ids[k++] = PI_ID_EVERYONE;
    return k;
}

/* An id still worth calling: Everyone, or a unit in the table. */
static uint32_t online_or_everyone(const peers_t *peers, uint32_t id)
{
    return (id == PI_ID_EVERYONE || peers_find(peers, id) != NULL) ? id : PI_ID_EVERYONE;
}

static void scroll(ui_t *ui, const peers_t *peers, int32_t steps)
{
    uint32_t ids[PEERS_MAX + 1];
    int32_t n = (int32_t)ui_targets(ui, peers, ids, PEERS_MAX + 1);
    int32_t at = n - 1;           /* Everyone if the target is not listed */
    for (int32_t i = 0; i < n; i++)
        if (ids[i] == ui->target)
            at = i;
    at = ((at + steps) % n + n) % n;
    ui->target = ids[at];
}

static void set_banner(ui_t *ui, const char *text, uint32_t now_ms)
{
    strncpy(ui->banner, text, sizeof ui->banner - 1);
    ui->banner[sizeof ui->banner - 1] = '\0';
    ui->banner_since_ms = now_ms;
}

static void on_input(ui_t *ui, const peers_t *peers, const ui_event_t *ev, ui_actions_t *out)
{
    uint32_t now = ev->now_ms;
    ui->last_input_ms = now;
    switch (ev->type) {
    case EV_TURN:
        if (ui->state == UI_DARK)
            set_state(ui, UI_BROWSE, now);          /* the first turn only wakes */
        else if (ui->state == UI_VOLUME) {
            int v = ui->volume + ev->steps;
            ui->volume = v < 0 ? 0 : v > 10 ? 10 : v;
            out->save_volume = true;
        } else if (ui->state == UI_BROWSE || ui->state == UI_REPLY) {
            scroll(ui, peers, ev->steps);
            set_state(ui, UI_BROWSE, now);
        }
        break;
    case EV_PRESS:
        if (ui->state == UI_VOLUME)
            set_state(ui, UI_BROWSE, now);
        else if (ui->state == UI_DARK || ui->state == UI_BROWSE || ui->state == UI_REPLY)
            set_state(ui, UI_VOLUME, now);
        break;
    case EV_LONG_PRESS:
        if (ui->state != UI_TALK && ui->state != UI_CHARGE_ME) {
            set_state(ui, UI_SETUP, now);
            out->enter_setup = true;
        }
        break;
    case EV_KEY_DOWN: {
        if (ui->state == UI_TALK || ui->state == UI_RECEIVE || ui->state == UI_SETUP ||
            ui->state == UI_CHARGE_ME)
            break;
        uint32_t to = ui->state == UI_REPLY ? ui->reply_to
                    : ui->state == UI_DARK  ? ui->last_used
                                            : ui->target;
        to = online_or_everyone(peers, to);
        out->start_talk = true;
        out->talk_target = to;
        out->save_target = true;
        ui->target = ui->last_used = to;
        ui->banner[0] = '\0';
        set_state(ui, UI_TALK, now);
        break;
    }
    case EV_KEY_UP:
        if (ui->state == UI_TALK) {
            out->stop_talk = true;
            set_state(ui, UI_BROWSE, now);
        }
        break;
    default:
        break;
    }
}

void ui_step(ui_t *ui, const peers_t *peers, const ui_event_t *ev, ui_actions_t *out)
{
    uint32_t now = ev->now_ms;
    memset(out, 0, sizeof *out);

    switch (ev->type) {
    case EV_TURN:
    case EV_PRESS:
    case EV_LONG_PRESS:
    case EV_KEY_DOWN:
    case EV_KEY_UP:
        on_input(ui, peers, ev, out);
        break;
    case EV_CALL_IN:
        if (ui->state != UI_TALK && ui->state != UI_SETUP && ui->state != UI_CHARGE_ME) {
            ui->reply_to = ev->peer;
            set_state(ui, UI_RECEIVE, now);
        }
        break;
    case EV_CALL_END:
        if (ui->state == UI_RECEIVE)
            set_state(ui, UI_REPLY, now);
        break;
    case EV_NO_ANSWER:
        set_banner(ui, "No answer", now);
        break;
    case EV_BUSY:
        set_banner(ui, "Busy", now);
        break;
    case EV_BATTERY_CRITICAL:
        if (!ui->usb && ui->state != UI_TALK) {
            set_state(ui, UI_CHARGE_ME, now);
            out->deep_sleep = true;
        }
        break;
    case EV_USB:
        ui->usb = ev->usb;
        break;
    case EV_TICK:
        break;
    }

    /* timeouts */
    if (ui->banner[0] != '\0' && now - ui->banner_since_ms >= UI_BANNER_MS)
        ui->banner[0] = '\0';
    if (ui->state == UI_VOLUME && now - ui->last_input_ms >= UI_VOLUME_TIMEOUT_MS)
        set_state(ui, UI_BROWSE, now);
    if (ui->state == UI_REPLY && now - ui->state_since_ms >= UI_REPLY_WINDOW_MS)
        set_state(ui, UI_BROWSE, now);
    if (ui->state == UI_BROWSE && !ui->usb && now - ui->last_input_ms >= UI_SCREEN_TIMEOUT_MS &&
        now - ui->state_since_ms >= UI_SCREEN_TIMEOUT_MS) {
        set_state(ui, UI_DARK, now);
        ui->target = ui->last_used;
    }
    if (ui->state != UI_DARK)
        ui->target = online_or_everyone(peers, ui->target);

    out->screen_on = ui->state != UI_DARK;
    out->screen_dim = ui->usb && ui->state == UI_BROWSE && now - ui->last_input_ms >= UI_DIM_TIMEOUT_MS;
}
