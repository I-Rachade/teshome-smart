/*
 * Tension de la batterie : mesure dans le boîtier.
 *
 * Le boîtier est alimenté par la batterie (10 à 60 V) ; il mesure donc sa tension directement sur sa borne
 * d'entrée, même quand la liaison avec le convertisseur est coupée. Une tâche lit l'ADS1115 une fois par
 * seconde, avec l'ADC interne de l'ESP32-S3 (IO1, moins précis) en secours.
 */
#pragma once

#include <stdint.h>

#include "driver/i2c_master.h"
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    i2c_master_bus_handle_t i2c_bus; /* bus I2C déjà créé (partagé avec l'horloge), ou NULL pour le créer ici */
    int sda_pin;                     /* utilisés seulement si i2c_bus est NULL */
    int scl_pin;
    int adc_gpio;                    /* entrée de secours sur l'ADC interne, -1 pour aucune */
} vbat_config_t;

/* Brochage du schéma rév. 0.3 : I2C sur IO40/IO41, VIN_SENSE sur IO1. */
#define VBAT_CONFIG_DEFAULT()                                                                                          \
    {                                                                                                                  \
        .i2c_bus = NULL, .sda_pin = 40, .scl_pin = 41, .adc_gpio = 1,                                                  \
    }

typedef enum {
    VBAT_SOURCE_NONE = 0,    /* aucune mesure disponible */
    VBAT_SOURCE_ADS1115 = 1, /* ADC de précision */
    VBAT_SOURCE_ADC_INTERNE = 2,
} vbat_source_t;

/* Démarre la mesure. cfg = NULL utilise VBAT_CONFIG_DEFAULT(). Renvoie ESP_OK même si aucun ADC ne répond :
 * dans ce cas vbat_latest_mv() reste à 0. */
esp_err_t vbat_start(const vbat_config_t *cfg);

/* Tension batterie lissée, en millivolts. 0 = pas de mesure (pas de batterie branchée, ADC absent). */
uint32_t vbat_latest_mv(void);

/* D'où vient la dernière mesure. */
vbat_source_t vbat_source(void);

/* Étalonnage : reference_mv est la tension lue au même moment avec un multimètre sur les bornes du boîtier.
 * Enregistré en mémoire (NVS). ESP_ERR_INVALID_STATE s'il n'y a pas de mesure, ESP_ERR_INVALID_ARG si la
 * référence s'écarte de plus de 5 % de la mesure. */
esp_err_t vbat_calibrate(uint32_t reference_mv);

/* Revient à l'étalonnage d'origine. */
esp_err_t vbat_calibration_reset(void);

#ifdef __cplusplus
}
#endif
