/* Tests du moteur de règles sur ordinateur : `make -C firmware/test/host` */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "rules.h"

static int failures = 0;
#define CHECK(cond)                                                                                                    \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            printf("ÉCHEC %s:%d : %s\n", __FILE__, __LINE__, #cond);                                                   \
            failures++;                                                                                                \
        }                                                                                                              \
    } while (0)

enum { FRIGO = 1, TV = 2, CHAUFFE_EAU = 3, CLIM = 4 };

static void house(rules_device_t d[4])
{
    memset(d, 0, sizeof(rules_device_t) * 4);
    d[0] = (rules_device_t){.id = FRIGO, .priority = PRIO_ESSENTIEL, .is_on = true};
    d[1] = (rules_device_t){.id = TV, .priority = PRIO_CONFORT, .is_on = true};
    d[2] = (rules_device_t){.id = CHAUFFE_EAU, .priority = PRIO_GROS, .is_on = true, .surplus_load = true};
    d[3] = (rules_device_t){.id = CLIM, .priority = PRIO_CLIM, .is_on = true};
}

static rules_energy_t energy(bool grid, uint8_t soc)
{
    return (rules_energy_t){.valid = true, .grid_present = grid, .soc = soc, .pv_w = 0, .load_w = 800};
}

static bool has(const rules_action_t *a, size_t n, uint16_t id, rules_action_kind_t k)
{
    for (size_t i = 0; i < n; i++) {
        if (a[i].device_id == id && a[i].kind == k) {
            return true;
        }
    }
    return false;
}

static void test_coupure_coupe_la_clim_seulement(void)
{
    rules_engine_t eng;
    rules_config_t cfg = rules_default_config();
    rules_init(&eng, &cfg);
    rules_device_t d[4];
    house(d);
    rules_action_t a[8];
    rules_energy_t e = energy(false, 80);
    size_t n = rules_evaluate(&eng, &e, 1000, d, 4, a, 8);
    CHECK(n == 1);
    CHECK(has(a, n, CLIM, ACTION_OFF));
    CHECK(a[0].reason == REASON_GRID_LOST);
    CHECK(d[3].shed_by_rule && !d[3].is_on);
    /* Deuxième passage : plus rien à faire */
    CHECK(rules_evaluate(&eng, &e, 2000, d, 4, a, 8) == 0);
}

static void test_paliers_de_soc(void)
{
    rules_engine_t eng;
    rules_config_t cfg = rules_default_config();
    rules_init(&eng, &cfg);
    rules_device_t d[4];
    house(d);
    rules_action_t a[8];
    rules_energy_t e = energy(false, 59);
    size_t n = rules_evaluate(&eng, &e, 1000, d, 4, a, 8);
    CHECK(has(a, n, CHAUFFE_EAU, ACTION_OFF));
    CHECK(has(a, n, CLIM, ACTION_OFF));
    CHECK(!has(a, n, TV, ACTION_OFF));
    e.soc = 29;
    n = rules_evaluate(&eng, &e, 2000, d, 4, a, 8);
    CHECK(n == 1 && has(a, n, TV, ACTION_OFF));
    e.soc = 5;
    n = rules_evaluate(&eng, &e, 3000, d, 4, a, 8);
    CHECK(n == 0); /* le frigo n'est jamais coupé */
    CHECK(d[0].is_on);
}

static void test_hysteresis(void)
{
    rules_engine_t eng;
    rules_config_t cfg = rules_default_config();
    rules_init(&eng, &cfg);
    rules_device_t d[4];
    house(d);
    rules_action_t a[8];
    rules_energy_t e = energy(false, 29);
    rules_evaluate(&eng, &e, 1000, d, 4, a, 8);
    CHECK(!d[1].is_on);
    e.soc = 35; /* au-dessus de 30 mais sous 30 + 10 : la TV reste coupée */
    CHECK(rules_evaluate(&eng, &e, 2000, d, 4, a, 8) == 0);
    e.soc = 40;
    size_t n = rules_evaluate(&eng, &e, 3000, d, 4, a, 8);
    CHECK(n == 1 && has(a, n, TV, ACTION_ON) && a[0].reason == REASON_SOC_RECOVERED);
}

