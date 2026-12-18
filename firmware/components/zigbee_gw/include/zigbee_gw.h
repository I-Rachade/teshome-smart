/*
 * Passerelle Zigbee du boîtier : l'ESP32-S3 pilote la radio Zigbee de l'ESP32-H2 (coprocesseur).
 * Les appareils Tuya Zigbee s'appairent directement au boîtier, sans passerelle Tuya.
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

esp_err_t zigbee_gw_start(void);

/* Ouvre l'appairage pendant `seconds` secondes (bouton du boîtier ou app). */
esp_err_t zigbee_gw_permit_join(uint8_t seconds);

/* Allume ou éteint l'appareil `device_id` (identifiant interne TES-HOME, relié à son adresse Zigbee). */
esp_err_t zigbee_gw_set_onoff(uint16_t device_id, bool on);

#ifdef __cplusplus
}
#endif
