/* Tests de la trame Modbus et du décodage Felicity sur ordinateur. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "felicity.h"

static int failures = 0;
#define CHECK(cond)                                                                                                    \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            printf("ÉCHEC %s:%d : %s\n", __FILE__, __LINE__, #cond);                                                   \
            failures++;                                                                                                \
        }                                                                                                              \
    } while (0)

static void test_trame_lecture(void)
{
    /* Exemple classique : esclave 1, fonction 3, adresse 0, 10 registres -> CRC C5CD (envoyé CD C5) */
    uint8_t f[8];
    CHECK(modbus_build_read(1, 3, 0, 10, f) == 8);
    const uint8_t expected[8] = {0x01, 0x03, 0x00, 0x00, 0x00, 0x0A, 0xC5, 0xCD};
    CHECK(memcmp(f, expected, 8) == 0);
}

static void make_reply(uint8_t slave, uint8_t fn, const uint16_t *regs, size_t n, uint8_t *out, size_t *len)
{
    out[0] = slave;
    out[1] = fn;
    out[2] = (uint8_t)(2 * n);
    for (size_t i = 0; i < n; i++) {
        out[3 + 2 * i] = (uint8_t)(regs[i] >> 8);
        out[4 + 2 * i] = (uint8_t)(regs[i] & 0xFF);
    }
    size_t l = 3 + 2 * n;
    uint16_t crc = modbus_crc16(out, l);
    out[l] = (uint8_t)(crc & 0xFF);
    out[l + 1] = (uint8_t)(crc >> 8);
    *len = l + 2;
}

static void test_reponse(void)
{
    uint8_t buf[32];
    size_t len;
    uint16_t in[2] = {0x1234, 0xFFFE}, outr[2];
    make_reply(1, 4, in, 2, buf, &len);
    CHECK(modbus_parse_read(buf, len, 1, 4, outr, 2) == 2);
    CHECK(outr[0] == 0x1234 && outr[1] == 0xFFFE);
    CHECK(modbus_parse_read(buf, len, 2, 4, outr, 2) == -1); /* mauvais esclave */
    CHECK(modbus_parse_read(buf, len, 1, 3, outr, 2) == -1); /* mauvaise fonction */
    buf[3] ^= 1;
    CHECK(modbus_parse_read(buf, len, 1, 4, outr, 2) == -1); /* CRC faux */
    /* Exception Modbus : 01 84 02 + CRC */
    uint8_t ex[5] = {1, 0x84, 2, 0, 0};
    uint16_t crc = modbus_crc16(ex, 3);
    ex[3] = (uint8_t)(crc & 0xFF);
    ex[4] = (uint8_t)(crc >> 8);
    CHECK(modbus_parse_read(ex, 5, 1, 4, outr, 2) == -2);
}

static void test_decodage(void)
{
    /* Profil d'essai : adresses inventées, seules les règles de conversion sont testées. */
    felicity_profile_t p = {.grid_min_v = 170.0f, .n_regs = 5};
    p.regs[0] = (felicity_reg_t){.field = FEL_FIELD_SOC, .type = FEL_U16, .scale = 1.0f};
    p.regs[1] = (felicity_reg_t){.field = FEL_FIELD_GRID_V, .type = FEL_U16, .scale = 0.1f};
    p.regs[2] = (felicity_reg_t){.field = FEL_FIELD_PV_W, .type = FEL_U16, .scale = 1.0f};
    p.regs[3] = (felicity_reg_t){.field = FEL_FIELD_PV_W, .type = FEL_U32, .scale = 1.0f};
    p.regs[4] = (felicity_reg_t){.field = FEL_FIELD_LOAD_W, .type = FEL_S16, .scale = 1.0f};
    uint16_t raw[5] = {87, 2301, 1200, 0, 0xFC18 /* -1000 */};
    uint16_t raw2[5] = {0, 0, 0, 800, 0};
    rules_energy_t e;
    felicity_decode(&p, raw, raw2, &e);
    CHECK(e.valid);
    CHECK(e.soc == 87 && !e.soc_unknown);
    CHECK(e.grid_present); /* 230,1 V */
    CHECK(e.pv_w == 2000);
    CHECK(e.load_w == -1000);
    raw[1] = 0; /* coupure */
    felicity_decode(&p, raw, raw2, &e);
    CHECK(!e.grid_present);
    p.n_regs = 1; /* pas d'état réseau : mesure inutilisable */
    felicity_decode(&p, raw, raw2, &e);
    CHECK(!e.valid);
}

int main(void)
{
    test_trame_lecture();
    test_reponse();
    test_decodage();
    if (failures) {
        printf("%d vérification(s) en échec\n", failures);
        return EXIT_FAILURE;
    }
    printf("Tous les tests Felicity passent.\n");
    return EXIT_SUCCESS;
}