static void test_retour_reseau_progressif(void)
{
    rules_engine_t eng;
    rules_config_t cfg = rules_default_config();
    rules_init(&eng, &cfg);
    rules_device_t d[4];
    house(d);
    rules_action_t a[8];
    rules_energy_t e = energy(false, 20);
    rules_evaluate(&eng, &e, 1000, d, 4, a, 8); /* TV, chauffe-eau, clim coupés */
    e = energy(true, 20);
    size_t n = rules_evaluate(&eng, &e, 5000, d, 4, a, 8);
    CHECK(n == 1 && has(a, n, TV, ACTION_ON)); /* priorité 2 d'abord */
    CHECK(rules_evaluate(&eng, &e, 20000, d, 4, a, 8) == 0); /* attendre 30 s */
    n = rules_evaluate(&eng, &e, 35000, d, 4, a, 8);
    CHECK(n == 1 && has(a, n, CHAUFFE_EAU, ACTION_ON));
    n = rules_evaluate(&eng, &e, 65000, d, 4, a, 8);
    CHECK(n == 1 && has(a, n, CLIM, ACTION_ON));
    CHECK(rules_evaluate(&eng, &e, 95000, d, 4, a, 8) == 0);
}

static void test_commande_manuelle_respectee(void)
{
    rules_engine_t eng;
    rules_config_t cfg = rules_default_config();
    rules_init(&eng, &cfg);
    rules_device_t d[4];
    house(d);
    d[3].manual_until_ms = 600000; /* le client a forcé la clim pour 10 min */
    rules_action_t a[8];
    rules_energy_t e = energy(false, 80);
    CHECK(rules_evaluate(&eng, &e, 1000, d, 4, a, 8) == 0);
    size_t n = rules_evaluate(&eng, &e, 600001, d, 4, a, 8);
    CHECK(n == 1 && has(a, n, CLIM, ACTION_OFF));
}

static void test_mesure_invalide_ne_fait_rien(void)
{
    rules_engine_t eng;
    rules_config_t cfg = rules_default_config();
    rules_init(&eng, &cfg);
    rules_device_t d[4];
    house(d);
    rules_action_t a[8];
    rules_energy_t e = energy(false, 10);
    e.valid = false;
    CHECK(rules_evaluate(&eng, &e, 1000, d, 4, a, 8) == 0);
}

static void test_surplus_solaire(void)
{
    rules_engine_t eng;
    rules_config_t cfg = rules_default_config();
    rules_init(&eng, &cfg);
    rules_device_t d[4];
    house(d);
    d[2].is_on = false; /* chauffe-eau éteint */
    rules_action_t a[8];
    rules_energy_t e = energy(true, 97);
    e.pv_w = 3000;
    e.load_w = 1000;
    size_t n = rules_evaluate(&eng, &e, 1000, d, 4, a, 8);
    CHECK(n == 1 && has(a, n, CHAUFFE_EAU, ACTION_ON) && a[0].reason == REASON_SURPLUS_ON);
    e.pv_w = 500; /* nuage : conso > production */
    n = rules_evaluate(&eng, &e, 2000, d, 4, a, 8);
    CHECK(n == 1 && has(a, n, CHAUFFE_EAU, ACTION_OFF));
}

static void test_place_limitee(void)
{
    rules_engine_t eng;
    rules_config_t cfg = rules_default_config();
    rules_init(&eng, &cfg);
    rules_device_t d[4];
    house(d);
    rules_action_t a[1];
    rules_energy_t e = energy(false, 10);
    CHECK(rules_evaluate(&eng, &e, 1000, d, 4, a, 1) == 1);
    CHECK(rules_evaluate(&eng, &e, 2000, d, 4, a, 1) == 1);
    CHECK(rules_evaluate(&eng, &e, 3000, d, 4, a, 1) == 1);
    CHECK(rules_evaluate(&eng, &e, 4000, d, 4, a, 1) == 0);
}

