"""
Schéma électrique TES-HOME Hub, révision 0.3 (schéma de conception).

La carte routée de la version de bureau (hardware/kicad) correspond à la révision 0.1 du schéma
(commit f6e8584). La révision 0.3 ajoute la mesure précise de la tension batterie et sert de base à la
version rail DIN.

Style « étiquettes de réseau » : chaque broche porte le nom de son réseau (en bleu) ; deux broches qui
portent le même nom sont reliées, y compris d'une feuille à l'autre. Les composants passifs sont
listés sous chaque feuille avec les deux réseaux qu'ils relient.

Le script vérifie aussi que chaque réseau relie au moins deux points (contrôle simple, pas un ERC).

Usage : python3 -I hardware/scripts/schema.py
Sortie : hardware/schema/teshome-hub-rev0.3.pdf, une page SVG par feuille, et netlist.csv
"""
import collections
import csv
import html
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "schema"))
REV = "0.3"

# Réseaux qui peuvent n'avoir qu'un seul point (broches laissées libres volontairement).
SINGLE_OK = {"SPARE_IO2", "PG_3V3"}

Block = collections.namedtuple("Block", "ref value left right w")
Passive = collections.namedtuple("Passive", "ref value net_a net_b note")


def B(ref, value, left, right=(), w=210):
    return Block(ref, value, list(left), list(right), w)


def P(ref, value, a, b, note=""):
    return Passive(ref, value, a, b, note)


