#include "secteur.h"

#include <stdatomic.h>

#include "driver/gpio.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs.h"

#define NVS_NS "secteur"
#define NVS_KEY_WIRED "cable"

static const char *TAG = "secteur";

static secteur_config_t s_cfg;
static secteur_det_t s_det;             /* touché seulement par la tâche esp_timer */
static esp_timer_handle_t s_timer;
static TaskHandle_t s_save_task;
static atomic_int s_state = SECTEUR_INCONNU;
static atomic_bool s_wired;
static atomic_int s_conv_state = SECTEUR_INCONNU;
static atomic_uint_least32_t s_conv_ms;
static atomic_uint_least32_t s_changed_ms;
static bool s_started;

static uint32_t now_ms(void)
{
    return (uint32_t)(esp_timer_get_time() / 1000);
}

static void led_apply(secteur_state_t s)
{
    bool green, red;
    secteur_led(s, &green, &red);
    if (s_cfg.led_green_gpio >= 0) {
        gpio_set_level(s_cfg.led_green_gpio, green ? 0 : 1);
    }
    if (s_cfg.led_red_gpio >= 0) {
        gpio_set_level(s_cfg.led_red_gpio, red ? 0 : 1);
    }
}

static const char *state_name(secteur_state_t s)
{
    return s == SECTEUR_PRESENT ? "présent" : s == SECTEUR_COUPE ? "coupé" : "inconnu";
}

static void tick(void *arg)
{
    (void)arg;
    uint32_t now = now_ms();
    bool low = gpio_get_level(s_cfg.in_gpio) == 0;
    secteur_det_tick(&s_det, low, now);
    if (s_det.seen && !atomic_load(&s_wired)) {
        atomic_store(&s_wired, true);
        if (s_save_task) {
            xTaskNotifyGive(s_save_task); /* écriture en mémoire hors de la tâche des minuteries */
        }
    }
    secteur_state_t conv = (secteur_state_t)atomic_load(&s_conv_state);
    secteur_state_t s = secteur_combine(atomic_load(&s_wired), s_det.present, conv, now - atomic_load(&s_conv_ms));
    if (s != (secteur_state_t)atomic_load(&s_state)) {
        atomic_store(&s_state, s);
        atomic_store(&s_changed_ms, now);
        led_apply(s);
        ESP_LOGI(TAG, "secteur %s", state_name(s));
    }
}

static void save_task(void *arg)
{
    (void)arg;
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        nvs_handle_t h;
        if (nvs_open(NVS_NS, NVS_READWRITE, &h) == ESP_OK) {
            nvs_set_u8(h, NVS_KEY_WIRED, atomic_load(&s_wired) ? 1 : 0);
            nvs_commit(h);
            nvs_close(h);
            ESP_LOGI(TAG, "entrée secteur %s", atomic_load(&s_wired) ? "câblée : elle fait foi" : "oubliée");
        }
    }
}

esp_err_t secteur_start(const secteur_config_t *cfg)
{
    if (s_started) {
        return ESP_ERR_INVALID_STATE;
    }
    secteur_config_t def = SECTEUR_CONFIG_DEFAULT();
    s_cfg = cfg ? *cfg : def;

    gpio_config_t in = {
        .pin_bit_mask = 1ULL << s_cfg.in_gpio,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE, /* R41 tire déjà l'entrée à 3,3 V */
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    esp_err_t err = gpio_config(&in);
    if (err != ESP_OK) {
        return err;
    }
    uint64_t leds = 0;
    if (s_cfg.led_green_gpio >= 0) {
        leds |= 1ULL << s_cfg.led_green_gpio;
    }
    if (s_cfg.led_red_gpio >= 0) {
        leds |= 1ULL << s_cfg.led_red_gpio;
    }
    if (leds) {
        gpio_config_t out = {
            .pin_bit_mask = leds,
            .mode = GPIO_MODE_OUTPUT,
            .pull_up_en = GPIO_PULLUP_DISABLE,
            .pull_down_en = GPIO_PULLDOWN_DISABLE,
            .intr_type = GPIO_INTR_DISABLE,
        };
        err = gpio_config(&out);
        if (err != ESP_OK) {
            return err;
        }
    }

    nvs_handle_t h;
    uint8_t wired = 0;
    if (nvs_open(NVS_NS, NVS_READONLY, &h) == ESP_OK) {
        nvs_get_u8(h, NVS_KEY_WIRED, &wired);
        nvs_close(h);
    }
    atomic_store(&s_wired, wired != 0);
    secteur_det_init(&s_det);
    atomic_store(&s_changed_ms, now_ms());
    /* Au démarrage : « coupé » si l'entrée est connue comme câblée (le secteur sera validé 300 ms plus tard
     * s'il est là), « inconnu » sinon. */
    secteur_state_t s = secteur_combine(wired != 0, false, SECTEUR_INCONNU, 0);
    atomic_store(&s_state, s);
    led_apply(s);

    if (xTaskCreate(save_task, "secteur_nvs", 3072, NULL, 2, &s_save_task) != pdPASS) {
        return ESP_ERR_NO_MEM;
    }
    const esp_timer_create_args_t args = {.callback = tick, .name = "secteur"};
    err = esp_timer_create(&args, &s_timer);
    if (err == ESP_OK) {
        err = esp_timer_start_periodic(s_timer, SECTEUR_TICK_MS * 1000);
    }
    if (err != ESP_OK) {
        return err;
    }
    s_started = true;
    ESP_LOGI(TAG, "entrée IO%d, %s", s_cfg.in_gpio, wired ? "déjà câblée" : "pas encore vue sous tension");
    return ESP_OK;
}

secteur_state_t secteur_state(void)
{
    return (secteur_state_t)atomic_load(&s_state);
}

uint32_t secteur_state_age_ms(void)
{
    return now_ms() - atomic_load(&s_changed_ms);
}

bool secteur_input_wired(void)
{
    return atomic_load(&s_wired);
}

esp_err_t secteur_forget_input(void)
{
    if (!s_started) {
        return ESP_ERR_INVALID_STATE;
    }
    /* Arrêt de la lecture le temps de remettre le détecteur à zéro, pour ne pas le modifier pendant un tick. */
    esp_timer_stop(s_timer);
    secteur_det_init(&s_det);
    atomic_store(&s_wired, false);
    xTaskNotifyGive(s_save_task);
    return esp_timer_start_periodic(s_timer, SECTEUR_TICK_MS * 1000);
}

void secteur_set_from_converter(bool grid_present)
{
    atomic_store(&s_conv_ms, now_ms());
    atomic_store(&s_conv_state, grid_present ? SECTEUR_PRESENT : SECTEUR_COUPE);
}