static void test_soc_par_tension(void)
{
    rules_config_t cfg = rules_default_config(); /* courbe LiFePO4 48 V */
    CHECK(rules_soc_from_voltage(&cfg, 0) == -1);         /* pas de mesure */
    CHECK(rules_soc_from_voltage(&cfg, 40000) == 0);      /* sous la courbe */
    CHECK(rules_soc_from_voltage(&cfg, 58000) == 100);    /* au-dessus */
    CHECK(rules_soc_from_voltage(&cfg, 51200) == 30);     /* sur un point */
    CHECK(rules_soc_from_voltage(&cfg, 51400) == 35);     /* entre 51,2 V (30 %) et 51,6 V (40 %) */
    /* Batterie plomb 12 V : 2 points seulement, entrée basse du boîtier. */
    rules_config_t plomb = cfg;
    plomb.n_vcurve = 2;
    plomb.vcurve[0] = (rules_vpoint_t){11800, 0};
    plomb.vcurve[1] = (rules_vpoint_t){12700, 100};
    CHECK(rules_soc_from_voltage(&plomb, 12250) == 50);
    /* Courbe mal formée : refusée. */
    plomb.vcurve[1] = (rules_vpoint_t){11000, 100};
    CHECK(rules_soc_from_voltage(&plomb, 12000) == -1);
    plomb.n_vcurve = 1;
    CHECK(rules_soc_from_voltage(&plomb, 12000) == -1);
}

static void test_source_du_soc(void)
{
    rules_config_t cfg = rules_default_config();
    rules_energy_t e = energy(false, 80);
    e.battery_mv = 51200; /* 30 % d'après la tension */
    CHECK(rules_effective_soc(&cfg, &e) == 80);           /* auto : le convertisseur d'abord */
    e.soc_unknown = true;
    CHECK(rules_effective_soc(&cfg, &e) == 30);           /* auto : repli sur la tension */
    cfg.soc_source = SOC_SOURCE_INVERTER;
    CHECK(rules_effective_soc(&cfg, &e) == -1);
    cfg.soc_source = SOC_SOURCE_VOLTAGE;
    e.soc_unknown = false;
    CHECK(rules_effective_soc(&cfg, &e) == 30);           /* tension imposée */
}

static void test_coupure_selon_la_tension(void)
{
    rules_engine_t eng;
    rules_config_t cfg = rules_default_config();
    cfg.soc_source = SOC_SOURCE_VOLTAGE;
    rules_init(&eng, &cfg);
    rules_device_t d[4];
    house(d);
    rules_action_t a[8];
    rules_energy_t e = energy(false, 99); /* le SOC du convertisseur est ignoré */
    e.battery_mv = 51400;                 /* 35 % : sous le seuil des gros consommateurs (60 %) */
    size_t n = rules_evaluate(&eng, &e, 1000, d, 4, a, 8);
    CHECK(has(a, n, CLIM, ACTION_OFF) && has(a, n, CHAUFFE_EAU, ACTION_OFF));
    CHECK(!has(a, n, TV, ACTION_OFF) && !has(a, n, FRIGO, ACTION_OFF));
    e.battery_mv = 50000; /* ~18 % : la TV part aussi */
    n = rules_evaluate(&eng, &e, 2000, d, 4, a, 8);
    CHECK(n == 1 && has(a, n, TV, ACTION_OFF));
}

static void test_sans_pourcentage(void)
{
    /* Ni SOC ni tension : seule la clim (coupée dès la coupure) est coupée, rien n'est deviné. */
    rules_engine_t eng;
    rules_config_t cfg = rules_default_config();
    rules_init(&eng, &cfg);
    rules_device_t d[4];
    house(d);
    rules_action_t a[8];
    rules_energy_t e = energy(false, 5);
    e.soc_unknown = true;
    size_t n = rules_evaluate(&eng, &e, 1000, d, 4, a, 8);
    CHECK(n == 1 && has(a, n, CLIM, ACTION_OFF));
}

int main(void)
{
    test_soc_par_tension();
    test_source_du_soc();
    test_coupure_selon_la_tension();
    test_sans_pourcentage();
    test_coupure_coupe_la_clim_seulement();
    test_paliers_de_soc();
    test_hysteresis();
    test_retour_reseau_progressif();
    test_commande_manuelle_respectee();
    test_mesure_invalide_ne_fait_rien();
    test_surplus_solaire();
    test_place_limitee();
    if (failures) {
        printf("%d vérification(s) en échec\n", failures);
        return EXIT_FAILURE;
    }
    printf("Tous les tests du moteur de règles passent.\n");
    return EXIT_SUCCESS;
}