SHEETS = [
    {
        "name": "Alimentation 10–60 V DC → 5 V → 3,3 V, mesure de la tension batterie",
        "blocks": [
            B("J1", "Bornier débrochable 2 pts 3,5 mm|Entrée batterie 10–60 V", [], [("1 +", "VIN_RAW"), ("2 −", "GND")]),
            B("Q1", "P-MOSFET 100 V (Si7489DP)|Anti-inversion de polarité", [("D", "VIN_F")],
              [("S", "VIN"), ("G", "Q1_G")]),
            B("U1", "LM5164 (TI)|Abaisseur 6–100 V, 1 A → 5 V",
              [("VIN", "VIN"), ("EN/UVLO", "EN_5V"), ("RON", "RON_5V"), ("GND", "GND")],
              [("BST", "BST_5V"), ("SW", "SW_5V"), ("FB", "FB_5V")]),
            B("U2", "TPS62162 (TI)|Abaisseur 3–17 V, 1 A → 3,3 V",
              [("VIN", "+5V"), ("EN", "+5V"), ("GND", "GND")],
              [("SW", "SW_3V3"), ("VOS", "+3V3"), ("PG", "PG_3V3")]),
            B("U10", "ADS1115 (TI)|ADC 16 bits I2C, adresse 0x48",
              [("VDD", "+3V3"), ("GND", "GND"), ("ADDR", "GND"), ("SDA", "I2C_SDA"), ("SCL", "I2C_SCL")],
              [("AIN0", "VIN_SENSE"), ("AIN1", "GND"), ("AIN2", "GND"), ("AIN3", "GND")]),
            B("D9", "BAV199|Écrêtage à faible fuite de VIN_SENSE", [("A1", "GND"), ("K2", "+3V3")],
              [("K1 + A2", "VIN_SENSE")]),
        ],
        "passives": [
            P("F1", "PTC 0,5 A 72 V", "VIN_RAW", "VIN_F"),
            P("D1", "TVS bidirectionnelle SMBJ64CA", "VIN_F", "GND", "ne conduit pas si + et − sont inversés"),
            P("D2", "Zener 12 V BZT52C12", "VIN", "Q1_G", "cathode sur VIN : limite VGS"),
            P("R1", "100 kΩ", "Q1_G", "GND"),
            P("C1", "2× 2,2 µF 100 V X7R", "VIN", "GND", "au plus près de U1"),
            P("R2", "1 MΩ", "VIN", "EN_5V", "UVLO ≈ 9 V avec R3"),
            P("R3", "200 kΩ", "EN_5V", "GND"),
            P("R4", "41,2 kΩ 1 %", "VIN", "RON_5V", "≈ 300 kHz : R = 5 V × 2500 / 300 kHz (fiche TI)"),
            P("C2", "2,2 nF", "BST_5V", "SW_5V"),
            P("L1", "47 µH, 1,5 A", "SW_5V", "+5V_BUCK"),
            P("R5", "100 kΩ 1 %", "+5V_BUCK", "FB_5V", "VFB 1,2 V → 5,0 V"),
            P("R6", "31,6 kΩ 1 %", "FB_5V", "GND"),
            P("C3", "2× 22 µF 10 V", "+5V_BUCK", "GND"),
            P("D3", "Schottky PMEG6030", "+5V_BUCK", "+5V", "anode → cathode"),
            P("D4", "Schottky PMEG6030", "VBUS_USB", "+5V", "USB-C pour l'atelier"),
            P("C4", "10 µF", "+5V", "GND"),
            P("L2", "2,2 µH", "SW_3V3", "+3V3"),
            P("C5", "22 µF", "+3V3", "GND"),
            P("R7", "100 kΩ", "+3V3", "PG_3V3"),
            P("R8", "100 kΩ 0,1 % 25 ppm, 0805", "VIN_RAW", "VIN_SENSE", "prise sur la borne : 60 V → 2,69 V"),
            P("R9", "4,7 kΩ 0,1 % 25 ppm", "VIN_SENSE", "GND", "pied relié à AIN1 de U10"),
            P("C6", "100 nF", "VIN_SENSE", "GND"),
            P("C28", "100 nF", "+3V3", "GND", "découplage U10"),
        ],
        "notes": [
            "Le boîtier est alimenté par la batterie du convertisseur : il reste allumé pendant la coupure.",
            "R4 = 41,2 kΩ : 300 kHz, temps de conduction 137 ns à 60 V (minimum 50 ns, fiche TI éq. 11 et 12).",
            "Plage d'entrée : démarrage à 9 V (R2/R3), fonctionnement continu jusqu'à 64 V (tenue de D1) ; "
            "U1, Q1 et C1 tiennent 100 V.",
            "Inversion de + et − : Q1 reste bloqué et D1 (bidirectionnelle) ne conduit pas. Aucun courant ne "
            "circule, le boîtier reste éteint sans dégât jusqu'à −64 V.",
            "Mesure batterie : pont R8/R9 à 0,1 % pris directement sur la borne (avant F1 et Q1, donc sans leur "
            "chute de tension), lu par U10 en différentiel AIN0 − AIN1. Précision visée ±0,3 %, soit ±0,15 V à 52 V, "
            "avant l'étalonnage au multimètre. Rapport 22,277 ; 125 µV par pas, soit 2,8 mV de batterie.",
            "VIN_SENSE va aussi à IO1 du S3 (ADC interne, ±3 %) : mesure de secours si U10 ne répond pas.",
            "En inversion, R8 limite le courant dans D9 à 0,6 mA.",
        ],
    },
    {
        "name": "ESP32-S3 (cerveau) et ESP32-H2 (radio Zigbee)",
        "blocks": [
            B("U3", "ESP32-S3-WROOM-1-N8R2|8 Mo flash, 2 Mo PSRAM",
              [("3V3", "+3V3"), ("EN", "S3_EN"), ("IO0 (BOOT)", "BTN_PAIR"), ("IO1 (ADC)", "VIN_SENSE"),
               ("IO4", "RS485_TX"), ("IO5", "RS485_RX"), ("IO6", "RS485_DE"), ("IO7", "H2_EN"),
               ("IO15", "H2_BOOT"), ("IO17", "H2_RX"), ("IO18", "H2_TX"), ("IO19", "USB_D−"),
               ("IO20", "USB_D+"), ("GND", "GND")],
              [("IO9", "ETH_INT"), ("IO10", "ETH_CS"), ("IO11", "ETH_MOSI"), ("IO12", "ETH_SCLK"),
               ("IO13", "ETH_MISO"), ("IO14", "ETH_RST"), ("IO21", "RTC_INT"), ("IO38", "LED_R"),
               ("IO47", "LED_G"), ("IO48", "LED_B"), ("IO39", "BUZZER"), ("IO40", "I2C_SDA"),
               ("IO41", "I2C_SCL"), ("IO43 (U0TXD)", "RS232_TX"), ("IO44 (U0RXD)", "RS232_RX"),
               ("IO8", "CAN_TX"), ("IO16", "CAN_RX"), ("IO42", "LED_SECT_V"), ("IO35", "LED_SECT_R"),
               ("IO36", "SECTEUR_IN"), ("IO2", "SPARE_IO2")], w=230),
            B("U4", "ESP32-H2-MINI-1|Coprocesseur Zigbee (RCP)",
              [("3V3", "+3V3"), ("EN", "H2_EN"), ("IO9 (BOOT)", "H2_BOOT"), ("GND", "GND")],
              [("TXD0", "H2_TX"), ("RXD0", "H2_RX")]),
        ],
        "passives": [
            P("R10", "10 kΩ", "+3V3", "S3_EN"),
            P("C7", "1 µF", "S3_EN", "GND", "démarrage propre"),
            P("R11", "10 kΩ", "+3V3", "H2_EN"),
            P("C8", "1 µF", "H2_EN", "GND"),
            P("R12", "10 kΩ", "+3V3", "H2_BOOT"),
            P("C9", "10 µF + 100 nF", "+3V3", "GND", "près de U3"),
            P("C10", "10 µF + 100 nF", "+3V3", "GND", "près de U4"),
            P("TP1", "pastille de test", "SPARE_IO2", "—"),
        ],
        "notes": [
            "S3 ↔ H2 : UART 460 800 bauds, pile Zigbee Espressif en mode RCP. Le S3 pilote EN et BOOT du H2 pour "
            "mettre à jour son firmware (principe de la carte ESP Thread Border Router d'Espressif).",
            "Console et programmation par l'USB natif du S3 (IO19/IO20) : l'UART0 sert au RS232.",
            "IO3, IO45, IO46 (broches de démarrage) laissées libres.",
            "IO35 et IO36 sont libres sur le module N8R2 (PSRAM quadruple) ; ils ne le sont pas sur les modules "
            "à PSRAM octale (R8).",
            "Antennes des deux modules au bord de la carte, sans cuivre ni composant dessous ni devant.",
        ],
    },
    {
        "name": "Ethernet (W5500)",
        "blocks": [
            B("U5", "W5500 (WIZnet)|MAC + PHY 10/100 en SPI",
              [("SCLK", "ETH_SCLK"), ("SCSn", "ETH_CS"), ("MOSI", "ETH_MOSI"), ("MISO", "ETH_MISO"),
               ("INTn", "ETH_INT"), ("RSTn", "ETH_RST"), ("XI", "XTAL25_I"), ("XO", "XTAL25_O"),
               ("VDD/AVDD", "+3V3"), ("PMODE0-2", "+3V3"), ("RSVD", "GND"), ("GND/AGND", "GND")],
              [("TOCAP", "W_TOCAP"), ("1V2O", "W_1V2O"), ("TXP", "ETH_TXP"), ("TXN", "ETH_TXN"), ("RXP", "ETH_RXP"), ("RXN", "ETH_RXN"),
               ("ACTLED", "ETH_LED_ACT"), ("LINKLED", "ETH_LED_LINK"), ("EXRES1", "EXRES1")], w=220),
            B("J2", "RJ45 + transfo + LED (HR911105A)|« LAN »",
              [("TD+", "ETH_TXP"), ("TD−", "ETH_TXN"), ("RD+", "ETH_RXP"), ("RD−", "ETH_RXN"), ("TCT", "ETH_TCT"), ("RCT", "ETH_RCT"),
               ("LED1 K", "ETH_LED_ACT"), ("LED1 A", "LEDA_ACT"), ("LED2 K", "ETH_LED_LINK"),
               ("LED2 A", "LEDA_LINK"), ("Blindage", "GND_CHASSIS")]),
        ],
        "passives": [
            P("Y1", "Quartz 25 MHz", "XTAL25_I", "XTAL25_O"),
            P("C11", "18 pF", "XTAL25_I", "GND"),
            P("C12", "18 pF", "XTAL25_O", "GND"),
            P("R13", "12,4 kΩ 1 %", "EXRES1", "GND"),
            P("R14", "330 Ω", "+3V3", "LEDA_ACT"),
            P("R15", "330 Ω", "+3V3", "LEDA_LINK"),
            P("R16", "10 kΩ", "+3V3", "ETH_RST"),
            P("C13", "10 µF + 4× 100 nF", "+3V3", "GND", "une par broche d'alimentation"),
            P("C24", "4,7 µF", "W_TOCAP", "GND", "TOCAP"),
            P("C25", "10 nF", "W_1V2O", "GND", "1V2O"),
            P("R31", "49,9 Ω 1 %", "ETH_TXP", "ETH_TCT"),
            P("R32", "49,9 Ω 1 %", "ETH_TXN", "ETH_TCT"),
            P("FB1", "Ferrite 600 Ω", "+3V3", "ETH_TCT", "alimente le point milieu TX"),
            P("C27", "10 nF", "ETH_TCT", "GND"),
            P("R33", "49,9 Ω 1 %", "ETH_RXP", "ETH_RCT"),
            P("R34", "49,9 Ω 1 %", "ETH_RXN", "ETH_RCT"),
            P("C26", "6,8 nF", "ETH_RCT", "GND"),
            P("R17", "1 MΩ", "GND_CHASSIS", "GND"),
            P("C14", "1 nF 2 kV", "GND_CHASSIS", "GND"),
        ],
        "notes": [
            "Terminaison des paires (49,9 Ω, 6,8 nF, ferrite) d'après la carte d'évaluation WIZnet : à comparer au "
            "schéma de référence W5500 et à la fiche du RJ45 HR911105A avant fabrication.",
            "VBG laissée libre ; broches RSVD 23 et 38-42 à la masse ; PMODE à 1 = auto-négociation.",
        ],
    },
    {
        "name": "Liaisons convertisseur Felicity (RS485 isolé, RS232)",
        "blocks": [
            B("U6", "ADM2587E (Analog Devices)|RS485 isolé 2,5 kV, DC-DC intégré",
              [("VCC", "+3V3"), ("TXD", "RS485_TX"), ("RXD", "RS485_RX"), ("DE", "RS485_DE"),
               ("RE (actif bas)", "RS485_DE"), ("GND1", "GND")],
              [("A", "COM_A"), ("B", "COM_B"), ("VISOOUT", "VISO"), ("VISOIN", "VISO"), ("GND2", "GND_ISO")],
              w=260),
            B("D5", "SM712|Protection RS485", [("1", "COM_A"), ("2", "COM_B")], [("3", "GND_ISO")]),
            B("JP2", "Cavalier à souder|Terminaison 120 Ω, ouvert par défaut", [("1", "TERM")], [("2", "COM_B")]),
            B("J3", "Bornier débrochable 10 pts 3,5 mm|Convertisseur, CAN, shunt",
              [("1 A", "COM_A"), ("2 B", "COM_B"), ("3 TX", "COM232_TX"), ("4 RX", "COM232_RX"), ("5 G", "GND")],
              [("6 H", "CAN_H"), ("7 L", "CAN_L"), ("8 G", "GND_CAN"), ("9 S+", "SHUNT_P_IN"),
               ("10 S−", "SHUNT_N_IN")], w=250),
            B("U7", "MAX3232E|RS232 3,3 V",
              [("T1IN", "RS232_TX"), ("R1OUT", "RS232_RX"), ("VCC", "+3V3"), ("GND", "GND"),
               ("C1+", "C1P"), ("C1−", "C1N")],
              [("T1OUT", "COM232_TX"), ("R1IN", "COM232_RX"), ("C2+", "C2P"), ("C2−", "C2N"), ("V+", "VPOS"),
               ("V−", "VNEG")]),
        ],
        "passives": [
            P("R18", "120 Ω", "COM_A", "TERM", "fin de ligne"),
            P("R19", "680 Ω", "VISO", "COM_A", "polarisation"),
            P("R20", "680 Ω", "COM_B", "GND_ISO", "polarisation"),
            P("C15", "10 µF + 100 nF", "+3V3", "GND", "côté logique"),
            P("C16", "10 µF + 100 nF", "VISO", "GND_ISO", "côté isolé"),
            P("C17", "100 nF", "C1P", "C1N"),
            P("C18", "100 nF", "C2P", "C2N"),
            P("C19", "100 nF", "VPOS", "GND"),
            P("C20", "100 nF", "VNEG", "GND"),
            P("C21", "100 nF", "+3V3", "GND"),
        ],
        "notes": [
            "Isolation RS485 : protège le boîtier et la box internet des écarts de masse avec le convertisseur.",
            "Version rail DIN : un seul bornier 10 points (J3) remplace les deux prises RJ45 et porte aussi le CAN "
            "et le shunt : trois embases séparées ne tiennent pas sur les 65 mm de la carte. La batterie garde sa "
            "propre fiche (J1). A et B sont isolés ; TX, RX et G (masse du RS232) ne le sont pas. L'isolement "
            "entre deux bornes voisines est celui du bornier (fonctionnel, pas de sécurité).",
            "Côté convertisseur, A/B sont sur les broches 3-4 de son RJ45 (parfois 5-6) d'après l'intégration "
            "ha_felicity : le câble est à faire selon le manuel de chaque modèle.",
            "JP2 soudé = résistance de fin de ligne 120 Ω en service.",
            "Ne pas brancher le boîtier sur la batterie si le convertisseur la lit déjà : un seul maître RS485.",
        ],
    },
    {
        "name": "USB-C, horloge, bouton, LED, buzzer",
        "blocks": [
            B("J5", "USB-C vertical 16 broches (UFP)|Façade : atelier et mise à jour",
              [("VBUS", "VBUS_USB"), ("D+", "USB_D+"), ("D−", "USB_D−"), ("CC1", "CC1"), ("CC2", "CC2"),
               ("GND", "GND"), ("Blindage", "GND")]),
            B("U8", "USBLC6-2SC6|Protection ESD USB",
              [("I/O1", "USB_D+"), ("I/O2", "USB_D−")], [("VBUS", "VBUS_USB"), ("GND", "GND")]),
            B("U9", "PCF85063AT (NXP), SO-8|Horloge I2C",
              [("SDA", "I2C_SDA"), ("SCL", "I2C_SCL"), ("INT (actif bas)", "RTC_INT"), ("VDD", "VRTC"), ("VSS", "GND")],
              [("OSCI", "XTAL32_I"), ("OSCO", "XTAL32_O")]),
            B("D7", "BAT54C|OU de diodes pile / 3,3 V", [("A1", "+3V3"), ("A2", "VBAT")], [("K", "VRTC")]),
            B("D6", "LED RGB anode commune|Voyant d'état (conduit de lumière)",
              [("A", "+3V3")], [("R", "LED_RK"), ("G", "LED_GK"), ("B", "LED_BK")]),
            B("D13", "LED RGB anode commune (même pièce que D6)|Voyant secteur : vert et rouge câblés",
              [("A", "+3V3")], [("R", "LED_SR_K"), ("G", "LED_SV_K")]),
            B("Q2", "2N7002|Commande du buzzer", [("G", "BUZZER")], [("D", "BUZ_N"), ("S", "GND")]),
        ],
        "passives": [
            P("R21", "5,1 kΩ", "CC1", "GND"),
            P("R22", "5,1 kΩ", "CC2", "GND"),
            P("Y2", "Quartz 32,768 kHz 7 pF", "XTAL32_I", "XTAL32_O"),
            P("BT1", "Support pile CR1220", "VBAT", "GND", "+ sur VBAT"),
            P("C22", "100 nF", "VRTC", "GND"),
            P("R23", "4,7 kΩ", "+3V3", "I2C_SDA"),
            P("R24", "4,7 kΩ", "+3V3", "I2C_SCL"),
            P("R25", "10 kΩ", "+3V3", "RTC_INT"),
            P("SW1", "Bouton « appairage »", "BTN_PAIR", "GND", "face avant"),
            P("R26", "10 kΩ", "+3V3", "BTN_PAIR"),
            P("C23", "100 nF", "BTN_PAIR", "GND"),
            P("SW2", "Bouton reset (trou)", "S3_EN", "GND", "trombone"),
            P("R27", "1 kΩ", "LED_R", "LED_RK"),
            P("R28", "1 kΩ", "LED_G", "LED_GK"),
            P("R29", "1 kΩ", "LED_B", "LED_BK"),
            P("R37", "1 kΩ", "LED_SECT_V", "LED_SV_K"),
            P("R38", "1 kΩ", "LED_SECT_R", "LED_SR_K"),
            P("BZ1", "Buzzer magnétique 3 V", "+3V3", "BUZ_N"),
            P("D8", "1N4148W", "BUZ_N", "+3V3", "roue libre, cathode sur +3V3"),
            P("R30", "10 kΩ", "BUZZER", "GND"),
        ],
        "notes": [
            "Bouton : appui court = appairage Zigbee ; 10 s au démarrage = retour usine.",
            "Voyant : vert = tout va bien, orange = coupure réseau, rouge = convertisseur non lu, bleu = appairage.",
            "L'horloge garde l'heure sans internet ni courant : les règles horaires restent justes.",
            "Voyant secteur : vert = secteur présent, rouge = coupure, éteint = état inconnu (ni entrée secteur "
            "câblée, ni convertisseur qui communique).",
        ],
    },
    {
        "name": "Batterie : shunt et port CAN isolé. Détection du secteur 230 V",
        "blocks": [
            B("U11", "INA228 (TI)|Courant et charge (Ah), I2C 0x40",
              [("IN+", "SHUNT_P"), ("IN−", "SHUNT_N"), ("VBUS", "VBUS_SENSE"), ("A0", "GND"), ("A1", "GND")],
              [("VS", "+3V3"), ("GND", "GND"), ("SDA", "I2C_SDA"), ("SCL", "I2C_SCL")]),
            B("U12", "ISOW1044 (TI)|CAN isolé, alimentation intégrée",
              [("9 VDD", "+5V"), ("1 VIO", "+3V3"), ("3 TXD", "CAN_TX"), ("5 RXD", "CAN_RX"), ("4 STB", "GND"),
               ("2 IN", "GND"), ("8 EN/FLT", "CAN_EN"), ("6 GNDIO", "GND"), ("10 GND1", "GND")],
              [("19 CANH", "CAN_H"), ("18 CANL", "CAN_L"), ("12 VISOOUT", "CAN_VOUT"), ("13 VSIN", "CAN_VOUT"),
               ("20 VISOIN", "CAN_VISO"), ("11 GND2", "CAN_G2"), ("15-17 GISOIN", "GND_CAN")], w=250),
            B("D12", "NUP2105L|Protection du bus CAN", [("1", "CAN_H"), ("2", "CAN_L")], [("3", "GND_CAN")]),
            B("JP3", "Cavalier à souder|Terminaison 120 Ω, ouvert par défaut", [("1", "CAN_H")],
              [("2", "CAN_TERM")]),
            B("J8", "Bornier débrochable 2 pts 5,08 mm, 300 V|Secteur public 230 V~, détection seulement", [],
              [("1 L", "AC_L_IN"), ("2 N", "AC_N")]),
            B("U13", "LTV-814S|Optocoupleur à entrée alternative, 5 kV",
              [("AC1", "AC_OPTO"), ("AC2", "AC_N")], [("C", "SECTEUR_IN"), ("E", "GND")]),
        ],
        "passives": [
            P("F2", "PTC 60 V 0,1 A", "SHUNT_P_IN", "SHUNT_P", "protège d'une erreur de câblage"),
            P("F3", "PTC 60 V 0,1 A", "SHUNT_N_IN", "SHUNT_N"),
            P("D10", "Diode 1 A SOD-123FL (S1MFL)", "SHUNT_P", "SHUNT_N", "tête-bêche avec D11 : limite à ±1 V"),
            P("D11", "Diode 1 A SOD-123FL (S1MFL)", "SHUNT_N", "SHUNT_P"),
            P("C29", "100 nF", "SHUNT_P", "SHUNT_N", "filtre, au plus près de U11"),
            P("R35", "1 kΩ", "VIN", "VBUS_SENSE", "mesure de contrôle, calcul de l'énergie"),
            P("C30", "100 nF", "+3V3", "GND", "découplage U11"),
            P("C31", "10 µF + 10 nF", "+5V", "GND", "VDD de U12 : 10 nF à moins de 1 mm de la broche (fiche TI)"),
            P("C32", "100 nF", "+3V3", "GND", "VIO de U12"),
            P("C33", "10 µF + 10 nF", "CAN_VOUT", "CAN_G2", "sortie du convertisseur isolé de U12"),
            P("C35", "100 nF", "CAN_VISO", "GND_CAN", "VISOIN de U12"),
            P("FB2", "Ferrite 330 Ω 0402 (BLM15EX331)", "CAN_VOUT", "CAN_VISO", "recommandée par TI"),
            P("FB3", "Ferrite 330 Ω 0402 (BLM15EX331)", "CAN_G2", "GND_CAN", "recommandée par TI"),
            P("R43", "10 kΩ", "+3V3", "CAN_EN", "convertisseur de U12 en service"),
            P("R36", "120 Ω 0,25 W", "CAN_TERM", "CAN_L", "en service si JP3 est soudé"),
            P("F4", "Résistance fusible 10 Ω 1 W", "AC_L_IN", "AC_L", "ZONE 230 V"),
            P("RV1", "Varistance 275 V~ (07D431K)", "AC_L", "AC_N", "ZONE 230 V : surtensions du réseau"),
            P("R39", "68 kΩ 1206, 200 V", "AC_L", "AC_R1", "ZONE 230 V"),
            P("R40", "68 kΩ 1206, 200 V", "AC_R1", "AC_R2", "ZONE 230 V"),
            P("R42", "68 kΩ 1206, 200 V", "AC_R2", "AC_OPTO", "ZONE 230 V : 1,1 mA sous 230 V"),
            P("R41", "47 kΩ", "+3V3", "SECTEUR_IN"),
            P("C34", "100 nF", "SECTEUR_IN", "GND", "lisse les impulsions à 100 Hz"),
        ],
        "notes": [
            "Shunt : posé sur le câble négatif de la batterie, relié aux bornes S+ et S− de J3 par deux fils fins torsadés. Calibre "
            "±163,84 mV, 312,5 nV par pas : un shunt 75 mV garde de la marge pour les pointes de courant.",
            "U11 additionne le courant en continu dans son registre CHARGE : rien n'est perdu entre deux lectures. "
            "Décalage maximal 1 µV, soit 1,3 mA avec un shunt 100 A / 75 mV (fiche TI).",
            "Le − d'alimentation du boîtier se prend du côté installation du shunt : sa consommation est comptée "
            "et les entrées restent entre −0,3 V et +85 V de mode commun.",
            "Erreur de câblage : si une borne du shunt touche le + de la batterie, D10/D11 limitent la tension entre "
            "IN+ et IN− (maximum ±40 V pour U11) et F2/F3 coupent le courant. À valider au banc, avec l'erreur "
            "ajoutée par les diodes (visée : moins de 2 µV).",
            "CAN : contrôleur TWAI intégré au S3 sur IO8 et IO16. Écoute seule par défaut, pour ne pas perturber "
            "le dialogue entre la batterie et le convertisseur. JP3 reste ouvert quand le boîtier est branché en "
            "dérivation sur un bus déjà terminé à ses deux bouts.",
            "Détection du secteur : phase et neutre du réseau public, pris avant le convertisseur, sur J8. Le "
            "courant (1,1 mA) traverse la LED de U13 ; SECTEUR_IN passe à 0 cent fois par seconde tant que le "
            "secteur est là. Le programme déclare la coupure quand il n'y a plus d'impulsion depuis 40 ms. "
            "Présence détectée à partir d'environ 90 V. Consommation : 0,26 W.",
            "ZONE 230 V (J8, F4, RV1, R39, R40, R42, entrée de U13) : isolation renforcée. Au moins 8 mm entre "
            "tout cuivre de cette zone et le reste de la carte, fente fraisée sous U13, aucun plan de masse "
            "dessous, marquage sur la carte. Seule la sortie de U13 est du côté basse tension.",
            "Cette zone touche à la sécurité des personnes : distances, matériaux et essai d'isolement (3 kV) "
            "sont à faire valider par un électronicien avant tout branchement sur le secteur.",
            "U12 : brochage et composants d'après la fiche TI (IN à la masse, OUT libre, EN/FLT tiré à VIO, deux "
            "ferrites entre la sortie du convertisseur isolé et l'alimentation du bus). Il consomme jusqu'à 211 mA "
            "sur le 5 V quand le bus est dominant.",
            "U12 : bus protégé jusqu'à ±58 V, mode commun ±12 V (fiche TI). Référence à confirmer à la "
            "nomenclature selon le stock ; toute puce CAN isolée à alimentation intégrée convient.",
        ],
    },
]

