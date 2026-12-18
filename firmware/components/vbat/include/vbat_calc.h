/*
 * Tension de la batterie : calculs.
 *
 * Code C pur, sans dépendance à l'ESP-IDF, testé sur ordinateur (firmware/test/host/test_vbat.c).
 * Matériel (schéma rév. 0.3, feuille 1) : pont R8 = 100 kΩ / R9 = 4,7 kΩ à 0,1 % pris sur la borne
 * d'entrée, lu par un ADS1115 en différentiel AIN0 − AIN1, gain ±4,096 V (125 µV par pas).
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define VBAT_R_TOP_OHM 100000    /* R8 */
#define VBAT_R_BOTTOM_OHM 4700   /* R9 */
#define VBAT_ADS_LSB_NV 125000   /* 125 µV par pas, en nanovolts */
#define VBAT_MIN_VALID_MV 5000   /* en dessous : pas de batterie branchée (boîtier sur USB) */
#define VBAT_MAX_VALID_MV 70000  /* au-dessus : mesure aberrante */
#define VBAT_CAL_UNITY_PPM 1000000
#define VBAT_CAL_MAX_DEV_PPM 50000 /* un étalonnage qui corrige de plus de 5 % est refusé */

/* Étalonnage : tension = brute × gain_ppm / 1 000 000 + offset_mv. */
typedef struct {
    int32_t gain_ppm;
    int32_t offset_mv;
} vbat_cal_t;

vbat_cal_t vbat_cal_default(void);

/* Tension sur la broche de mesure (µV) → tension batterie brute (mV), avant étalonnage. Jamais négative. */
uint32_t vbat_pin_uv_to_raw_mv(int32_t pin_uv);

/* Valeur lue dans le registre de conversion de l'ADS1115 → tension batterie brute (mV). */
uint32_t vbat_ads1115_to_raw_mv(int16_t raw);

/* Applique l'étalonnage. Renvoie 0 si la tension est hors de la plage valide. */
uint32_t vbat_apply_cal(uint32_t raw_mv, const vbat_cal_t *cal);

/* Étalonnage en un point : raw_mv est la mesure brute, reference_mv la tension lue au multimètre.
 * Renvoie false, sans modifier out, si la référence est hors plage ou s'écarte de plus de 5 %. */
bool vbat_cal_from_reference(uint32_t raw_mv, uint32_t reference_mv, vbat_cal_t *out);

/* Lissage : médiane des 5 dernières mesures (écarte un parasite isolé), puis moyenne glissante
 * exponentielle de constante de temps 8 mesures (8 s à une mesure par seconde). */
typedef struct {
    uint32_t window[5];
    uint8_t count;
    uint8_t pos;
    uint32_t ema_x16; /* moyenne × 16, pour garder des fractions de millivolt */
    bool has_ema;
} vbat_filter_t;

void vbat_filter_reset(vbat_filter_t *f);

/* Ajoute une mesure brute et renvoie la valeur lissée. Une mesure à 0 (pas de mesure) remet le filtre
 * à zéro et renvoie 0. */
uint32_t vbat_filter_push(vbat_filter_t *f, uint32_t raw_mv);

#ifdef __cplusplus
}
#endif
