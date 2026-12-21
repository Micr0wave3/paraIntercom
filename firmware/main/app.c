#include "app.h"

#include <stdlib.h>
#include <string.h>

#include "esp_log.h"
#include "esp_pm.h"
#include "esp_sleep.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "pi_board/audio.h"
#include "pi_board/display.h"
#include "pi_board/input.h"
#include "pi_board/power.h"
#include "pi_core/battery.h"
#include "pi_core/callflow.h"
#include "pi_core/jitter.h"
#include "pi_core/peers.h"
#include "pi_core/ui.h"
#include "pi_core/volume.h"
#include "pi_net/link.h"
#include "pi_net/provision.h"
#include "pi_net/wifi.h"

#define TICK_MS 100
#define HOUSE_IDLE_MS 1000
#define HOUSE_CALL_MS 20
#define AWAKE_AFTER_CALL_MS 2000
#define SETUP_SLEEP_MS (10 * 60 * 1000)    /* setup mode on battery: give up after 10 min */
#define CHARGE_ME_SHOW_MS 3000

static const char *TAG = "app";

/* pi_core state, shared by the tasks below and guarded by `core` */
static SemaphoreHandle_t core;
static cf_t cf;
static peers_t peers;
static ui_t ui;
static jb_t jb;

static QueueHandle_t ui_q;
static TaskHandle_t ui_task_h, mic_task_h, spk_task_h, house_task_h;
static char self_name[PI_NAME_MAX + 1];
static volatile bool talking;
static volatile bool chime_pending;
static volatile int battery_pct = 100;
static volatile bool usb;
static esp_pm_lock_handle_t awake_lock;
static bool awake_held;

static uint32_t now_ms(void) { return (uint32_t)(esp_timer_get_time() / 1000); }
static void lock(void) { xSemaphoreTake(core, portMAX_DELAY); }
static void unlock(void) { xSemaphoreGive(core); }

static void post(ui_ev_type_t type, uint32_t peer)
{
    ui_event_t ev = {.type = type, .peer = peer, .usb = usb, .now_ms = now_ms()};
    xQueueSend(ui_q, &ev, 0);
}

/* ---- settings (NVS namespace "pi") ---- */

static int32_t nvs_get_or(const char *key, int32_t dflt)
{
    nvs_handle_t h;
    int32_t v = dflt;
    if (nvs_open("pi", NVS_READONLY, &h) == ESP_OK) {
        nvs_get_i32(h, key, &v);
        nvs_close(h);
    }
    return v;
}

static void nvs_put(const char *key, int32_t v)
{
    nvs_handle_t h;
    if (nvs_open("pi", NVS_READWRITE, &h) == ESP_OK) {
        nvs_set_i32(h, key, v);
        nvs_commit(h);
        nvs_close(h);
    }
}

static void forget_wifi_and_restart(void)
{
    nvs_handle_t h;
    if (nvs_open("pi", NVS_READWRITE, &h) == ESP_OK) {
        nvs_erase_key(h, "ssid");
        nvs_erase_key(h, "pass");
        nvs_commit(h);
        nvs_close(h);
    }
    esp_restart();
}

/* ---- power-save hold (with `core` held): no light sleep and no Wi-Fi modem sleep from the
 * start of a call until AWAKE_AFTER_CALL_MS after it ---- */

static void stay_awake(void)
{
    if (!awake_held) {
        esp_pm_lock_acquire(awake_lock);
        wifi_power_save(false);
        awake_held = true;
    }
    if (house_task_h)
        xTaskNotifyGive(house_task_h);         /* switch to the call tick */
}

static void allow_sleep(void)
{
    if (awake_held) {
        wifi_power_save(!usb);
        esp_pm_lock_release(awake_lock);
        awake_held = false;
    }
}

/* ---- call flow callbacks (run with `core` held) ---- */

static void cf_send(void *ctx, uint32_t to, const pi_msg_t *m)
{
    (void)ctx;
    link_send(to, m);
}

static void cf_event(void *ctx, cf_event_t ev, uint32_t peer, const pi_msg_t *m)
{
    (void)ctx;
    switch (ev) {
    case CFE_CALL_IN:
        stay_awake();
        jb_reset(&jb);
        chime_pending = true;
        post(EV_CALL_IN, peer);
        xTaskNotifyGive(spk_task_h);
        break;
    case CFE_AUDIO:
        jb_push(&jb, m->seq, m->u.audio.pcm);
        break;
    case CFE_CALL_END:
        post(EV_CALL_END, peer);
        break;
    case CFE_NO_ANSWER:
        post(EV_NO_ANSWER, peer);
        break;
    case CFE_BUSY:
        post(EV_BUSY, peer);
        break;
    case CFE_CONNECTED:
        break;
    }
}

