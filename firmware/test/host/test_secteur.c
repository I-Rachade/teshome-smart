/* Tests de la détection du secteur sur ordinateur. */
#include <stdio.h>
#include <stdlib.h>

#include "secteur_calc.h"

static int failures = 0;
#define CHECK(cond)                                                                                                    \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            printf("ÉCHEC %s:%d : %s\n", __FILE__, __LINE__, #cond);                                                   \
            failures++;                                                                                                \
        }                                                                                                              \
    } while (0)

/* Entrée à 100 impulsions par seconde : à 0 pendant `low_ms` au début de chaque alternance de 10 ms. */
static bool pulse(uint32_t t_ms, uint32_t low_ms)
{
    return (t_ms % 10) < low_ms;
}

/* Fait tourner le détecteur de t0 à t1 et renvoie le nombre de changements d'état. */
static int run(secteur_det_t *d, uint32_t t0, uint32_t t1, int mode, uint32_t low_ms)
{
    int changes = 0;
    for (uint32_t t = t0; t != t1; t += SECTEUR_TICK_MS) {
        bool low = mode == 0 ? false : mode == 1 ? true : pulse(t, low_ms);
        changes += secteur_det_tick(d, low, t) ? 1 : 0;
    }
    return changes;
}

static void test_jamais_branche(void)
{
    secteur_det_t d;
    secteur_det_init(&d);
    CHECK(run(&d, 0, 5000, 0, 0) == 0);
    CHECK(!d.present && !d.seen);
}

static void test_retour_et_coupure(void)
{
    secteur_det_t d;
    secteur_det_init(&d);
    /* impulsions de 4 ms : présent après 300 ms, pas avant */
    CHECK(run(&d, 0, 290, 2, 4) == 0);
    CHECK(!d.present);
    CHECK(run(&d, 290, 400, 2, 4) == 1);
    CHECK(d.present && d.seen);
    /* le secteur reste là : aucun changement pendant 10 s */
    CHECK(run(&d, 400, 10400, 2, 4) == 0);
    /* coupure à t = 10 400. La dernière lecture à 0 date de t = 10 392 : annonce 40 ms après elle, donc
     * 32 ms après la coupure réelle, et jamais plus de 50 ms. */
    CHECK(run(&d, 10400, 10430, 0, 0) == 0);
    CHECK(d.present);
    CHECK(run(&d, 10430, 10450, 0, 0) == 1);
    CHECK(!d.present && d.seen);
    CHECK(d.changed_ms >= 10430 && d.changed_ms <= 10450);
}

static void test_entree_lissee(void)
{
    /* R41 et C34 peuvent garder l'entrée à 0 en continu : même résultat */
    secteur_det_t d;
    secteur_det_init(&d);
    CHECK(run(&d, 0, 1000, 1, 0) == 1);
    CHECK(d.present);
    CHECK(run(&d, 1000, 1100, 0, 0) == 1);
    CHECK(!d.present);
}

static void test_parasite_et_microcoupure(void)
{
    secteur_det_t d;
    secteur_det_init(&d);
    /* un parasite isolé de 2 ms ne suffit pas à annoncer le secteur */
    CHECK(!secteur_det_tick(&d, true, 0));
    CHECK(run(&d, 2, 2000, 0, 0) == 0);
    CHECK(!d.present && !d.seen);
    /* secteur établi, puis une alternance manquante (10 ms) : pas de coupure annoncée */
    CHECK(run(&d, 2000, 3000, 2, 4) == 1);
    CHECK(run(&d, 3000, 3020, 0, 0) == 0);
    CHECK(run(&d, 3020, 4000, 2, 4) == 0);
    CHECK(d.present);
    /* après une vraie coupure, un retour de 100 ms seulement ne compte pas */
    CHECK(run(&d, 4000, 4200, 0, 0) == 1);
    CHECK(run(&d, 4200, 4300, 2, 4) == 0);
    CHECK(run(&d, 4300, 4500, 0, 0) == 0);
    CHECK(!d.present);
}

static void test_rebouclage_du_compteur(void)
{
    secteur_det_t d;
    secteur_det_init(&d);
    uint32_t t0 = 0xFFFFFF00u; /* le compteur de millisecondes reboucle pendant l'essai */
    CHECK(run(&d, t0, t0 + 1000, 2, 4) == 1);
    CHECK(d.present);
    CHECK(run(&d, t0 + 1000, t0 + 1100, 0, 0) == 1);
    CHECK(!d.present);
}

static void test_combinaison_et_voyant(void)
{
    /* entrée câblée : elle fait foi, quoi que dise le convertisseur */
    CHECK(secteur_combine(true, true, SECTEUR_COUPE, 0) == SECTEUR_PRESENT);
    CHECK(secteur_combine(true, false, SECTEUR_PRESENT, 0) == SECTEUR_COUPE);
    /* entrée non câblée : le convertisseur, s'il a répondu depuis moins de 30 s */
    CHECK(secteur_combine(false, false, SECTEUR_PRESENT, 1000) == SECTEUR_PRESENT);
    CHECK(secteur_combine(false, false, SECTEUR_COUPE, 30000) == SECTEUR_COUPE);
    CHECK(secteur_combine(false, false, SECTEUR_PRESENT, 30001) == SECTEUR_INCONNU);
    CHECK(secteur_combine(false, false, SECTEUR_INCONNU, 0) == SECTEUR_INCONNU);

    bool g, r;
    secteur_led(SECTEUR_PRESENT, &g, &r);
    CHECK(g && !r);
    secteur_led(SECTEUR_COUPE, &g, &r);
    CHECK(!g && r);
    secteur_led(SECTEUR_INCONNU, &g, &r);
    CHECK(!g && !r);
}

int main(void)
{
    test_jamais_branche();
    test_retour_et_coupure();
    test_entree_lissee();
    test_parasite_et_microcoupure();
    test_rebouclage_du_compteur();
    test_combinaison_et_voyant();
    if (failures) {
        printf("%d échec(s)\n", failures);
        return EXIT_FAILURE;
    }
    printf("secteur : tous les tests passent\n");
    return EXIT_SUCCESS;
}