# Nappe entre les deux cartes : réseau de chaque conducteur, du n° 1 au n° 30.
FFC = ['GND', '+3V3', '+3V3', '+3V3', 'GND', '+5V', '+5V', 'GND', 'ETH_SCLK', 'GND', 'ETH_MOSI', 'ETH_MISO', 'ETH_CS', 'ETH_INT', 'ETH_RST', 'GND', 'I2C_SDA', 'I2C_SCL', 'RTC_INT', 'RS485_TX', 'RS485_RX', 'RS485_DE', 'RS232_TX', 'RS232_RX', 'CAN_TX', 'CAN_RX', 'SECTEUR_IN', 'BUZZER', 'VIN_SENSE', 'GND']

CARTE_B = ("U3", "U4", "J5", "U8", "D6", "D13", "SW1", "SW2", "J10", "R10", "C7", "R11", "C8", "R12", "C9", "C10",
           "TP1", "R21", "R22", "R26", "C23", "R27", "R28", "R29", "R37", "R38", "D4")

SHEETS.append({
    "name": "Version rail DIN : deux cartes reliées par une nappe 30 voies",
    "blocks": [
        B("J9", "FFC 30 voies, pas 0,5 mm (FH12-30S)|Carte A, face du dessus",
          [(str(i + 1), n) for i, n in enumerate(FFC[:15])], [(str(i + 16), n) for i, n in enumerate(FFC[15:])]),
        B("J10", "FFC 30 voies, pas 0,5 mm (FH12-30S)|Carte B, face du dessous",
          [(str(i + 1), n) for i, n in enumerate(FFC[:15])], [(str(i + 16), n) for i, n in enumerate(FFC[15:])]),
    ],
    "passives": [],
    "notes": [
        "Carte B (derrière la façade) : " + ", ".join(CARTE_B) + ". Tout le reste est sur la carte A.",
        "Les numéros sont ceux des conducteurs de la nappe. Le connecteur de la carte B est soudé dessous : "
        "carte_din.py attribue ses pastilles d'après leur position, pour une nappe à contacts du même côté "
        "(type A) pliée en C. À vérifier au montage du premier prototype, avant la mise sous tension.",
        "Alimentation : 3 conducteurs pour le 3,3 V, 2 pour le 5 V (venant de l'USB-C), 6 pour la masse. "
        "0,5 A par conducteur au maximum.",
        "Le blindage de l'USB-C est relié à la masse de la carte B. GND_CHASSIS ne concerne que le RJ45 (carte A).",
    ],
})

