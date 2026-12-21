#include <string.h>

#include "minitest.h"
#include "pi_core/ui.h"

#define A 10u   /* "Attic" */
#define B 20u   /* "bath" */
#define C 30u   /* "Kitchen" */
#define ALL PI_ID_EVERYONE

static peers_t peers;
static ui_t ui;
static ui_actions_t act;

static void setup(uint32_t last_target, bool usb)
{
    peers_init(&peers);
    peers_seen(&peers, A, "Attic", false, 0);
    peers_seen(&peers, B, "bath", false, 0);
    ui_init(&ui, 6, last_target, usb, 0);
}

static void step(ui_ev_type_t type, uint32_t now, int32_t steps, uint32_t peer)
{
    ui_event_t ev = {type, steps, peer, false, now};
    if (type == EV_USB)
        ev.usb = steps != 0;
    ui_step(&ui, &peers, &ev, &act);
}

static void go_dark(uint32_t *now)
{
    *now += UI_SCREEN_TIMEOUT_MS;
    step(EV_TICK, *now, 0, 0);
}

TEST(test_first_turn_only_wakes)
{
    uint32_t now = 0;
    setup(A, false);
    go_dark(&now);
    CHECK_EQ_INT(ui.state, UI_DARK);
    CHECK(!act.screen_on);
    step(EV_TURN, now += 100, 1, 0);
    CHECK_EQ_INT(ui.state, UI_BROWSE);
    CHECK(act.screen_on);
    CHECK_EQ_INT(ui.target, A);
    step(EV_TURN, now += 100, 1, 0);
    CHECK_EQ_INT(ui.target, B);
}

TEST(test_turn_scrolls_and_wraps)
{
    setup(A, false);
    step(EV_TURN, 100, 1, 0);
    CHECK_EQ_INT(ui.target, B);
    step(EV_TURN, 200, 1, 0);
    CHECK_EQ_INT(ui.target, ALL);
    step(EV_TURN, 300, 1, 0);
    CHECK_EQ_INT(ui.target, A);
    step(EV_TURN, 400, -1, 0);
    CHECK_EQ_INT(ui.target, ALL);
    step(EV_TURN, 500, 4, 0);       /* 3 entries: +4 from Everyone is A */
    CHECK_EQ_INT(ui.target, A);
}

TEST(test_everyone_is_last)
{
    uint32_t ids[PEERS_MAX + 1];
    setup(A, false);
    peers_seen(&peers, C, "Kitchen", false, 0);
    CHECK_EQ_INT(ui_targets(&ui, &peers, ids, PEERS_MAX + 1), 4);
    CHECK_EQ_INT(ids[0], A);
    CHECK_EQ_INT(ids[1], B);
    CHECK_EQ_INT(ids[2], C);
    CHECK_EQ_INT(ids[3], ALL);
    peers_init(&peers);
    CHECK_EQ_INT(ui_targets(&ui, &peers, ids, PEERS_MAX + 1), 1);
    CHECK_EQ_INT(ids[0], ALL);
}

TEST(test_press_volume_mode_and_timeout)
{
    setup(A, false);
    step(EV_PRESS, 1000, 0, 0);
    CHECK_EQ_INT(ui.state, UI_VOLUME);
    step(EV_TICK, 1000 + UI_VOLUME_TIMEOUT_MS - 1, 0, 0);
    CHECK_EQ_INT(ui.state, UI_VOLUME);
    step(EV_TICK, 1000 + UI_VOLUME_TIMEOUT_MS, 0, 0);
    CHECK_EQ_INT(ui.state, UI_BROWSE);
    step(EV_PRESS, 7000, 0, 0);
    step(EV_PRESS, 7100, 0, 0);     /* a second push returns at once */
    CHECK_EQ_INT(ui.state, UI_BROWSE);
}