static void on_link(uint32_t from, const pi_msg_t *m)
{
    lock();
    if (m->type == PI_HELLO)
        peers_seen(&peers, from, m->u.hello.name, m->u.hello.on_usb != 0, now_ms());
    else
        cf_on_msg(&cf, from, m, now_ms());
    unlock();
}

static void on_input(const ui_event_t *ev)
{
    xQueueSend(ui_q, ev, 0);
}

/* ---- tasks ---- */

static void start_talk(uint32_t target, uint32_t now)
{
    uint32_t ids[PEERS_MAX];
    size_t n = 0;
    if (target == PI_ID_EVERYONE) {
        const peer_t *list[PEERS_MAX];
        size_t k = peers_sorted(&peers, list, PEERS_MAX);
        for (size_t i = 0; i < k; i++)
            ids[n++] = list[i]->id;
    } else {
        ids[n++] = target;
    }
    if (n == 0)
        return;
    stay_awake();
    cf_talk_start(&cf, ids, n, now);
    talking = true;
    xTaskNotifyGive(mic_task_h);
}

static void ui_task(void *arg)
{
    (void)arg;
    uint32_t next_tick = now_ms() + TICK_MS;
    for (;;) {
        ui_event_t ev;
        uint32_t now = now_ms();
        int32_t wait = (int32_t)(next_tick - now);
        if (wait < 0)
            wait = 0;
        if (xQueueReceive(ui_q, &ev, pdMS_TO_TICKS(wait)) != pdTRUE) {
            ev = (ui_event_t){.type = EV_TICK, .now_ms = now_ms()};
            next_tick = ev.now_ms + TICK_MS;
        }

        ui_actions_t act;
        lock();
        ui_step(&ui, &peers, &ev, &act);
        if (act.start_talk)
            start_talk(act.talk_target, ev.now_ms);
        if (act.stop_talk) {
            cf_talk_stop(&cf, ev.now_ms);
            talking = false;
        }
        ui_t snap = ui;
        unlock();

        if (act.save_volume)
            nvs_put("vol", snap.volume);
        if (act.save_target)
            nvs_put("target", (int32_t)snap.target);
        display_set_on(act.screen_on);
        display_set_dim(act.screen_dim);
        if (act.screen_on) {
            lock();
            display_render(&snap, &peers, battery_pct, power_charging(), wifi_connected(), self_name);
            unlock();
        }
        if (act.enter_setup)
            forget_wifi_and_restart();
        if (act.deep_sleep) {
            vTaskDelay(pdMS_TO_TICKS(CHARGE_ME_SHOW_MS));    /* "Charge me" stays readable */
            power_deep_sleep();
        }
    }
}

static void mic_task(void *arg)
{
    (void)arg;
    static int16_t frame[PI_FRAME_SAMPLES];
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        audio_mic_enable(true);
        while (talking) {
            if (!audio_mic_frame(frame))
                continue;
            lock();
            cf_talk_audio(&cf, frame, now_ms());
            unlock();
        }
        audio_mic_enable(false);
    }
}

static void spk_task(void *arg)
{
    (void)arg;
    static int16_t frame[PI_FRAME_SAMPLES];
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        for (;;) {
            if (chime_pending) {           /* before any audio: frames wait in the buffer */
                chime_pending = false;
                lock();
                int v = ui.volume;
                unlock();
                audio_chime(v);
                continue;
            }
            lock();
            int vol = ui.volume;
            /* after the call, drain what is buffered; an unprimed remainder is dropped */
            bool live = cf.receiving || (jb.playing && jb.count > 0);
            bool got = live && jb_pop(&jb, frame);
            unlock();
            if (!live)
                break;
            if (got)
                volume_apply(frame, PI_FRAME_SAMPLES, vol);
            else
                memset(frame, 0, sizeof frame);   /* priming: keep the I2S clock paced */
            audio_play_frame(frame);              /* blocks ~20 ms: paces the loop */
        }
        audio_speaker_enable(false);
        lock();
        jb_reset(&jb);
        unlock();
    }
}