PIN = 22
STUB = 26
NET_W = 120
FONT = "DejaVu Sans, Arial, sans-serif"


def esc(s):
    return html.escape(str(s), quote=True)


def block_size(b):
    n = max(len(b.left), len(b.right), 1)
    return b.w, 54 + n * PIN


def render_sheet(idx, sheet, total):
    W = 1650
    parts = []
    y0 = 110
    x, y, row_h = 30, y0, 0
    placed = []
    for b in sheet["blocks"]:
        bw, bh = block_size(b)
        foot_w = bw + 2 * (STUB + NET_W) + 30
        if x + foot_w > W - 20:
            x, y, row_h = 30, y + row_h + 30, 0
        placed.append((b, x + STUB + NET_W, y, bw, bh))
        x += foot_w
        row_h = max(row_h, bh)
    y_end = y + row_h + 40

    for b, bx, by, bw, bh in placed:
        title, sub = (b.value.split("|") + [""])[:2]
        parts.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="6" fill="#fafafa" stroke="#222" '
                     f'stroke-width="1.4"/>')
        parts.append(f'<text x="{bx + bw / 2}" y="{by + 18}" text-anchor="middle" font-weight="700" '
                     f'font-size="13">{esc(b.ref)} · {esc(title)}</text>')
        parts.append(f'<text x="{bx + bw / 2}" y="{by + 34}" text-anchor="middle" font-size="10.5" '
                     f'fill="#555">{esc(sub)}</text>')
        for side, pins in (("L", b.left), ("R", b.right)):
            for i, (pin, net) in enumerate(pins):
                py = by + 54 + i * PIN + 4
                if side == "L":
                    parts.append(f'<line x1="{bx - STUB}" y1="{py}" x2="{bx}" y2="{py}" stroke="#222"/>')
                    parts.append(f'<text x="{bx + 6}" y="{py + 4}" font-size="11">{esc(pin)}</text>')
                    parts.append(f'<text x="{bx - STUB - 4}" y="{py + 4}" font-size="11" text-anchor="end" '
                                 f'fill="#0b57d0" font-weight="600">{esc(net)}</text>')
                else:
                    parts.append(f'<line x1="{bx + bw}" y1="{py}" x2="{bx + bw + STUB}" y2="{py}" stroke="#222"/>')
                    parts.append(f'<text x="{bx + bw - 6}" y="{py + 4}" font-size="11" text-anchor="end">'
                                 f'{esc(pin)}</text>')
                    parts.append(f'<text x="{bx + bw + STUB + 4}" y="{py + 4}" font-size="11" fill="#0b57d0" '
                                 f'font-weight="600">{esc(net)}</text>')

    # Tableau des passifs
    ty = y_end
    cols = [(30, "Repère"), (100, "Valeur"), (330, "Entre"), (480, "Et"), (630, "Remarque")]
    parts.append(f'<text x="30" y="{ty}" font-size="13" font-weight="700">Composants passifs</text>')
    ty += 22
    for cx, label in cols:
        parts.append(f'<text x="{cx}" y="{ty}" font-size="11" font-weight="700" fill="#444">{label}</text>')
    parts.append(f'<line x1="30" y1="{ty + 6}" x2="900" y2="{ty + 6}" stroke="#bbb"/>')
    for p in sheet["passives"]:
        ty += 19
        vals = [p.ref, p.value, p.net_a, p.net_b, p.note]
        for (cx, _), v in zip(cols, vals):
            color = "#0b57d0" if cx in (330, 480) and v != "—" else "#222"
            weight = "600" if cx in (330, 480) else "400"
            parts.append(f'<text x="{cx}" y="{ty}" font-size="11" fill="{color}" font-weight="{weight}">'
                         f'{esc(v)}</text>')
    # Notes à droite du tableau
    ny = y_end
    parts.append(f'<text x="940" y="{ny}" font-size="13" font-weight="700">Notes</text>')
    for n in sheet["notes"]:
        words, line, lines = n.split(), "", []
        for w_ in words:
            if len(line) + len(w_) + 1 > 95:
                lines.append(line)
                line = w_
            else:
                line = (line + " " + w_).strip()
        lines.append(line)
        for i, l in enumerate(lines):
            ny += 18
            parts.append(f'<text x="{952 if i else 940}" y="{ny}" font-size="11">{"• " if i == 0 else ""}'
                         f'{esc(l)}</text>')
        ny += 6
    H = max(ty, ny) + 70
    head = [
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="white"/>',
        f'<text x="30" y="42" font-size="22" font-weight="700">TES-HOME Hub rév. {REV} · feuille {idx}/{total} : '
        f'{esc(sheet["name"])}</text>',
        f'<text x="30" y="66" font-size="11.5" fill="#a15c00">Schéma de conception : à saisir dans KiCad, contrôler '
        f'(ERC, DRC) et faire relire par un électronicien avant toute fabrication.</text>',
        f'<text x="30" y="84" font-size="11.5" fill="#555">Les noms en bleu sont des réseaux : même nom = même fil, '
        f'y compris entre feuilles.</text>',
        f'<rect x="10" y="10" width="{W - 20}" height="{H - 20}" fill="none" stroke="#999"/>',
        f'<text x="{W - 30}" y="{H - 24}" font-size="10" fill="#777" text-anchor="end">TES-HOME SMART · '
        f'hardware/scripts/schema.py</text>',
    ]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
            f'font-family="{FONT}">' + "".join(head + parts) + "</svg>")


