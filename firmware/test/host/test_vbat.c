/* Tests du calcul de la tension batterie sur ordinateur. */
#include <stdio.h>
#include <stdlib.h>

#include "vbat_calc.h"

static int failures = 0;
#define CHECK(cond)                                                                                                    \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            printf("ÉCHEC %s:%d : %s\n", __FILE__, __LINE__, #cond);                                                   \
            failures++;                                                                                                \
        }                                                                                                              \
    } while (0)

static int near(uint32_t a, uint32_t b, uint32_t tol)
{
    return (a > b ? a - b : b - a) <= tol;
}

static void test_conversion(void)
{
    /* 52,000 V sur la borne → 2,33429 V sur la broche → 18 674 pas de 125 µV */
    CHECK(near(vbat_ads1115_to_raw_mv(18674), 52000, 3));
    /* 12,000 V → 0,53868 V → 4 309 pas */
    CHECK(near(vbat_ads1115_to_raw_mv(4309), 12000, 3));
    /* un pas vaut moins de 3 mV de batterie */
    CHECK(vbat_ads1115_to_raw_mv(18675) - vbat_ads1115_to_raw_mv(18674) <= 3);
    /* pleine échelle de l'ADC : pas de dépassement de calcul */
    CHECK(near(vbat_ads1115_to_raw_mv(32767), 91243, 5));
    /* inversion ou bruit autour de zéro : jamais négatif */
    CHECK(vbat_ads1115_to_raw_mv(0) == 0);
    CHECK(vbat_ads1115_to_raw_mv(-200) == 0);
    CHECK(vbat_pin_uv_to_raw_mv(-5) == 0);
    /* ADC interne : 2 334 mV sur la broche */
    CHECK(near(vbat_pin_uv_to_raw_mv(2334000), 51994, 2));
}

static void test_plage_valide(void)
{
    vbat_cal_t cal = vbat_cal_default();
    CHECK(vbat_apply_cal(52000, &cal) == 52000);
    CHECK(vbat_apply_cal(10000, &cal) == 10000);
    CHECK(vbat_apply_cal(0, &cal) == 0);
    CHECK(vbat_apply_cal(4999, &cal) == 0);  /* boîtier sur USB, pas de batterie */
    CHECK(vbat_apply_cal(70001, &cal) == 0); /* aberrant */
}

static void test_etalonnage(void)
{
    vbat_cal_t cal = vbat_cal_default();
    /* Le boîtier lit 51,80 V, le multimètre 52,00 V. */
    CHECK(vbat_cal_from_reference(51800, 52000, &cal));
    CHECK(near(vbat_apply_cal(51800, &cal), 52000, 1));
    CHECK(near(vbat_apply_cal(25900, &cal), 26000, 1));
    /* Une référence à plus de 5 % de la mesure est une erreur de saisie : refusée, étalonnage inchangé. */
    vbat_cal_t before = cal;
    CHECK(!vbat_cal_from_reference(52000, 60000, &cal));
    CHECK(!vbat_cal_from_reference(52000, 0, &cal));
    CHECK(!vbat_cal_from_reference(0, 52000, &cal));
    CHECK(cal.gain_ppm == before.gain_ppm && cal.offset_mv == before.offset_mv);
}

static void test_filtre(void)
{
    vbat_filter_t f;
    vbat_filter_reset(&f);
    /* La première mesure est donnée tout de suite. */
    CHECK(vbat_filter_push(&f, 52000) == 52000);
    for (int i = 0; i < 10; i++) {
        CHECK(vbat_filter_push(&f, 52000) == 52000);
    }
    /* Un parasite isolé ne passe pas. */
    CHECK(vbat_filter_push(&f, 60000) == 52000);
    CHECK(vbat_filter_push(&f, 52000) == 52000);
    /* Une vraie baisse (gros appareil qui démarre) est suivie en quelques dizaines de secondes. */
    uint32_t v = 0;
    for (int i = 0; i < 8; i++) {
        v = vbat_filter_push(&f, 50000);
    }
    CHECK(v < 51500 && v > 50000);
    for (int i = 0; i < 60; i++) {
        v = vbat_filter_push(&f, 50000);
    }
    CHECK(near(v, 50000, 2));
    /* Perte de mesure : remise à zéro, puis reprise immédiate. */
    CHECK(vbat_filter_push(&f, 0) == 0);
    CHECK(vbat_filter_push(&f, 48000) == 48000);
}

int main(void)
{
    test_conversion();
    test_plage_valide();
    test_etalonnage();
    test_filtre();
    if (failures) {
        printf("%d vérification(s) en échec\n", failures);
        return EXIT_FAILURE;
    }
    printf("Tous les tests de tension batterie passent.\n");
    return EXIT_SUCCESS;
}
