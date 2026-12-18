/*
 * ÉTAPE SUIVANTE : brancher ici la pile Zigbee d'Espressif (composant espressif/esp-zigbee-lib) en mode
 * coordinateur avec l'ESP32-H2 en RCP, sur le modèle de l'exemple ESP-IDF « esp_zigbee_gateway ».
 * Puis traduire les commandes Tuya propres (cluster 0xEF00) avec une table par modèle d'appareil.
 *
 * En attendant, ces fonctions journalisent la commande : le moteur de règles et la lecture Felicity
 * peuvent être testés sur le kit sans appareil Zigbee.
 */
#include "zigbee_gw.h"

#include "esp_log.h"

static const char *TAG = "zigbee_gw";

esp_err_t zigbee_gw_start(void)
{
    ESP_LOGW(TAG, "pile Zigbee pas encore intégrée : commandes journalisées seulement");
    return ESP_OK;
}

esp_err_t zigbee_gw_permit_join(uint8_t seconds)
{
    ESP_LOGI(TAG, "appairage demandé pour %u s (pas encore intégré)", seconds);
    return ESP_ERR_NOT_SUPPORTED;
}

esp_err_t zigbee_gw_set_onoff(uint16_t device_id, bool on)
{
    ESP_LOGI(TAG, "appareil %u -> %s", device_id, on ? "allumé" : "éteint");
    return ESP_OK;
}
