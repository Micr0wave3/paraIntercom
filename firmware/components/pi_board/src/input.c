#include "pi_board/input.h"

#include "driver/gpio.h"
#include "driver/pulse_cnt.h"
#include "esp_sleep.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "pi_board/pins.h"

#define POLL_MS 10
#define DEBOUNCE_MS 20
#define IDLE_AFTER_MS 300          /* keep polling this long after the last change */
#define COUNTS_PER_DETENT 4        /* EC11: one quadrature cycle per detent */
#define ENC_REVERSE 0              /* set to 1 if clockwise scrolls backwards */

static const gpio_num_t pins[4] = {PIN_ENC_A, PIN_ENC_B, PIN_ENC_SW, PIN_TALK_KEY};
static input_cb_t callback;
static TaskHandle_t task;
static pcnt_unit_handle_t pcnt;
static bool pcnt_running;
static volatile uint32_t disarmed;   /* pins whose wake interrupt fired */
static volatile int raw_count;

static uint32_t now_ms(void) { return (uint32_t)(esp_timer_get_time() / 1000); }

/* Wake (and interrupt) on the level opposite to the pin's current one, so
 * any change wakes the chip and a held pin does not keep it awake. */
static void arm(int i)
{
    gpio_int_type_t t = gpio_get_level(pins[i]) ? GPIO_INTR_LOW_LEVEL : GPIO_INTR_HIGH_LEVEL;
    gpio_wakeup_enable(pins[i], t);
    gpio_intr_enable(pins[i]);
}

static void on_pin(void *arg)
{
    int i = (int)(intptr_t)arg;
    gpio_intr_disable(pins[i]);          /* level interrupt: once until re-armed */
    disarmed |= 1u << i;
    BaseType_t woken = pdFALSE;
    vTaskNotifyGiveFromISR(task, &woken);
    portYIELD_FROM_ISR(woken);
}

static void emit(ui_ev_type_t type, int32_t steps)
{
    ui_event_t ev = {.type = type, .steps = steps, .now_ms = now_ms()};
    callback(&ev);
}

static void pcnt_run(bool run)
{
    if (run == pcnt_running)
        return;
    if (run) {                           /* the glitch filter blocks light sleep: run only when busy */
        pcnt_unit_enable(pcnt);
        pcnt_unit_start(pcnt);
    } else {
        pcnt_unit_stop(pcnt);
        pcnt_unit_disable(pcnt);
    }
    pcnt_running = run;
}

typedef struct { int stable, candidate; uint32_t since; } debounce_t;

/* Returns true when the debounced level changes. */
static bool debounce(debounce_t *d, int level, uint32_t now)
{
    if (level != d->candidate) {
        d->candidate = level;
        d->since = now;
    } else if (d->candidate != d->stable && now - d->since >= DEBOUNCE_MS) {
        d->stable = d->candidate;
        return true;
    }
    return false;
}

