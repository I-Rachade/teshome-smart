/*
 * Lecture des convertisseurs Felicity en Modbus RTU (RS485 ou RS232).
 *
 * Chaque famille de modèles a un profil : la liste des registres à lire et comment les convertir
 * vers la mesure commune rules_energy_t. Les profils sont décrits en JSON dans firmware/profiles/
 * et chargés au démarrage ; ajouter un modèle ne demande pas de changer le firmware.
 *
 * Ce fichier ne dépend pas de l'ESP-IDF : la trame Modbus et le décodage se testent sur ordinateur.
 * Le transport série (UART) est dans felicity_uart.c, compilé seulement dans le boîtier.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "rules.h"

#ifdef __cplusplus
extern "C" {
#endif

#define FELICITY_MAX_REGS 16

/* Valeur commune à laquelle un registre contribue. */
typedef enum {
    FEL_FIELD_SOC = 1,        /* % */
    FEL_FIELD_GRID_V = 2,     /* tension réseau en V : réseau présent si >= grid_min_v */
    FEL_FIELD_GRID_FLAG = 3,  /* registre d'état : réseau présent si (valeur & grid_mask) != 0 */
    FEL_FIELD_PV_W = 4,       /* W, s'additionne si plusieurs entrées PV */
    FEL_FIELD_LOAD_W = 5,     /* W */
} felicity_field_t;

typedef enum { FEL_U16 = 1, FEL_S16 = 2, FEL_U32 = 3, FEL_S32 = 4 } felicity_type_t;

typedef struct {
    felicity_field_t field;
    uint8_t function;   /* 3 = holding registers, 4 = input registers */
    uint16_t address;
    felicity_type_t type;
    float scale;        /* valeur réelle = brute × scale */
    uint16_t grid_mask; /* pour FEL_FIELD_GRID_FLAG */
} felicity_reg_t;

typedef struct {
    char name[32];       /* ex. "t-rex-10k" */
    uint32_t baud;       /* 2400 pour T-REX 5K/10K d'après les sources publiques, à confirmer */
    uint8_t slave;       /* adresse Modbus, souvent 1 */
    float grid_min_v;    /* seuil de présence réseau pour FEL_FIELD_GRID_V */
    size_t n_regs;
    felicity_reg_t regs[FELICITY_MAX_REGS];
} felicity_profile_t;

/* --- Trame Modbus RTU (pur C) --- */

uint16_t modbus_crc16(const uint8_t *buf, size_t len);

/* Construit une requête « lecture de registres » (fonction 3 ou 4). Renvoie 8 (taille de la trame). */
size_t modbus_build_read(uint8_t slave, uint8_t function, uint16_t address, uint16_t count, uint8_t out[8]);

/* Vérifie une réponse et copie les registres lus. Renvoie le nombre de registres, ou -1 si la trame est
 * invalide (CRC, esclave, fonction, longueur) ou -2 si le convertisseur renvoie une exception Modbus. */
int modbus_parse_read(const uint8_t *frame, size_t len, uint8_t slave, uint8_t function, uint16_t *regs,
                      size_t max_regs);

/* --- Décodage (pur C) --- */

/* Nombre de registres de 16 bits occupés par un type. */
uint16_t felicity_reg_words(felicity_type_t type);

/* Convertit les mots lus pour chaque registre du profil (raw[i] = premier mot du registre i,
 * raw2[i] = second mot pour les types 32 bits) vers la mesure commune. */
void felicity_decode(const felicity_profile_t *p, const uint16_t *raw, const uint16_t *raw2, rules_energy_t *out);

/* --- Boîtier (ESP-IDF) --- */

#ifdef ESP_PLATFORM
#include "esp_err.h"
typedef struct {
    int uart_num;
    int tx_pin;
    int rx_pin;
    int de_pin; /* direction RS485 ; -1 pour RS232 */
} felicity_port_t;

esp_err_t felicity_start(const felicity_port_t *port, const felicity_profile_t *profile);
/* Dernière mesure ; valid = false si aucune lecture n'a réussi depuis 10 s. */
void felicity_latest(rules_energy_t *out);
#endif

#ifdef __cplusplus
}
#endif
