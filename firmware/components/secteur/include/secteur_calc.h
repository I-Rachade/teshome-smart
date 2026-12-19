/*
 * Présence du secteur public : logique de détection.
 *
 * Code C pur, sans dépendance à l'ESP-IDF, testé sur ordinateur (firmware/test/host/test_secteur.c).
 * Matériel (schéma rév. 0.3, feuille 6) : la phase et le neutre du réseau arrivent sur J8 ; un optocoupleur
 * LTV-814S tire l'entrée SECTEUR_IN à 0 à chaque alternance, donc cent fois par seconde, tant que le secteur
 * est là. R41 et C34 lissent ces impulsions : l'entrée peut aussi rester à 0 en continu. Dans les deux cas,
 * « entrée vue à 0 récemment » veut dire « secteur présent ».
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define SECTEUR_TICK_MS 2          /* période de lecture de l'entrée : 5 lectures par alternance à 50 Hz */
#define SECTEUR_COUPURE_MS 40      /* entrée jamais à 0 depuis 40 ms (deux périodes) : coupure */
#define SECTEUR_RETOUR_MS 300      /* entrée active sans trou depuis 300 ms : secteur revenu */
#define SECTEUR_CONV_MAX_AGE_MS 30000 /* au-delà, l'état donné par le convertisseur est périmé */

typedef enum {
    SECTEUR_INCONNU = 0, /* ni entrée secteur câblée, ni convertisseur qui répond */
    SECTEUR_PRESENT = 1,
    SECTEUR_COUPE = 2,
} secteur_state_t;

typedef struct {
    bool active;              /* entrée vue à 0 depuis moins de SECTEUR_COUPURE_MS */
    bool present;             /* état validé */
    bool seen;                /* le secteur a été validé au moins une fois */
    uint32_t last_low_ms;
    uint32_t active_since_ms;
    uint32_t changed_ms;      /* date du dernier changement de `present` */
} secteur_det_t;

void secteur_det_init(secteur_det_t *d);

/* À appeler toutes les SECTEUR_TICK_MS. low = entrée lue à 0 (optocoupleur passant). now_ms peut reboucler.
 * Renvoie true si `present` vient de changer. */
bool secteur_det_tick(secteur_det_t *d, bool low, uint32_t now_ms);

/* État final. L'entrée du boîtier fait foi dès qu'elle est câblée (le secteur y a été vu au moins une fois,
 * même avant un redémarrage). Sinon on prend ce que dit le convertisseur, s'il a répondu récemment. */
secteur_state_t secteur_combine(bool input_wired, bool input_present, secteur_state_t converter,
                                uint32_t converter_age_ms);

/* Voyant SECTEUR : vert = présent, rouge = coupure, éteint = inconnu. */
void secteur_led(secteur_state_t s, bool *green_on, bool *red_on);

#ifdef __cplusplus
}
#endif