def check_nets():
    count = collections.Counter()
    where = collections.defaultdict(list)
    for s in SHEETS:
        for b in s["blocks"]:
            for pin, net in b.left + b.right:
                count[net] += 1
                where[net].append(f"{b.ref}.{pin}")
        for p in s["passives"]:
            for net in (p.net_a, p.net_b):
                if net != "—":
                    count[net] += 1
                    where[net].append(p.ref)
    lonely = sorted(n for n, c in count.items() if c < 2 and n not in SINGLE_OK)
    return count, where, lonely


def main():
    os.makedirs(OUT, exist_ok=True)
    count, where, lonely = check_nets()
    if lonely:
        print("Réseaux avec un seul point :", ", ".join(f"{n} ({where[n]})" for n in lonely))
        return 1
    import cairosvg
    from pypdf import PdfWriter

    writer = PdfWriter()
    for i, s in enumerate(SHEETS, 1):
        svg = render_sheet(i, s, len(SHEETS))
        path = os.path.join(OUT, f"feuille-{i}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg)
        pdf = os.path.join(OUT, f".feuille-{i}.pdf")
        cairosvg.svg2pdf(bytestring=svg.encode(), write_to=pdf)
        writer.append(pdf)
        os.remove(pdf)
    with open(os.path.join(OUT, f"teshome-hub-rev{REV}.pdf"), "wb") as f:
        writer.write(f)
    with open(os.path.join(OUT, "netlist.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["reseau", "points"])
        for net in sorted(where):
            w.writerow([net, " ".join(where[net])])
    print(f"{len(SHEETS)} feuilles, {len(where)} réseaux, aucun réseau isolé.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
