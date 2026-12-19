/*
 * TES-HOME Hub : lit le convertisseur Felicity, applique les règles en local et pilote les appareils.
 * Fonctionne sans internet ; la liaison au cloud TES-HOME viendra dans un composant séparé.
 */
#include <stdio.h>
#include <string.h>

#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"

#include "felicity.h"
#include "rules.h"
#include "secteur.h"
#include "vbat.h"
#include "zigbee_gw.h"

static const char *TAG = "hub";

/* Profil provisoire : les adresses des registres restent à relever dans la documentation Modbus Felicity.
 * Tant qu'il est vide, la mesure reste invalide et le moteur de règles ne touche à rien. */
static felicity_profile_t profile_from_config(void)
{
    felicity_profile_t p;
    memset(&p, 0, sizeof(p));
    snprintf(p.name, sizeof(p.name), "%s", "a-relever");
    p.baud = CONFIG_TESHOME_FEL_BAUD;
    p.slave = CONFIG_TESHOME_FEL_SLAVE;
    p.grid_min_v = 170.0f;
    p.n_regs = 0;
    return p;
}

/* Appareils de démonstration pour le banc d'essai ; ensuite ils viendront de l'app. */
static rules_device_t s_devices[] = {
    {.id = 1, .priority = PRIO_ESSENTIEL, .is_on = true},
    {.id = 2, .priority = PRIO_CONFORT, .is_on = true},
    {.id = 3, .priority = PRIO_GROS, .is_on = true, .surplus_load = true},
    {.id = 4, .priority = PRIO_CLIM, .is_on = true},
};

void app_main(void)
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        err = nvs_flash_init();
    }
    ESP_ERROR_CHECK(err);

    felicity_port_t port = {
        .uart_num = CONFIG_TESHOME_FEL_UART,
        .tx_pin = CONFIG_TESHOME_FEL_TX,
        .rx_pin = CONFIG_TESHOME_FEL_RX,
        .de_pin = CONFIG_TESHOME_FEL_DE,
    };
    felicity_profile_t profile = profile_from_config();
    ESP_ERROR_CHECK(felicity_start(&port, &profile));
    ESP_ERROR_CHECK(zigbee_gw_start());
    /* Tension de la batterie mesurée sur la borne d'alimentation. Sans ADC, vbat_latest_mv() reste à 0. */
    ESP_ERROR_CHECK_WITHOUT_ABORT(vbat_start(NULL));
    /* Présence du secteur lue sur l'entrée J8 du boîtier, et voyant SECTEUR de la façade. */
    ESP_ERROR_CHECK_WITHOUT_ABORT(secteur_start(NULL));

    rules_engine_t engine;
    rules_config_t cfg = rules_default_config();
    rules_init(&engine, &cfg);
    const size_t n_devices = sizeof(s_devices) / sizeof(s_devices[0]);

    for (;;) {
        rules_energy_t e;
        felicity_latest(&e);
        /* Tant que l'entrée J8 n'est pas câblée, le voyant SECTEUR suit ce que dit le convertisseur. */
        if (e.valid) {
            secteur_set_from_converter(e.grid_present);
        }
        /* Tension de la batterie : sert au pourcentage quand le convertisseur ne le donne pas
         * (ou si la maison a choisi « tension »). 0 = pas de mesure. */
        e.battery_mv = vbat_latest_mv();
        /* Présence du secteur : secteur_state() combine l'entrée J8 (prioritaire si câblée) et le convertisseur.
         * Si le convertisseur ne répond plus mais que J8 et la tension sont là, les règles continuent :
         * pourcentage d'après la tension, et pas de chiffres solaires périmés pour la règle surplus. */
        secteur_state_t sect = secteur_state();
        if (sect != SECTEUR_INCONNU) {
            if (!e.valid) {
                e.soc_unknown = true;
                e.pv_w = 0;
                e.load_w = 0;
            }
            e.grid_present = (sect == SECTEUR_PRESENT);
            e.valid = true;
        }
        rules_action_t actions[8];
        uint32_t now_ms = (uint32_t)(esp_timer_get_time() / 1000);
        size_t n = rules_evaluate(&engine, &e, now_ms, s_devices, n_devices, actions, 8);
        for (size_t i = 0; i < n; i++) {
            bool on = actions[i].kind == ACTION_ON;
            if (zigbee_gw_set_onoff(actions[i].device_id, on) != ESP_OK) {
                /* La commande a échoué : on remet l'état réel pour que la règle réessaie. */
                for (size_t j = 0; j < n_devices; j++) {
                    if (s_devices[j].id == actions[i].device_id) {
                        s_devices[j].is_on = !on;
                        if (on && (actions[i].reason == REASON_GRID_BACK || actions[i].reason == REASON_SOC_RECOVERED)) {
                            s_devices[j].shed_by_rule = true;
                        }
                    }
                }
            }
            ESP_LOGI(TAG, "règle : appareil %u %s (raison %d)", actions[i].device_id, on ? "ON" : "OFF",
                     actions[i].reason);
        }
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