TEST(test_volume_clamped)
{
    setup(A, false);
    step(EV_PRESS, 100, 0, 0);
    step(EV_TURN, 200, 2, 0);
    CHECK_EQ_INT(ui.volume, 8);
    CHECK(act.save_volume);
    CHECK_EQ_INT(ui.target, A);     /* turning in volume mode leaves the target */
    step(EV_TURN, 300, 10, 0);
    CHECK_EQ_INT(ui.volume, 10);
    step(EV_TURN, 400, -20, 0);
    CHECK_EQ_INT(ui.volume, 0);
}

TEST(test_dark_after_timeout_reverts_target)
{
    setup(A, false);
    step(EV_TURN, 1000, 1, 0);
    CHECK_EQ_INT(ui.target, B);
    step(EV_TICK, 1000 + UI_SCREEN_TIMEOUT_MS - 1, 0, 0);
    CHECK_EQ_INT(ui.state, UI_BROWSE);
    step(EV_TICK, 1000 + UI_SCREEN_TIMEOUT_MS, 0, 0);
    CHECK_EQ_INT(ui.state, UI_DARK);
    CHECK(!act.screen_on);
    CHECK_EQ_INT(ui.target, A);
}

TEST(test_usb_dims_instead_of_dark)
{
    setup(A, true);
    step(EV_TICK, UI_SCREEN_TIMEOUT_MS, 0, 0);
    CHECK_EQ_INT(ui.state, UI_BROWSE);
    CHECK(act.screen_on);
    CHECK(!act.screen_dim);
    step(EV_TICK, UI_DIM_TIMEOUT_MS, 0, 0);
    CHECK_EQ_INT(ui.state, UI_BROWSE);
    CHECK(act.screen_on);
    CHECK(act.screen_dim);
    step(EV_TURN, UI_DIM_TIMEOUT_MS + 10, 1, 0);
    CHECK(!act.screen_dim);
    /* unplugged: the battery rules apply again */
    step(EV_USB, UI_DIM_TIMEOUT_MS + 20, 0, 0);
    step(EV_TICK, UI_DIM_TIMEOUT_MS + 10 + UI_SCREEN_TIMEOUT_MS, 0, 0);
    CHECK_EQ_INT(ui.state, UI_DARK);
}

TEST(test_key_in_dark_talks_to_last_used)
{
    uint32_t now = 0;
    setup(B, false);
    go_dark(&now);
    step(EV_KEY_DOWN, now += 10, 0, 0);
    CHECK(act.start_talk);
    CHECK_EQ_INT(act.talk_target, B);
    CHECK(act.screen_on);
    CHECK_EQ_INT(ui.state, UI_TALK);
    step(EV_KEY_UP, now += 2000, 0, 0);
    CHECK(act.stop_talk);
    CHECK_EQ_INT(ui.state, UI_BROWSE);
}

TEST(test_reply_window_targets_caller)
{
    setup(A, false);
    step(EV_CALL_IN, 1000, 0, B);
    CHECK_EQ_INT(ui.state, UI_RECEIVE);
    CHECK(act.screen_on);
    step(EV_KEY_DOWN, 1500, 0, 0);       /* half-duplex: no talking over a call */
    CHECK(!act.start_talk);
    step(EV_CALL_END, 3000, 0, B);
    CHECK_EQ_INT(ui.state, UI_REPLY);
    step(EV_KEY_DOWN, 5000, 0, 0);
    CHECK(act.start_talk);
    CHECK_EQ_INT(act.talk_target, B);
    CHECK(act.save_target);
    CHECK_EQ_INT(ui.last_used, B);
    step(EV_KEY_UP, 6000, 0, 0);
    /* a second call; the reply window then expires */
    step(EV_TURN, 7000, -1, 0);          /* select A and call it */
    CHECK_EQ_INT(ui.target, A);
    step(EV_KEY_DOWN, 7100, 0, 0);
    step(EV_KEY_UP, 7200, 0, 0);
    CHECK_EQ_INT(ui.last_used, A);
    step(EV_CALL_IN, 8000, 0, B);
    step(EV_CALL_END, 9000, 0, B);
    step(EV_TICK, 9000 + UI_REPLY_WINDOW_MS - 1, 0, 0);
    CHECK_EQ_INT(ui.state, UI_REPLY);
    step(EV_TICK, 9000 + UI_REPLY_WINDOW_MS, 0, 0);
    CHECK(ui.state != UI_REPLY);
    step(EV_KEY_DOWN, 9000 + UI_REPLY_WINDOW_MS + 10, 0, 0);
    CHECK(act.start_talk);
    CHECK_EQ_INT(act.talk_target, A);    /* the caller no longer: the chosen unit */
}