static void house_task(void *arg)
{
    (void)arg;
    uint32_t last_slow = 0, idle_since = now_ms();
    bool critical_sent = false;
    for (;;) {
        uint32_t now = now_ms();
        lock();
        cf_tick(&cf, now);
        bool busy = cf_busy(&cf);
        if (!cf.talking)
            talking = false;
        if (busy)
            idle_since = now;
        else if (awake_held && now - idle_since >= AWAKE_AFTER_CALL_MS)
            allow_sleep();
        bool held = awake_held;
        unlock();

        if (now - last_slow >= HOUSE_IDLE_MS) {
            last_slow = now;
            lock();
            peers_expire(&peers, now);
            unlock();
            int mv = power_battery_mv();
            battery_pct = battery_percent(mv);
            bool u = power_usb_present();
            if (u != usb) {
                usb = u;
                lock();
                power_set_mode_usb(u);
                if (awake_held)
                    wifi_power_save(false);
                unlock();
                link_set_on_usb(u);
                link_hello_now();
                post(EV_USB, 0);
                critical_sent = false;
            }
            if (!usb && mv < BATTERY_CRITICAL_MV && !critical_sent) {
                critical_sent = true;
                post(EV_BATTERY_CRITICAL, 0);
            }
        }
        ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(busy || held ? HOUSE_CALL_MS : HOUSE_IDLE_MS));
    }
}

/* ---- boot paths ---- */

static int mic_level(const int16_t *pcm)
{
    int peak = 0;
    for (int i = 0; i < PI_FRAME_SAMPLES; i++) {
        int v = abs(pcm[i]);
        if (v > peak)
            peak = v;
    }
    int level = 0;                 /* ~3 dB per step from about -48 dBFS */
    for (int t = 128; t <= peak && level < 16; t = t * 3 / 2 + 1)
        level++;
    return level;
}

static void run_selftest(void)
{
    static int16_t frame[PI_FRAME_SAMPLES];
    ESP_LOGI(TAG, "self-test");
    audio_init();
    audio_mic_enable(true);
    bool was_down = true;          /* the key is held while booting into the test */
    int level = 0;
    for (;;) {
        if (audio_mic_frame(frame))
            level = mic_level(frame);
        bool down = input_key_down();
        display_selftest(input_raw_count(), down, level);
        if (down && !was_down) {
            audio_mic_enable(false);
            audio_chime(VOLUME_DEFAULT);
            audio_speaker_enable(false);
            audio_mic_enable(true);
        }
        was_down = down;
    }
}

static void run_setup(void)
{
    provision_start();
    display_setup_screen(provision_ap_ssid());
    uint32_t t0 = now_ms();
    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(1000));
        if (!power_usb_present() && now_ms() - t0 >= SETUP_SLEEP_MS) {
            ESP_LOGI(TAG, "setup timed out on battery");
            power_deep_sleep();
        }
    }
}

static void run_intercom(void)
{
    nvs_handle_t h;
    size_t len = sizeof self_name;
    if (nvs_open("pi", NVS_READONLY, &h) == ESP_OK) {
        nvs_get_str(h, "name", self_name, &len);
        nvs_close(h);
    }
    int vol = (int)nvs_get_or("vol", VOLUME_DEFAULT);
    uint32_t target = (uint32_t)nvs_get_or("target", (int32_t)PI_ID_EVERYONE);

    core = xSemaphoreCreateMutex();
    ESP_ERROR_CHECK(esp_pm_lock_create(ESP_PM_NO_LIGHT_SLEEP, 0, "call", &awake_lock));
    wifi_start_sta();
    usb = power_usb_present();
    peers_init(&peers);
    jb_reset(&jb);
    cf_init(&cf, wifi_self_id(), cf_send, cf_event, NULL);
    ui_init(&ui, vol, target, usb, now_ms());

    xTaskCreate(mic_task, "mic", 4096, NULL, 14, &mic_task_h);
    xTaskCreate(spk_task, "spk", 4096, NULL, 14, &spk_task_h);
    xTaskCreate(house_task, "house", 4096, NULL, 9, &house_task_h);
    xTaskCreate(ui_task, "ui", 6144, NULL, 8, &ui_task_h);
    audio_init();
    link_set_on_usb(usb);
    link_start(self_name, on_link);
    power_set_mode_usb(usb);
}

void app_run(void)
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        err = nvs_flash_init();
    }
    ESP_ERROR_CHECK(err);
    power_init();
    ui_q = xQueueCreate(16, sizeof(ui_event_t));
    display_init();
    input_init(on_input);
    vTaskDelay(pdMS_TO_TICKS(50));     /* let the key's debounce settle */

    /* key held at power-on (not a key wake from deep sleep) -> self-test */
    bool key_wake = esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_EXT1;
    if (input_key_down() && !key_wake)
        run_selftest();
    else if (!wifi_has_credentials())
        run_setup();
    else
        run_intercom();
}
