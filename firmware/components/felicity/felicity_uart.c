/* Transport série du composant felicity : boucle de lecture dans le boîtier (ESP-IDF). */
#include <string.h>

#include "driver/uart.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

#include "felicity.h"

static const char *TAG = "felicity";

#define POLL_PERIOD_MS 2000
#define STALE_AFTER_US (10 * 1000 * 1000)
#define REPLY_TIMEOUT_MS 300

static felicity_port_t s_port;
static felicity_profile_t s_profile;
static SemaphoreHandle_t s_lock;
static rules_energy_t s_latest;
static int64_t s_latest_us;

static int read_regs(uint8_t function, uint16_t address, uint16_t count, uint16_t *out)
{
    uint8_t req[8];
    uint8_t resp[3 + 2 * 2 + 2];
    size_t expected = 3 + 2 * count + 2;
    if (count > 2) {
        return -1;
    }
    modbus_build_read(s_profile.slave, function, address, count, req);
    uart_flush_input(s_port.uart_num);
    uart_write_bytes(s_port.uart_num, req, sizeof(req));
    uart_wait_tx_done(s_port.uart_num, pdMS_TO_TICKS(100));
    int got = uart_read_bytes(s_port.uart_num, resp, expected, pdMS_TO_TICKS(REPLY_TIMEOUT_MS));
    if (got <= 0) {
        return -1;
    }
    return modbus_parse_read(resp, (size_t)got, s_profile.slave, function, out, count);
}

static void poll_task(void *arg)
{
    (void)arg;
    uint16_t raw[FELICITY_MAX_REGS];
    uint16_t raw2[FELICITY_MAX_REGS];
    for (;;) {
        bool ok = true;
        memset(raw, 0, sizeof(raw));
        memset(raw2, 0, sizeof(raw2));
        for (size_t i = 0; i < s_profile.n_regs; i++) {
            const felicity_reg_t *r = &s_profile.regs[i];
            uint16_t words[2] = {0, 0};
            uint16_t n = felicity_reg_words(r->type);
            if (read_regs(r->function, r->address, n, words) != n) {
                ok = false;
                ESP_LOGW(TAG, "lecture du registre %u (fonction %u) en échec", r->address, r->function);
                break;
            }
            raw[i] = words[0];
            raw2[i] = words[1];
            vTaskDelay(pdMS_TO_TICKS(20)); /* silence entre deux trames */
        }
        if (ok) {
            rules_energy_t e;
            felicity_decode(&s_profile, raw, raw2, &e);
            xSemaphoreTake(s_lock, portMAX_DELAY);
            s_latest = e;
            s_latest_us = esp_timer_get_time();
            xSemaphoreGive(s_lock);
        }
        vTaskDelay(pdMS_TO_TICKS(POLL_PERIOD_MS));
    }
}

esp_err_t felicity_start(const felicity_port_t *port, const felicity_profile_t *profile)
{
    s_port = *port;
    s_profile = *profile;
    s_lock = xSemaphoreCreateMutex();
    if (s_lock == NULL) {
        return ESP_ERR_NO_MEM;
    }
    uart_config_t cfg = {
        .baud_rate = (int)s_profile.baud,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };
    ESP_ERROR_CHECK(uart_driver_install(s_port.uart_num, 256, 0, 0, NULL, 0));
    ESP_ERROR_CHECK(uart_param_config(s_port.uart_num, &cfg));
    ESP_ERROR_CHECK(uart_set_pin(s_port.uart_num, s_port.tx_pin, s_port.rx_pin,
                                 s_port.de_pin >= 0 ? s_port.de_pin : UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE));
    if (s_port.de_pin >= 0) {
        ESP_ERROR_CHECK(uart_set_mode(s_port.uart_num, UART_MODE_RS485_HALF_DUPLEX));
    }
    ESP_LOGI(TAG, "profil %s, %lu bauds, esclave %u", s_profile.name, (unsigned long)s_profile.baud,
             s_profile.slave);
    return xTaskCreate(poll_task, "felicity", 4096, NULL, 5, NULL) == pdPASS ? ESP_OK : ESP_FAIL;
}

void felicity_latest(rules_energy_t *out)
{
    xSemaphoreTake(s_lock, portMAX_DELAY);
    *out = s_latest;
    if (s_latest_us == 0 || esp_timer_get_time() - s_latest_us > STALE_AFTER_US) {
        out->valid = false;
    }
    xSemaphoreGive(s_lock);
}
