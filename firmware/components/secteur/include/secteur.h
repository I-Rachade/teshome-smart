/*
 * Présence du secteur public (réseau électrique), lue dans le boîtier, et voyant SECTEUR de la façade.
 *
 * L'entrée J8 du boîtier reçoit la phase et le neutre du réseau, pris avant le convertisseur. Une lecture
 * toutes les 2 ms dit si le secteur est là ; la coupure est connue 40 ms après la dernière alternance, sans
 * attendre la réponse du convertisseur. Si J8 n'est pas câblé, on se rabat sur l'état donné par le
 * convertisseur (secteur_set_from_converter).
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "esp_err.h"

#include "secteur_calc.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    int in_gpio;        /* SECTEUR_IN : 0 quand l'optocoupleur conduit */
    int led_green_gpio; /* voyant vert, allumé à 0 (LED à anode commune) ; -1 pour aucun */
    int led_red_gpio;   /* voyant rouge, allumé à 0 ; -1 pour aucun */
} secteur_config_t;

/* Brochage du schéma rév. 0.3 : SECTEUR_IN sur IO36, voyant vert sur IO42, rouge sur IO35. */
#define SECTEUR_CONFIG_DEFAULT()                                                                                       \
    {                                                                                                                  \
        .in_gpio = 36, .led_green_gpio = 42, .led_red_gpio = 35,                                                       \
    }

/* Démarre la lecture et le voyant. cfg = NULL utilise SECTEUR_CONFIG_DEFAULT(). nvs_flash_init() doit avoir
 * été appelé. */
esp_err_t secteur_start(const secteur_config_t *cfg);

/* État du secteur. Utilisable depuis n'importe quelle tâche. */
secteur_state_t secteur_state(void);

/* Millisecondes écoulées depuis le dernier changement d'état. */
uint32_t secteur_state_age_ms(void);

/* true si l'entrée J8 est considérée comme câblée : le secteur y a été vu au moins une fois. Ce fait est
 * gardé en mémoire (NVS), pour qu'un redémarrage pendant une coupure annonce bien « coupure ». */
bool secteur_input_wired(void);

/* Oublie que l'entrée J8 a été câblée (boîtier déplacé vers une installation sans cette entrée). */
esp_err_t secteur_forget_input(void);

/* À appeler par la lecture du convertisseur à chaque mesure valide : ce qu'il dit du réseau. Sert seulement
 * tant que l'entrée J8 n'est pas câblée. */
void secteur_set_from_converter(bool grid_present);

#ifdef __cplusplus
}
#endif
