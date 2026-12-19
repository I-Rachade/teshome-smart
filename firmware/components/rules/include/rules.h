/*
 * Moteur de règles TES-HOME SMART.
 *
 * Code C pur, sans dépendance à l'ESP-IDF : il tourne dans le boîtier et se teste sur un ordinateur
 * (voir firmware/test/host). Le boîtier l'appelle toutes les secondes avec la dernière mesure du
 * convertisseur ; le moteur renvoie la liste des appareils à allumer ou éteindre.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Priorités des appareils (voir le cahier des charges, section Règles). */
typedef enum {
    PRIO_ESSENTIEL = 1, /* frigo, lumières, routeur : jamais coupé automatiquement */
    PRIO_CONFORT = 2,   /* ventilateurs, TV */
    PRIO_GROS = 3,      /* chauffe-eau, pompe, machine à laver */
    PRIO_CLIM = 4,      /* climatiseurs */
} rules_priority_t;

#define RULES_PRIO_MAX 4

/* Mesure commune à tous les modèles Felicity, produite par le composant felicity. */
typedef struct {
    bool valid;        /* false si la dernière lecture Modbus a échoué */
    bool grid_present; /* réseau présent */
    uint8_t soc;       /* batterie, 0 à 100 %, lu dans le convertisseur */
    bool soc_unknown;  /* le convertisseur ne donne pas le SOC (soc ne veut rien dire) */
    uint32_t battery_mv; /* tension de la batterie mesurée par le boîtier (entrée 10 à 60 V), 0 = pas de mesure */
    int32_t pv_w;      /* production solaire */
    int32_t load_w;    /* consommation de la maison */
} rules_energy_t;

/* D'où vient le pourcentage de batterie utilisé par les règles. */
typedef enum {
    SOC_SOURCE_AUTO = 0,     /* SOC du convertisseur ; tension de la batterie s'il ne le donne pas */
    SOC_SOURCE_INVERTER = 1, /* SOC du convertisseur seulement */
    SOC_SOURCE_VOLTAGE = 2,  /* tension de la batterie seulement, avec la courbe de la maison */
} rules_soc_source_t;

/* Un point de la courbe tension -> pourcentage (tension au repos, réglée pour chaque batterie). */
typedef struct {
    uint16_t mv;
    uint8_t soc;
} rules_vpoint_t;

#define RULES_VCURVE_MAX 12

typedef struct {
    uint16_t id;
    rules_priority_t priority;
    bool is_on;               /* état connu de l'appareil */
    bool shed_by_rule;        /* éteint par une règle, à rallumer quand c'est possible */
    bool surplus_load;        /* peut être allumé quand il y a du surplus solaire */
    bool on_by_surplus;       /* allumé par la règle surplus */
    uint32_t manual_until_ms; /* commande manuelle : le moteur n'y touche pas avant cette heure */
} rules_device_t;

typedef struct {
    /* Coupure sans réseau quand le SOC passe sous ce seuil, par priorité (index 1 à 4).
     * 0 = jamais coupé ; 101 = coupé dès la coupure du réseau. */
    uint8_t shed_soc[RULES_PRIO_MAX + 1];
    uint8_t hysteresis;          /* un appareil coupé revient au-dessus de seuil + hystérésis */
    uint32_t restore_stagger_ms; /* délai entre deux rallumages au retour du réseau */
    uint8_t surplus_soc;         /* SOC minimum pour la règle surplus */
    int32_t surplus_w;           /* surplus PV minimum (pv - conso) pour allumer une charge */
    rules_soc_source_t soc_source;
    uint8_t n_vcurve;                        /* nombre de points de la courbe, 2 au moins pour l'utiliser */
    rules_vpoint_t vcurve[RULES_VCURVE_MAX]; /* tensions et pourcentages croissants */
} rules_config_t;

typedef enum { ACTION_OFF = 0, ACTION_ON = 1 } rules_action_kind_t;

typedef enum {
    REASON_GRID_LOST = 1,   /* coupure du réseau */
    REASON_LOW_SOC = 2,     /* batterie sous le seuil */
    REASON_SOC_RECOVERED = 3,
    REASON_GRID_BACK = 4,   /* retour du réseau */
    REASON_SURPLUS_ON = 5,
    REASON_SURPLUS_OFF = 6,
} rules_reason_t;

typedef struct {
    uint16_t device_id;
    rules_action_kind_t kind;
    rules_reason_t reason;
} rules_action_t;

typedef struct {
    rules_config_t cfg;
    bool grid_was_present;
    uint32_t last_restore_ms;
    bool has_last_restore;
} rules_engine_t;

/* Règle standard TES-HOME : clim coupée dès la coupure, gros consommateurs sous 60 %,
 * confort sous 30 %, hystérésis 10 points, rallumage un appareil toutes les 30 s. */
rules_config_t rules_default_config(void);

void rules_init(rules_engine_t *eng, const rules_config_t *cfg);

/* Pourcentage de batterie d'après la tension (interpolation entre les points de la courbe, borné 0 à 100).
 * Renvoie -1 si la courbe est inutilisable ou la tension absente. */
int rules_soc_from_voltage(const rules_config_t *cfg, uint32_t mv);

/* Pourcentage utilisé par les règles selon cfg->soc_source ; -1 s'il n'est pas connu. */
int rules_effective_soc(const rules_config_t *cfg, const rules_energy_t *e);

/*
 * Évalue les règles. Met à jour l'état des appareils (is_on, shed_by_rule, on_by_surplus) comme si
 * les actions renvoyées avaient réussi ; le boîtier corrige is_on si une commande échoue.
 * Renvoie le nombre d'actions écrites dans out (au plus max_out).
 */
size_t rules_evaluate(rules_engine_t *eng, const rules_energy_t *energy, uint32_t now_ms,
                      rules_device_t *devices, size_t n_devices, rules_action_t *out, size_t max_out);

#ifdef __cplusplus
}
#endif