TEST(test_call_in_ignored_while_talking)
{
    setup(A, false);
    step(EV_KEY_DOWN, 100, 0, 0);
    step(EV_CALL_IN, 200, 0, B);
    CHECK_EQ_INT(ui.state, UI_TALK);
    CHECK_EQ_INT(ui.reply_to, 0);
}

TEST(test_no_answer_banner)
{
    setup(A, false);
    step(EV_KEY_DOWN, 0, 0, 0);
    step(EV_NO_ANSWER, 1000, 0, A);
    CHECK_EQ_STR(ui.banner, "No answer");
    step(EV_TICK, 1000 + UI_BANNER_MS - 1, 0, 0);
    CHECK_EQ_STR(ui.banner, "No answer");
    step(EV_TICK, 1000 + UI_BANNER_MS, 0, 0);
    CHECK_EQ_STR(ui.banner, "");
    step(EV_BUSY, 5000, 0, A);
    CHECK_EQ_STR(ui.banner, "Busy");
}

TEST(test_long_press_enters_setup)
{
    setup(A, false);
    step(EV_LONG_PRESS, 100, 0, 0);
    CHECK_EQ_INT(ui.state, UI_SETUP);
    CHECK(act.enter_setup);
    CHECK(act.screen_on);
}

TEST(test_battery_critical_deep_sleep_only_on_battery)
{
    setup(A, true);
    step(EV_BATTERY_CRITICAL, 100, 0, 0);
    CHECK(!act.deep_sleep);
    CHECK(ui.state != UI_CHARGE_ME);
    step(EV_USB, 200, 0, 0);
    step(EV_BATTERY_CRITICAL, 300, 0, 0);
    CHECK(act.deep_sleep);
    CHECK_EQ_INT(ui.state, UI_CHARGE_ME);
}

TEST(test_target_offline_falls_back_to_everyone)
{
    uint32_t now = 0;
    setup(A, false);
    step(EV_TURN, 100, 1, 0);
    CHECK_EQ_INT(ui.target, B);
    peers_init(&peers);
    peers_seen(&peers, A, "Attic", false, 0);
    step(EV_TICK, 200, 0, 0);
    CHECK_EQ_INT(ui.target, ALL);
    /* the last used unit went offline too: a key press in the dark calls everyone */
    setup(B, false);
    go_dark(&now);
    peers_init(&peers);
    step(EV_KEY_DOWN, now += 10, 0, 0);
    CHECK_EQ_INT(act.talk_target, ALL);
}

int main(void)
{
    RUN(test_first_turn_only_wakes);
    RUN(test_turn_scrolls_and_wraps);
    RUN(test_everyone_is_last);
    RUN(test_press_volume_mode_and_timeout);
    RUN(test_volume_clamped);
    RUN(test_dark_after_timeout_reverts_target);
    RUN(test_usb_dims_instead_of_dark);
    RUN(test_key_in_dark_talks_to_last_used);
    RUN(test_reply_window_targets_caller);
    RUN(test_call_in_ignored_while_talking);
    RUN(test_no_answer_banner);
    RUN(test_long_press_enters_setup);
    RUN(test_battery_critical_deep_sleep_only_on_battery);
    RUN(test_target_offline_falls_back_to_everyone);
    return minitest_done();
}