static void input_task(void *arg)
{
    (void)arg;
    debounce_t key = {1, 1, 0}, sw = {1, 1, 0};
    uint32_t last_change = now_ms(), sw_down_at = 0;
    bool long_sent = false, busy = true;
    int acc = 0;

    for (;;) {
        ulTaskNotifyTake(pdTRUE, busy ? pdMS_TO_TICKS(POLL_MS) : portMAX_DELAY);
        uint32_t now = now_ms();
        if (disarmed) {
            last_change = now;
            pcnt_run(true);
        }

        int count = 0;
        if (pcnt_running && pcnt_unit_get_count(pcnt, &count) == ESP_OK && count != 0) {
            pcnt_unit_clear_count(pcnt);
            raw_count += count;
            acc += ENC_REVERSE ? -count : count;
            last_change = now;
        }
        int steps = acc / COUNTS_PER_DETENT;
        if (steps != 0) {
            acc -= steps * COUNTS_PER_DETENT;
            emit(EV_TURN, steps);
        }

        if (debounce(&key, gpio_get_level(PIN_TALK_KEY), now)) {
            emit(key.stable ? EV_KEY_UP : EV_KEY_DOWN, 0);
            last_change = now;
        }
        if (debounce(&sw, gpio_get_level(PIN_ENC_SW), now)) {
            last_change = now;
            if (!sw.stable) {
                sw_down_at = now;
                long_sent = false;
            } else if (!long_sent) {
                emit(EV_PRESS, 0);
            }
        }
        if (!sw.stable && !long_sent && now - sw_down_at >= UI_LONG_PRESS_MS) {
            long_sent = true;
            emit(EV_LONG_PRESS, 0);
        }

        busy = !key.stable || !sw.stable || key.candidate != key.stable || sw.candidate != sw.stable ||
               now - last_change < IDLE_AFTER_MS;
        if (!busy) {                     /* going idle: stop the counter, re-arm every pin */
            pcnt_run(false);
            acc = 0;
            uint32_t d = disarmed;
            disarmed = 0;
            for (int i = 0; i < 4; i++)
                if (d & (1u << i))
                    arm(i);
        }
    }
}

void input_init(input_cb_t cb)
{
    callback = cb;

    pcnt_unit_config_t ucfg = {.high_limit = 1000, .low_limit = -1000};
    ESP_ERROR_CHECK(pcnt_new_unit(&ucfg, &pcnt));
    pcnt_glitch_filter_config_t filter = {.max_glitch_ns = 1000};
    ESP_ERROR_CHECK(pcnt_unit_set_glitch_filter(pcnt, &filter));
    pcnt_chan_config_t ca_cfg = {.edge_gpio_num = PIN_ENC_A, .level_gpio_num = PIN_ENC_B};
    pcnt_chan_config_t cb_cfg = {.edge_gpio_num = PIN_ENC_B, .level_gpio_num = PIN_ENC_A};
    pcnt_channel_handle_t ca, cbh;
    ESP_ERROR_CHECK(pcnt_new_channel(pcnt, &ca_cfg, &ca));
    ESP_ERROR_CHECK(pcnt_new_channel(pcnt, &cb_cfg, &cbh));
    pcnt_channel_set_edge_action(ca, PCNT_CHANNEL_EDGE_ACTION_DECREASE, PCNT_CHANNEL_EDGE_ACTION_INCREASE);
    pcnt_channel_set_level_action(ca, PCNT_CHANNEL_LEVEL_ACTION_KEEP, PCNT_CHANNEL_LEVEL_ACTION_INVERSE);
    pcnt_channel_set_edge_action(cbh, PCNT_CHANNEL_EDGE_ACTION_INCREASE, PCNT_CHANNEL_EDGE_ACTION_DECREASE);
    pcnt_channel_set_level_action(cbh, PCNT_CHANNEL_LEVEL_ACTION_KEEP, PCNT_CHANNEL_LEVEL_ACTION_INVERSE);
    pcnt_unit_clear_count(pcnt);

    gpio_config_t io = {          /* external pull-ups and RC filters on all four */
        .pin_bit_mask = BIT64(PIN_ENC_A) | BIT64(PIN_ENC_B) | BIT64(PIN_ENC_SW) | BIT64(PIN_TALK_KEY),
        .mode = GPIO_MODE_INPUT,
        .intr_type = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&io));

    xTaskCreate(input_task, "input", 3072, NULL, 10, &task);
    ESP_ERROR_CHECK(gpio_install_isr_service(0));
    for (int i = 0; i < 4; i++) {
        ESP_ERROR_CHECK(gpio_isr_handler_add(pins[i], on_pin, (void *)(intptr_t)i));
        arm(i);
    }
    ESP_ERROR_CHECK(esp_sleep_enable_gpio_wakeup());
}

int input_raw_count(void) { return raw_count; }
bool input_key_down(void) { return gpio_get_level(PIN_TALK_KEY) == 0; }
