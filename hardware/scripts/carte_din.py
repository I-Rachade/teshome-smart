"""
Cartes TES-HOME Hub rév. 0.4, version rail DIN 4 modules pour le boîtier LK-DR03 (88 × 72 × 59 mm), dans KiCad 7.

  carte A « puissance et bus », 65 × 82 mm : alimentation 10-60 V, Ethernet, RS485 isolé, RS232, CAN isolé,
          mesures de la batterie, horloge, buzzer, détection du secteur 230 V (zone isolée) ;
  carte B « radio et façade », 65 × 38 mm : ESP32-S3, ESP32-H2, voyants, boutons, USB-C.
  Les deux cartes sont reliées par une nappe FFC 30 voies (J9 sur A, J10 sous B).

Source unique : schema.py (réseaux, passifs, répartition CARTE_B, ordre de la nappe FFC) et les tables de
brochage ci-dessous, relevées dans les symboles KiCad et les fiches techniques.

Étapes (Python système, module pcbnew de KiCad 7) :
  /usr/bin/python3 hardware/scripts/carte_din.py placer      → kicad-din/carte-a.kicad_pcb, carte-b.kicad_pcb
  /usr/bin/python3 hardware/scripts/carte_din.py dsn         → kicad-din/routage/*.dsn (pour Freerouting)
  (Freerouting : *.dsn → *.ses)
  /usr/bin/python3 hardware/scripts/carte_din.py finir       → pistes importées, pistes 230 V, plans, DRC
  /usr/bin/python3 hardware/scripts/carte_din.py fabrication → Gerber, perçages, BOM, positions
  /usr/bin/python3 hardware/scripts/carte_din.py implantation → kicad-din/implantation.json (pour le modèle 3D)
  placer, dsn et finir acceptent « a » ou « b » à la suite pour ne traiter qu'une carte.

Coordonnées « carte » : origine en bas à gauche, x vers la droite, y vers le haut, en mm. La face du bas du
boîtier (réseau local, batterie, bus) est en y = 0 ; le bornier 230 V est en haut de la carte A.
"""
import csv
import json
import math
import os
import re
import subprocess
import sys
import zipfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import carte  # noqa: E402
import schema  # noqa: E402

OUT = os.path.normpath(os.path.join(HERE, "..", "kicad-din"))
FPL = carte.FPL
MM = pcbnew.FromMM
T = pcbnew.ToMM
REV = "0.4"

# ---------------------------------------------------------------------------------------------
# Brochages
# ---------------------------------------------------------------------------------------------
S3_PINS = {**carte.S3_PINS, "12": "CAN_TX", "9": "CAN_RX", "35": "LED_SECT_V", "28": "LED_SECT_R",
           "29": "SECTEUR_IN"}
USB_PINS = {**carte.USB_PINS, "S1": "GND"}
ISOW_PINS = {"1": "+3V3", "2": "GND", "3": "CAN_TX", "4": "GND", "5": "CAN_RX", "6": "GND", "8": "CAN_EN",
             "9": "+5V", "10": "GND", "11": "CAN_G2", "12": "CAN_VOUT", "13": "CAN_VOUT", "15": "GND_CAN",
             "16": "GND_CAN", "17": "GND_CAN", "18": "CAN_L", "19": "CAN_H", "20": "CAN_VISO"}
J3_PINS = {"1": "COM_A", "2": "COM_B", "3": "COM232_TX", "4": "COM232_RX", "5": "GND", "6": "CAN_H",
           "7": "CAN_L", "8": "GND_CAN", "9": "SHUNT_P_IN", "10": "SHUNT_N_IN"}
MC = "Connector_Phoenix_MC:PhoenixContact_MC_1,5_{n}-G-3.5_1x{n:02d}_P3.50mm_Horizontal"
FFC_FP = "Connector_FFC-FPC:Hirose_FH12-30S-0.5SH_1x30-1MP_P0.50mm_Horizontal"


def old(ref):
    spec, _rect, _rot, pins, value, mpn = carte.ACTIVE[ref]
    return spec, pins, value, mpn


# ref: (empreinte, brochage, valeur, référence fabricant)
ACTIVE = {
    "U3": ("RF_Module:ESP32-S3-WROOM-1", S3_PINS, "ESP32-S3-WROOM-1-N8R2", "ESP32-S3-WROOM-1-N8R2"),
    "U4": old("U4"), "U5": old("U5"), "U6": old("U6"), "U7": old("U7"), "U1": old("U1"), "U2": old("U2"),
    "U8": old("U8"), "U9": old("U9"), "Q1": old("Q1"), "Q2": old("Q2"), "D5": old("D5"), "D7": old("D7"),
    "D6": old("D6"), "J2": old("J2"), "Y1": old("Y1"),
    "D13": (carte.ACTIVE["D6"][0], {"1": "+3V3", "2": "LED_SR_K", "3": "LED_SV_K"}, "LED RGB anode commune",
            "150141M173100"),
    "J1": (MC.format(n=2), {"1": "VIN_RAW", "2": "GND"}, "Embase 2 pts 3,5 mm", "MC 1,5/2-G-3,5"),
    "J3": (MC.format(n=10), J3_PINS, "Embase 10 pts 3,5 mm", "MC 1,5/10-G-3,5"),
    # Embase basse (MC 1,5, 320 V) : la MSTBA 2,5 et sa fiche (15 mm) ne passent pas sous le gradin du LK-DR03
    "J8": ("Connector_Phoenix_MC_HighVoltage:PhoenixContact_MC_1,5_2-G-5.08_1x02_P5.08mm_Horizontal",
           {"1": "AC_L_IN", "2": "AC_N"}, "Embase 2 pts 5,08 mm 320 V", "MC 1,5/2-G-5,08"),
    "J5": ("Connector_USB:USB_C_Receptacle_GCT_USB4115-03-C", USB_PINS, "USB-C vertical", "USB4115-03-C"),
    "J9": (FFC_FP, {}, "FFC 30 voies 0,5 mm", "FH12-30S-0.5SH(55)"),
    "J10": (FFC_FP, {}, "FFC 30 voies 0,5 mm", "FH12-30S-0.5SH(55)"),
    "JP2": ("Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", {"1": "TERM", "2": "COM_B"},
            "Cavalier à souder", ""),
    "JP3": ("Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", {"1": "CAN_H", "2": "CAN_TERM"},
            "Cavalier à souder", ""),
    "U10": ("Package_SO:TSSOP-10_3x3mm_P0.5mm",
            {"1": "GND", "3": "GND", "4": "VIN_SENSE", "5": "GND", "6": "GND", "7": "GND", "8": "+3V3",
             "9": "I2C_SDA", "10": "I2C_SCL"}, "ADS1115", "ADS1115IDGSR"),
    "D9": ("Package_TO_SOT_SMD:SOT-23", {"1": "GND", "2": "+3V3", "3": "VIN_SENSE"}, "BAV199", "BAV199"),
    "U11": ("Package_SO:VSSOP-10_3x3mm_P0.5mm",
            {"1": "GND", "2": "GND", "4": "I2C_SDA", "5": "I2C_SCL", "6": "+3V3", "7": "GND",
             "8": "VBUS_SENSE", "9": "SHUNT_N", "10": "SHUNT_P"}, "INA228", "INA228AIDGSR"),
    "U12": ("Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm", ISOW_PINS, "ISOW1044", "ISOW1044DFMR"),
    "U13": ("Package_DIP:SMDIP-4_W9.53mm_Clearance8mm",
            {"1": "AC_OPTO", "2": "AC_N", "3": "GND", "4": "SECTEUR_IN"}, "LTV-814S", "LTV-814S"),
    "D12": ("Package_TO_SOT_SMD:SOT-23", {"1": "CAN_H", "2": "CAN_L", "3": "GND_CAN"}, "NUP2105L",
            "NUP2105LT1G"),
}

PASSIVE_FP = {
    "R8": "Resistor_SMD:R_0805_2012Metric", "R36": "Resistor_SMD:R_1206_3216Metric",
    "R39": "Resistor_SMD:R_1206_3216Metric", "R40": "Resistor_SMD:R_1206_3216Metric",
    "R42": "Resistor_SMD:R_1206_3216Metric", "F2": "Fuse:Fuse_1206_3216Metric", "F3": "Fuse:Fuse_1206_3216Metric",
    "D10": "Diode_SMD:D_SOD-123F", "D11": "Diode_SMD:D_SOD-123F",
    "F4": "Resistor_THT:R_Axial_DIN0309_L9.0mm_D3.2mm_P12.70mm_Horizontal",
    "RV1": "Varistor:RV_Disc_D7mm_W3.4mm_P5mm", "FB2": "Inductor_SMD:L_0402_1005Metric",
    "FB3": "Inductor_SMD:L_0402_1005Metric",
}
MPN = {**carte.MPN, "D1": "SMBJ64CA", "F2": "PTC 1206 60 V 0,1 A", "F3": "PTC 1206 60 V 0,1 A", "D10": "S1MFL",
       "D11": "S1MFL", "F4": "Résistance fusible 10 Ω 1 W", "RV1": "07D431K", "FB2": "BLM15EX331SN1",
       "FB3": "BLM15EX331SN1", "R8": "100 kΩ 0,1 % 25 ppm 0805", "R9": "4,7 kΩ 0,1 % 25 ppm 0603",
       "R39": "68 kΩ 1206 200 V", "R40": "68 kΩ 1206 200 V", "R42": "68 kΩ 1206 200 V", "R36": "120 Ω 1206 0,25 W"}
# Références LCSC relevées sur lcsc.com en décembre 2026 (reprises de fabrication.py). Les autres lignes
# sont à associer dans l'outil BOM de JLCPCB.
LCSC = {
    "ESP32-S3-WROOM-1-N8R2": "C2913204", "ESP32-H2-MINI-1-N4": "C18203134", "W5500": "C32843",
    "ADM2587EBRWZ": "C12081", "LM5164DDAR": "C477928", "TPS62162DSGR": "C40256", "MAX3232EIDR": "C193666",
    "PCF85063AT/1": "C2669637", "USBLC6-2SC6": "C7519", "SM712-02HTG": "C172881", "HR911105A": "C12074",
    "SRR1260-470M": "C1329363", "150141M173100": "C5342281", "CMT-8504-100-SMT": "C3811795",
    "SI7489DP-T1-E3": "C141576",
}

RS485_NETS = {"COM_A", "COM_B", "GND_ISO", "VISO", "TERM"}
CAN_NETS = {"CAN_H", "CAN_L", "GND_CAN", "CAN_VOUT", "CAN_VISO", "CAN_G2", "CAN_TERM"}
MAINS_NETS = {"AC_L_IN", "AC_L", "AC_N", "AC_R1", "AC_R2", "AC_OPTO"}
NETCLASSES = {
    # nom: (isolement, largeur de piste, via, perçage, réseaux)
    "HT": (0.5, 0.4, 0.8, 0.4, ["VIN_RAW", "VIN_F", "VIN", "SW_5V"]),
    "HT_signal": (0.5, 0.25, 0.6, 0.3, ["Q1_G", "BST_5V", "RON_5V"]),
    # +5V, VBUS_USB et SW_3V3 restent en classe par défaut : ils arrivent sur des pastilles de 0,25 à 0,3 mm
    # (nappe, USB-C, U2).
    "Puissance": (0.2, 0.6, 0.8, 0.4, ["+5V_BUCK"]),
    "Secteur": (0.7, 1.0, 1.6, 0.8, sorted(MAINS_NETS)),
}

# ---------------------------------------------------------------------------------------------
# Géométrie des deux cartes
# ---------------------------------------------------------------------------------------------
W = 65.0


def iso_island(a1, a2, b1, b2, s=11.0, t=23.2, top=29.0, wl=1.0, wu=1.2):
    """Îlot isolé sous un bornier : partie basse entre deux broches (x de a1 à a2, y < s), partie haute
    sous la moitié « bus » de la puce (x de b1 à b2, y de s à t). Le fossé qui l'entoure va jusqu'à `top`
    sous le corps de la puce."""
    inner = [(a1, -0.5), (a1, s), (b1, s), (b1, t), (b2, t), (b2, s), (a2, s), (a2, -0.5)]
    outer = [(a1 - wl, -0.5), (a1 - wl, s - wu), (b1 - wu, s - wu), (b1 - wu, top), (b2 + wu, top),
             (b2 + wu, s - wu), (a2 + wl, s - wu), (a2 + wl, -0.5)]
    return {"inner": inner, "ring": outer + inner[::-1],
            "allowed": (b1 + 0.3, s + 0.6, b2 - 0.3, t - 3.2),            # place des passifs du côté bus
            "forbidden": [(a1 - wl - 0.2, -1, a2 + wl + 0.2, s), (b1 - wu - 0.2, s - wu - 0.2, b2 + wu + 0.2, top + 0.2)]}


RS485 = iso_island(28.2, 35.45, 23.9, 37.1)
CAN = iso_island(46.95, 56.45, 44.4, 57.6)
# Zone 230 V de la carte A : cuivre secteur pour x ≥ 41 et y ≥ 58 ; fossé de 8 mm sans cuivre autour.
MAINS = {"x": 41.0, "y": 58.0, "gap": 8.0}
MAINS_RING = [(33.05, 50.0), (W + 0.5, 50.0), (W + 0.5, 58.0), (40.95, 58.0), (40.95, 82.5), (33.05, 82.5)]
MAINS_ALL = [(33.05, 50.0), (W + 0.5, 50.0), (W + 0.5, 82.5), (33.05, 82.5)]
LV_A = [(-0.5, -0.5), (W + 0.5, -0.5), (W + 0.5, 50.0), (33.0, 50.0), (33.0, 82.5), (-0.5, 82.5)]
SLOT = (37.0, 67.3, 75.3, 1.5)            # fente fraisée sous U13 : x du centre, y bas, y haut, largeur
FFC_Y = 47.5                               # centre de J9 sur la carte A
B_OFFSET_Y = 22.0                          # y carte A = y carte B + 22 (carte B centrée sur la façade)

CARTES = {
    "a": {
        "nom": "carte-a", "titre": "TES-HOME Hub DIN - carte A", "D": 82.0,
        "trous": {"H1": (2.5, 20.3), "H2": (62.5, 47.5), "H3": (2.5, 79.5), "H4": (28.0, 79.5),     # vis
                  "H5": (2.4, 31.0), "H6": (62.5, 35.5), "H7": (30.3, 54.5)},                       # entretoises
        # ref: ("c", x, y, rot) centre ; ("pad", n°, x, y, rot) pastille ; ("rect", (x, y, l, h), rot) corps
        "fixes": {
            "J2": ("rect", (1.25, -4.1, 16.14, 21.4), 0),
            "J1": ("pad", "1", 21.04, 7.5, 0),
            "J3": ("pad", "1", 30.7, 7.5, 0),
            "U6": ("c", 30.5, 26.0, "bus_bas"),
            "U12": ("c", 51.0, 26.0, "bus_bas"),
            "U5": ("c", 10.3, 33.0, 90),
            "F1": ("c", 20.8, 14.2, 90),
            "D1": ("c", 19.6, 21.5, 90),
            "Q1": ("c", 19.6, 29.6, 90),
            "U1": ("c", 21.0, 60.0, 180), "C1A": ("c", 20.5, 53.0, 0), "C1B": ("c", 25.4, 53.0, 0),
            # C2 (amorçage) collé aux broches 7 et 8 de U1 : une pastille en face de chaque broche
            "C2": ("c", 16.2, 58.73, 270),
            "L1": ("c", 8.2, 60.0, 180),
            "U2": ("c", 19.0, 69.5, 0),
            "U10": ("c", 28.5, 36.5, 0),
            "U7": ("c", 50.5, 39.6, 90),
            "U9": ("c", 59.8, 41.0, 0),
            "BT1": ("rect", (44.6, 46.4, 12.7, 2.75), 0),
            "U11": ("c", 62.5, 26.2, 270), "C30": ("c", 59.95, 26.2, 90), "C29": ("c", 61.6, 21.9, 0),
            "F2": ("c", 60.35, 14.0, 90), "F3": ("c", 62.85, 14.0, 90),
            "D10": ("c", 60.35, 18.8, 90), "D11": ("c", 62.85, 18.8, 270),
            "J9": ("c", 32.5, FFC_Y, 0),
            "BZ1": ("c", 10.5, 75.5, 0),
            # zone 230 V
            "J8": ("pad", "1", 55.54, 73.0, 180),
            "U13": ("c", 37.0, 71.3, 180),
            "R42": ("c", 45.3, 67.6, 180), "R40": ("c", 49.9, 67.6, 180), "R39": ("c", 54.5, 67.6, 180),
            "F4": ("pad", "1", 62.5, 72.5, 270),
            "RV1": ("pad", "1", 58.5, 60.0, 180),
        },
        "pres": {
            "R8": (19.6, 35.2), "R35": (19.6, 39.4), "D2": (17.5, 37.6), "R1": (21.0, 37.6), "R2": (26.0, 61.5),
            "R3": (26.0, 63.2), "R4": (26.0, 59.8), "R5": (17.0, 64.8), "R6": (21.0, 64.8),
            "C3": (4.0, 69.0), "D3": (9.5, 69.0), "C4": (14.5, 69.0), "L2": (23.8, 69.5), "C5": (24.0, 73.0),
            "R7": (19.0, 72.5), "R9": (24.0, 33.5), "C6": (26.0, 33.5), "D9": (32.5, 34.5), "C28": (33.0, 37.5),
            "Y1": (10.3, 40.5), "C11": (6.5, 40.5), "C12": (14.0, 40.5), "R13": (14.5, 26.5), "R16": (2.4, 37.5),
            "C13": (10.3, 33.0), "C24": (8.0, 43.5), "C25": (12.0, 43.5),
            "R31": (6.5, 24.2), "R32": (10.0, 24.2), "R33": (6.5, 22.2), "R34": (10.0, 22.2),
            "FB1": (13.5, 24.2), "C27": (13.5, 22.2), "C26": (13.5, 20.2), "R14": (6.5, 19.2), "R15": (10.0, 19.2),
            "R17": (2.5, 41.0), "C14": (2.5, 44.0),
            "R18": "rs485", "R19": "rs485", "R20": "rs485", "C16": "rs485", "D5": "rs485", "JP2": "rs485",
            "D12": "can", "JP3": "can", "R36": "can", "C33": "can", "C35": "can", "FB2": "can", "FB3": "can",
            "C15": (30.5, 33.0), "C31": (55.5, 33.0), "C32": (46.0, 33.0), "R43": (49.5, 33.0),
            "C17": (45.5, 44.0), "C18": (48.5, 44.6), "C19": (51.5, 44.6), "C20": (54.5, 44.6), "C21": (55.5, 35.0),
            "D7": (59.0, 45.0), "Y2": (62.5, 43.8), "C22": (58.0, 37.0), "R23": (39.0, 35.5),
            "R24": (39.0, 37.0), "R25": (39.0, 38.5),
            "Q2": (19.0, 77.5), "D8": (19.0, 74.8), "R30": (22.8, 77.5),
            "R41": (28.5, 69.5), "C34": (28.5, 71.5),
        },
        # rectangles réservés (x0, y0, x1, y1) : marquage des bornes, passage de la nappe devant J9
        "reserves": [(17.3, 9.85, 64.8, 11.45), (24.3, FFC_Y - 8.2, 40.7, FFC_Y - 4.9), (17.2, 41.0, 21.4, 50.5)],
    },
    "b": {
        "nom": "carte-b", "titre": "TES-HOME Hub DIN - carte B", "D": 38.0,
        "trous": {"H1": (2.4, 9.0), "H2": (62.5, 13.5)},
        # 3e entretoise (nylon) dans la zone sans cuivre de l'antenne du S3 : simple découpe ronde, sans pastille
        "decoupes": [(30.3, 32.5, 2.2)],
        "fixes": {
            "U3": ("rect", (1.5, 12.0, 18.0, 25.5), 0),      # module au ras du bord haut (corps réel y 12,5 à 38,0)
            "U4": ("rect", (50.5, 21.4, 13.2, 16.6), 0),
            "J5": ("c", 9.8, 5.0, 0),
            "D6": ("c", 22.4, 10.0, 0),
            "D13": ("c", 42.6, 10.0, 0),
            "SW1": ("c", 32.5, 7.0, 0),
            "SW2": ("c", 48.0, 5.0, 0),
            "J10": ("c", 32.5, FFC_Y - B_OFFSET_Y, "dessous"),
        },
        "pres": {
            "U8": (15.5, 6.0), "R21": (16.0, 2.5), "R22": (19.0, 2.5), "D4": (15.5, 10.0),
            "R27": (26.0, 13.0), "R28": (26.0, 14.5), "R29": (26.0, 16.0), "R37": (39.0, 13.0), "R38": (39.0, 14.5),
            "R26": (38.5, 4.5), "C23": (38.5, 6.0), "R10": (22.0, 20.0), "C7": (22.0, 21.5), "C9": (22.0, 17.5),
            "TP1": (22.5, 30.0), "R11": (47.0, 25.0), "C8": (47.0, 26.5), "R12": (47.0, 28.0), "C10": (47.0, 22.0),
        },
        "reserves": [],
        # antennes : aucun cuivre ni composant (x0, y0, x1, y1)
        "antennes": [(-0.5, 31.6, 24.6, 38.5), (45.4, 32.6, W + 0.5, 38.5)],
    },
}


# ---------------------------------------------------------------------------------------------
def passive_fp(base, value):
    return PASSIVE_FP.get(base) or carte.passive_fp(base, value)


def all_parts():
    """{ref: (base, empreinte, brochage, valeur, réf. fabricant)} pour les deux cartes."""
    parts = {ref: (ref, spec, pins, value, mpn) for ref, (spec, pins, value, mpn) in ACTIVE.items()}
    for sh in schema.SHEETS:
        for p in sh["passives"]:
            if p.ref in ACTIVE:
                continue
            for ref, val in carte.expand(p):
                a, b = p.net_a, p.net_b
                if p.ref in carte.CATHODE_ON_B:
                    a, b = b, a
                pins = {"1": a} if b in ("—", "") else {"1": a, "2": b}
                parts[ref] = (p.ref, passive_fp(p.ref, val), pins, val, MPN.get(p.ref, ""))
    return parts


def check_against_schema():
    """Chaque composant du schéma existe ici, avec exactement les mêmes réseaux."""
    errs = []
    blocks = {b.ref: b for sh in schema.SHEETS for b in sh["blocks"]}
    for ref, b in blocks.items():
        if ref in ("J9", "J10"):
            continue
        if ref not in ACTIVE:
            errs.append(f"{ref} : dans le schéma mais pas dans ACTIVE")
            continue
        want = {n for _p, n in b.left + b.right}
        got = set(ACTIVE[ref][1].values())
        if want != got:
            errs.append(f"{ref} : réseaux différents du schéma, schéma seul {sorted(want - got)}, "
                        f"carte seule {sorted(got - want)}")
    for ref in ACTIVE:
        if ref not in blocks and ref != "Y1":
            errs.append(f"{ref} : dans ACTIVE mais pas dans le schéma")
    return errs


def on_board(base, key):
    return (base in schema.CARTE_B) == (key == "b")


class Builder:
    def __init__(self, key):
        self.key = key
        self.cfg = CARTES[key]
        self.D = self.cfg["D"]
        self.board = pcbnew.BOARD()
        self.nets = {}
        self.placed = {}          # ref -> (fp, body, base, value, mpn, spec)
        self.occupied = []        # rectangles carte (x0, y0, x1, y1)
        self.log = []

    # -- coordonnées --
    def K(self, x, y):
        return pcbnew.VECTOR2I(MM(x), MM(self.D - y))

    def xy(self, v):
        return T(v.x), self.D - T(v.y)

    def rect_of(self, fp, body=None):
        """Rectangle englobant de l'empreinte en coordonnées carte."""
        x0, y0, x1, y1 = carte.body_box(fp, body)
        return x0, self.D - y1, x1, self.D - y0

    def net(self, name):
        if name not in self.nets:
            n = pcbnew.NETINFO_ITEM(self.board, name)
            self.board.Add(n)
            self.nets[name] = n
        return self.nets[name]

    # -- carte vide --
    def setup(self):
        b = self.board
        b.SetCopperLayerCount(4)
        b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
        b.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
        ds = b.GetDesignSettings()
        ds.SetBoardThickness(MM(1.6))
        nc = ds.m_NetSettings.m_DefaultNetClass
        nc.SetClearance(MM(0.2))
        nc.SetTrackWidth(MM(0.25))
        nc.SetViaDiameter(MM(0.6))
        nc.SetViaDrill(MM(0.3))
        ds.m_MinClearance = MM(0.15)
        ds.m_TrackMinWidth = MM(0.15)
        ds.m_ViasMinSize = MM(0.45)
        ds.m_MinThroughDrill = MM(0.2)
        ds.m_CopperEdgeClearance = MM(0.3)
        pts = [(0, 0), (W, 0), (W, self.D), (0, self.D)]
        for i, a in enumerate(pts):
            self.edge(a, pts[(i + 1) % 4])
        for ref, (hx, hy) in self.cfg["trous"].items():
            fp = pcbnew.FootprintLoad(FPL + "MountingHole.pretty", "MountingHole_2.2mm_M2")
            fp.SetReference(ref)
            fp.Reference().SetVisible(False)
            fp.Value().SetVisible(False)
            fp.SetPosition(self.K(hx, hy))
            b.Add(fp)
            self.occupied.append((hx - 2.5, hy - 2.5, hx + 2.5, hy + 2.5))
        self.occupied += self.cfg["reserves"]
        for cx, cy, dia in self.cfg.get("decoupes", []):
            c = pcbnew.PCB_SHAPE(b)
            c.SetShape(pcbnew.SHAPE_T_CIRCLE)
            c.SetCenter(self.K(cx, cy))
            c.SetEnd(self.K(cx + dia / 2, cy))
            c.SetLayer(pcbnew.Edge_Cuts)
            c.SetWidth(MM(0.1))
            b.Add(c)
            self.occupied.append((cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5))

    def edge(self, a, b):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(self.K(*a))
        s.SetEnd(self.K(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        self.board.Add(s)

    def arc(self, centre, start, angle):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(self.K(*centre))
        s.SetStart(self.K(*start))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T), True)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        self.board.Add(s)

    # -- empreintes --
    def add_fp(self, ref, base, spec, pins, value, mpn):
        fp, body = carte.load(spec)
        fp.SetReference(ref)
        fp.SetValue(value)
        rt = fp.Reference()
        rt.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8)))
        rt.SetTextThickness(MM(0.12))
        if not re.match(r"(U|J|SW|BT|BZ|D6|D13|L1|Q1|RV|F4|JP)", ref):
            rt.SetLayer(pcbnew.F_Fab)            # repères des petits passifs : plan d'implantation seulement
        fp.Value().SetVisible(False)
        names = {p.GetNumber() for p in fp.Pads()}
        missing = set(pins) - names
        if missing:
            raise SystemExit(f"{ref} : broches absentes de l'empreinte {sorted(missing)}")
        for p in fp.Pads():
            n = pins.get(p.GetNumber())
            if n:
                p.SetNet(self.net(n))
        self.board.Add(fp)
        self.placed[ref] = (fp, body, base, value, mpn, spec)
        return fp, body

    def pad(self, ref, num):
        return [p for p in self.placed[ref][0].Pads() if p.GetNumber() == num][0]

    def pad_xy(self, ref, num):
        return self.xy(self.pad(ref, num).GetPosition())

    def place_fixed(self, ref, how):
        fp, body = self.placed[ref][:2]
        rot = how[-1]
        if rot == "bus_bas":            # pastilles 11 à 20 (côté bus) vers le bas de la carte
            for r in (90, 270):
                fp.SetOrientationDegrees(r)
                if self.pad(ref, "11").GetPosition().y > fp.GetPosition().y:
                    break
        elif rot == "dessous":
            fp.SetPosition(self.K(0, 0))
            fp.Flip(fp.GetPosition(), False)
            for r in (0, 180):          # ouverture vers le bas de la carte : pastilles de signal plus haut
                fp.SetOrientationDegrees(r)
                if self.pad(ref, "1").GetPosition().y < self.pad(ref, "MP").GetPosition().y:
                    break
        elif rot:
            fp.SetOrientationDegrees(rot)
        if how[0] == "c":
            fp.SetPosition(self.K(how[1], how[2]))
        elif how[0] == "pad":
            fp.SetPosition(self.K(0, 0))
            px, py = self.pad_xy(ref, how[1])
            fp.SetPosition(self.K(how[2] - px, how[3] - (py - 0) + 0))
            # contrôle
            qx, qy = self.pad_xy(ref, how[1])
            assert abs(qx - how[2]) < 0.01 and abs(qy - how[3]) < 0.01, (ref, qx, qy)
        elif how[0] == "rect":
            x, y, w, h = how[1]
            fp.SetPosition(self.K(0, 0))
            x0, y0, x1, y1 = self.rect_of(fp, body)
            fp.SetPosition(self.K(x + w / 2 - (x0 + x1) / 2, y + h / 2 - (y0 + y1) / 2))
        self.occupied.append(self.court(ref))

    def court(self, ref):
        fp, body = self.placed[ref][:2]
        if ref == "U3":                 # le contour d'encombrement du module inclut la zone d'antenne
            x0, y0, x1, y1 = self.rect_of(fp, body)
            return x0 - 1.0, y0 - 1.0, x1 + 1.0, y1      # pastilles débordant du corps sur trois côtés
        x0, y0, x1, y1 = carte.courtyard(fp, body)
        return x0, self.D - y1, x1, self.D - y0

    # -- placement automatique --
    def domain(self, ref):
        nets = {p.GetNetname() for p in self.placed[ref][0].Pads() if p.GetNetname()}
        if nets and nets <= RS485_NETS:
            return "rs485"
        if nets and nets <= CAN_NETS:
            return "can"
        return "bt"

    def allowed(self, r, dom):
        if r[0] < 0.6 or r[1] < 0.6 or r[2] > W - 0.6 or r[3] > self.D - 0.6:
            return False
        if self.key == "a":
            if dom in ("rs485", "can"):
                a = (RS485 if dom == "rs485" else CAN)["allowed"]
                if not (r[0] >= a[0] and r[1] >= a[1] and r[2] <= a[2] and r[3] <= a[3]):
                    return False
            else:
                forb = RS485["forbidden"] + CAN["forbidden"] + [(32.7, 49.7, W + 1, self.D + 1)]
                if any(hit(r, f) for f in forb):
                    return False
        else:
            if any(hit(r, f) for f in self.cfg["antennes"]):
                return False
        return not any(hit(r, o) for o in self.occupied)

    def auto_place(self, ref, target, margin=0.2):
        fp = self.placed[ref][0]
        dom = self.domain(ref)
        if isinstance(target, str) and target in ("rs485", "can"):
            a = (RS485 if target == "rs485" else CAN)["allowed"]
            target = ((a[0] + a[2]) / 2, a[3] - 1.5)
        elif isinstance(target, str):
            target = self.xy(self.placed[target][0].GetPosition())
        tx, ty = target
        best = None
        for rot in (0, 90):
            fp.SetOrientationDegrees(rot)
            fp.SetPosition(self.K(0, 0))
            x0, y0, x1, y1 = self.rect_of(fp)
            ox, oy = (x0 + x1) / 2, (y0 + y1) / 2
            hw, hh = (x1 - x0) / 2 + margin, (y1 - y0) / 2 + margin
            found = None
            for radius in range(0, 160):
                cands = set()
                for i in range(-radius, radius + 1):
                    cands |= {(i, -radius), (i, radius), (-radius, i), (radius, i)}
                for i, j in sorted(cands, key=lambda c: c[0] ** 2 + c[1] ** 2):
                    cx, cy = tx + i * 0.25, ty + j * 0.25
                    r = (cx - hw, cy - hh, cx + hw, cy + hh)
                    if self.allowed(r, dom):
                        found = (i * i + j * j, rot, cx - ox, cy - oy, r)
                        break
                if found:
                    break
            if found and (best is None or found[0] < best[0]):
                best = found
        if best is None:
            self.log.append(f"{ref} : aucune place trouvée")
            return
        _d, rot, px, py, r = best
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(self.K(px, py))
        self.occupied.append(r)

    # -- zones --
    def zone(self, netname, layers, poly, prio=0, clearance=0.25, solid=False):
        z = pcbnew.ZONE(self.board)
        ls = pcbnew.LSET()
        for la in layers:
            ls.AddLayer(la)
        z.SetLayerSet(ls)
        z.SetNetCode(self.net(netname).GetNetCode())
        o = z.Outline()
        o.NewOutline()
        for x, y in poly:
            k = self.K(x, y)
            o.Append(k.x, k.y)
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(MM(clearance))
        z.SetMinThickness(MM(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.25))
        z.SetThermalReliefSpokeWidth(MM(0.4))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        self.board.Add(z)
        return z

    def rule_area(self, name, poly, tracks=True, pour=True):
        z = pcbnew.ZONE(self.board)
        z.SetLayerSet(pcbnew.LSET.AllCuMask(4))
        z.SetIsRuleArea(True)
        z.SetZoneName(name)
        z.SetDoNotAllowCopperPour(pour)
        z.SetDoNotAllowTracks(tracks)
        z.SetDoNotAllowVias(tracks)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        o = z.Outline()
        o.NewOutline()
        for x, y in poly:
            k = self.K(x, y)
            o.Append(k.x, k.y)
        self.board.Add(z)
        return z

    def text(self, s, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0, thick=None):
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(s)
        t.SetPosition(self.K(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        t.SetTextThickness(MM(thick or size * 0.15))
        if rot:
            t.SetTextAngle(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
        if layer in (pcbnew.B_SilkS, pcbnew.B_Fab):
            t.SetMirrored(True)
        self.board.Add(t)

    def silk_line(self, a, b, width=0.3, layer=pcbnew.F_SilkS):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(self.K(*a))
        s.SetEnd(self.K(*b))
        s.SetLayer(layer)
        s.SetWidth(MM(width))
        self.board.Add(s)

    # -- construction complète --
    def build(self):
        self.setup()
        cfg = self.cfg
        parts = {r: v for r, v in all_parts().items() if on_board(v[0], self.key)}
        for ref, (base, spec, pins, value, mpn) in parts.items():
            self.add_fp(ref, base, spec, pins, value, mpn)
        for ref, how in cfg["fixes"].items():
            self.place_fixed(ref, how)
        self.ffc_nets()
        todo = [r for r in self.placed if r not in cfg["fixes"]]
        todo.sort(key=lambda r: -self.placed[r][0].GetBoundingBox(False, False).GetArea())
        for ref in todo:
            base = self.placed[ref][2]
            target = cfg["pres"].get(ref, cfg["pres"].get(base))
            if target is None:
                self.log.append(f"{ref} : pas de consigne de placement")
                target = (W / 2, self.D / 2)
            self.auto_place(ref, target)
        if self.key == "b":
            self.usb_escape()
        self.zones_and_marks()

    def ffc_nets(self):
        """J9 : conducteur n = pastille n. J10 (dessous de la carte B) : même réseau à la même abscisse,
        la nappe pliée en C ne se décale pas en x entre les deux cartes."""
        ref = "J9" if self.key == "a" else "J10"
        fp = self.placed[ref][0]
        by_x = {}
        for i, n in enumerate(schema.FFC):
            by_x[round(32.5 - 7.25 + 0.5 * i, 2)] = n
        for p in fp.Pads():
            if p.GetNumber() == "MP":
                p.SetNet(self.net("GND"))
                continue
            x = round(self.xy(p.GetPosition())[0], 2)
            p.SetNet(self.net(by_x[x]))
            if self.key == "a":
                assert schema.FFC[int(p.GetNumber()) - 1] == by_x[x], "J9 : ordre des pastilles inattendu"

    def zones_and_marks(self):
        full = [(-0.5, -0.5), (W + 0.5, -0.5), (W + 0.5, self.D + 0.5), (-0.5, self.D + 0.5)]
        inner = [pcbnew.In1_Cu, pcbnew.In2_Cu]
        allcu = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
        if self.key == "a":
            self.zone("GND", [pcbnew.In1_Cu], LV_A)
            self.zone("+3V3", [pcbnew.In2_Cu], LV_A)
            # Îlots isolés : avant le routage, seulement les deux couches internes. Le routeur pose alors un
            # via par pastille de masse isolée. Le cuivre des faces dessus et dessous est ajouté par finir().
            self.zone("GND_ISO", inner, RS485["inner"], prio=1, clearance=0.3, solid=True)
            self.zone("GND_CAN", inner, CAN["inner"], prio=1, clearance=0.3, solid=True)
            self.rule_area("Isolement RS485", RS485["ring"])
            self.rule_area("Isolement CAN", CAN["ring"])
            self.rule_area("Isolement 230 V", MAINS_RING)
            # fente fraisée sous l'optocoupleur
            sx, y0, y1, sw = SLOT
            r = sw / 2
            self.edge((sx - r, y0 + r), (sx - r, y1 - r))
            self.edge((sx + r, y0 + r), (sx + r, y1 - r))
            self.arc((sx, y1 - r), (sx - r, y1 - r), -180)
            self.arc((sx, y0 + r), (sx + r, y0 + r), -180)
            # marquages
            for (n, _net), lab in zip(sorted(J3_PINS.items(), key=lambda kv: int(kv[0])),
                                      ["A", "B", "TX", "RX", "G", "H", "L", "G", "S+", "S-"]):
                self.text(lab, self.pad_xy("J3", n)[0], 10.65, 0.9)
            self.text("+", self.pad_xy("J1", "1")[0], 10.65, 1.1)
            self.text("-", self.pad_xy("J1", "2")[0], 10.65, 1.1)
            mx, my = MAINS["x"], MAINS["y"]
            for layer in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                self.silk_line((mx - 0.5, self.D - 0.4), (mx - 0.5, my - 0.5), 0.4, layer)
                self.silk_line((mx - 0.5, my - 0.5), (W - 0.4, my - 0.5), 0.4, layer)
            self.text("230 V~", 47.0, 62.2, 1.6)
            self.text("DANGER", 47.0, 59.9, 1.1)
            self.text("N   L", 53.0, 64.6, 1.2)
            self.text("DANGER 230 V~", 52.5, 78.0, 1.6, pcbnew.B_SilkS)
            self.text("TES-HOME Hub DIN A rev " + REV, 10.6, 50.3, 0.8)
            self.text("TES-HOME Hub DIN  carte A  rev " + REV, 17.0, 64.0, 1.1, pcbnew.B_SilkS)
        else:
            self.zone("GND", [pcbnew.In1_Cu], full)
            self.zone("+3V3", [pcbnew.In2_Cu], full)
            for i, (x0, y0, x1, y1) in enumerate(self.cfg["antennes"]):
                self.rule_area(f"Antenne {('S3', 'H2')[i]}", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
            for p in self.placed["J5"][0].Pads():                 # ergots de la prise USB-C : trous non métallisés
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    cx, cy = self.xy(p.GetPosition())
                    r = (max(T(p.GetDrillSize().x), T(p.GetDrillSize().y)) / 2 + 0.33) / math.cos(math.radians(15))
                    self.rule_area("Ergot USB-C", [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
                                                   for a in range(0, 360, 30)], pour=False)
            for cx, cy, dia in self.cfg.get("decoupes", []):      # pas de cuivre sous la tête de l'entretoise
                r = dia / 2 + 0.7
                self.rule_area("Entretoise", [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
                                              for a in range(0, 360, 30)])
            self.text("TES-HOME Hub DIN  carte B  rev " + REV, 34.0, 1.3, 0.9)
            self.text("TES-HOME Hub DIN  carte B  rev " + REV, 32.5, 12.0, 1.2, pcbnew.B_SilkS)
            self.text("J10 : nappe vers carte A", 32.5, 20.0, 1.0, pcbnew.B_SilkS)
        del inner

    def track(self, net, pts, layer=pcbnew.F_Cu, width=0.25, via_end=False):
        for p, q in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.board)
            t.SetStart(self.K(*p))
            t.SetEnd(self.K(*q))
            t.SetWidth(MM(width))
            t.SetLayer(layer)
            t.SetNet(self.net(net))
            self.board.Add(t)
        if via_end:
            v = pcbnew.PCB_VIA(self.board)
            v.SetPosition(self.K(*pts[-1]))
            v.SetWidth(MM(0.6))
            v.SetDrill(MM(0.3))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(self.net(net))
            self.board.Add(v)

    def usb_escape(self):
        """Sortie de la prise USB-C verticale (deux rangées au pas de 0,5 mm), tracée à la main : le routeur
        automatique n'y arrive pas. Chaque signal finit sur un via, d'où le routeur repart."""
        P = lambda n: self.pad_xy("J5", n)                       # noqa: E731
        shells = [self.xy(p.GetPosition()) for p in self.placed["J5"][0].Pads() if p.GetNumber() == "S1"]
        for n in ("A1", "A12", "B1", "B12"):                      # masse : vers l'ergot de blindage voisin
            x, y = P(n)
            sx, sy = min(shells, key=lambda s: (s[0] - x) ** 2 + (s[1] - y) ** 2)
            d = 1 if sy > y else -1
            self.track("GND", [(x, y), (x, y + d * 0.87), (sx, sy)])
        a4, b9, a9, b4 = P("A4"), P("B9"), P("A9"), P("B4")
        ym = (a4[1] + b9[1]) / 2
        self.track("VBUS_USB", [a4, b9])
        self.track("VBUS_USB", [a9, b4])
        self.track("VBUS_USB", [(a4[0], ym), (a9[0], ym)])
        for n, net, dx in (("A5", "CC1", -0.5), ("A6", "USB_D+", 0.0), ("A7", "USB_D−", 0.5)):   # vers le haut
            x, y = P(n)
            self.track(net, [(x, y), (x, y + 0.67), (x + dx, y + 0.67 + abs(dx)), (x + dx, y + 1.77)], via_end=True)
        x, y = P("B7")
        self.track("USB_D−", [(x, y), (x, y - 0.77), (x - 0.25, y - 1.02), (x - 0.25, y - 1.47)], via_end=True)
        x, y = P("B6")
        self.track("USB_D+", [(x, y), (x, y - 2.47)], via_end=True)
        x, y = P("B5")
        self.track("CC2", [(x, y), (x, y - 0.77), (x + 0.25, y - 1.02), (x + 0.25, y - 1.47)], via_end=True)

    def save(self):
        os.makedirs(OUT, exist_ok=True)
        path = os.path.join(OUT, self.cfg["nom"] + ".kicad_pcb")
        pcbnew.SaveBoard(path, self.board)
        write_project(path)
        return path


def hit(r, o):
    return not (r[2] <= o[0] or r[0] >= o[2] or r[3] <= o[1] or r[1] >= o[3])


def write_project(pcb_path):
    """Classes de réseaux et règles : elles vivent dans le fichier .kicad_pro, lu par KiCad à l'ouverture."""
    pro = pcb_path.replace(".kicad_pcb", ".kicad_pro")
    with open(os.path.join(HERE, "..", "kicad", "teshome-hub.kicad_pro"), encoding="utf-8") as f:
        d = json.load(f)
    base = dict(d["net_settings"]["classes"][0])
    classes = [base]
    patterns = []
    for name, (clr, width, via, drill, nets) in NETCLASSES.items():
        c = dict(base, name=name, clearance=clr, track_width=width, via_diameter=via, via_drill=drill)
        classes.append(c)
        patterns += [{"netclass": name, "pattern": n} for n in nets]
    d["net_settings"]["classes"] = classes
    d["net_settings"]["netclass_patterns"] = patterns
    d["meta"]["filename"] = os.path.basename(pro)
    ds = d["board"]["design_settings"]
    ds["drc_exclusions"] = []
    ds["rules"]["min_resolved_spokes"] = 1      # une seule branche de 0,4 mm suffit pour une masse de signal
    ds["rules"]["min_text_height"] = 0.8
    ds["rule_severities"]["lib_footprint_issues"] = "ignore"     # bibliothèques non configurées en ligne de commande
    ds["rule_severities"]["lib_footprint_mismatch"] = "ignore"
    with open(pro, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
    with open(pcb_path.replace(".kicad_pcb", ".kicad_dru"), "w", encoding="utf-8") as f:
        f.write(DRU)


DRU = """(version 1)
# Règles propres à la zone 230 V de la carte A.
(rule "Phase et neutre"
  (condition "(A.NetName == '/AC_N' || A.NetName == 'AC_N') && (B.NetName == 'AC_L' || B.NetName == 'AC_L_IN')")
  (constraint clearance (min 2.5mm)))
(rule "Secteur et basse tension"
  (condition "A.NetClass == 'Secteur' && B.NetClass != 'Secteur'")
  (constraint clearance (min 7.9mm)))
"""


def cles():
    """Cartes à traiter : celles nommées après la commande (a, b), sinon les deux."""
    return [k for k in sys.argv[2:] if k in CARTES] or ["a", "b"]


def placer():
    errs = check_against_schema()
    if errs:
        print("\n".join(errs))
        return 1
    for key in cles():
        b = Builder(key)
        b.build()
        path = b.save()
        print(f"{b.cfg['nom']} : {len(b.placed)} composants, {len(b.nets)} réseaux -> {path}")
        for line in b.log:
            print("  ATTENTION", line)
    return 0


ASCII_NETS = {"USB_D−": "USB_DMINUS"}


def dsn():
    """Copies de routage pour Freerouting : sur la carte A, la zone 230 V est interdite et ses pastilles
    sont sans réseau (ces pistes sont tracées à la main par finir())."""
    rdir = os.path.join(OUT, "routage")
    os.makedirs(rdir, exist_ok=True)
    for key in cles():
        nom = CARTES[key]["nom"]
        board = pcbnew.LoadBoard(os.path.join(OUT, nom + ".kicad_pcb"))
        D = CARTES[key]["D"]
        if key == "a":
            for fp in board.GetFootprints():
                for p in fp.Pads():
                    if p.GetNetname() in MAINS_NETS:
                        p.SetNetCode(0)
            z = pcbnew.ZONE(board)
            z.SetLayerSet(pcbnew.LSET.AllCuMask(4))
            z.SetIsRuleArea(True)
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(True)
            z.SetDoNotAllowCopperPour(True)
            o = z.Outline()
            o.NewOutline()
            for x, y in MAINS_ALL:
                o.Append(MM(x), MM(D - y))
            board.Add(z)
        classes = {board.FindNet(n).GetNetClassName() for n in ("GND",) if board.FindNet(n)}
        ht = board.FindNet("VIN").GetNetClassName() if board.FindNet("VIN") else "-"
        path = os.path.join(rdir, nom + ".dsn")
        ok = pcbnew.ExportSpecctraDSN(board, path)
        txt = open(path, encoding="utf-8").read().replace("(type route)", "(type protect)")   # pistes déjà tracées : figées
        for net, ascii_ in ASCII_NETS.items():      # Freerouting 1.9 bloque à l'ouverture sur un nom de réseau non ASCII
            txt = txt.replace(net, ascii_)
        open(path, "w", encoding="utf-8").write(txt)
        print(nom, "DSN", ok, "classe de GND :", classes, "classe de VIN :", ht)
    return 0


def attach(key, board):
    """Builder posé sur une carte déjà enregistrée (pour ajouter pistes, zones et textes)."""
    b = Builder(key)
    b.board = board
    b.nets = {str(n): board.FindNet(str(n)) for n in board.GetNetsByName().keys() if str(n)}
    for fp in board.GetFootprints():
        b.placed[fp.GetReference()] = (fp, None, None, fp.GetValue(), "", "")
    return b


def mains_tracks(b):
    """Pistes de la zone 230 V, tracées à partir des pastilles. Tout reste à x ≥ 41 et y ≥ 58."""
    def tr(net, pts, layer=pcbnew.F_Cu, width=1.0):
        for p, q in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b.board)
            t.SetStart(b.K(*p))
            t.SetEnd(b.K(*q))
            t.SetWidth(MM(width))
            t.SetLayer(layer)
            t.SetNet(b.net(net))
            b.board.Add(t)

    def P(ref, netname):
        pads = [p for p in b.placed[ref][0].Pads() if p.GetNetname() == netname]
        assert len(pads) == 1, (ref, netname)
        return b.xy(pads[0].GetPosition())

    lin, f_in = P("J8", "AC_L_IN"), P("F4", "AC_L_IN")
    tr("AC_L_IN", [lin, (f_in[0] - 0.5, lin[1]), f_in])
    rv_l, r39 = P("RV1", "AC_L"), P("R39", "AC_L")
    tr("AC_L", [P("F4", "AC_L"), rv_l])
    tr("AC_L", [rv_l, (rv_l[0], r39[1] - 1.6), (r39[0] + 1.6, r39[1]), r39])
    tr("AC_R1", [P("R39", "AC_R1"), P("R40", "AC_R1")])
    tr("AC_R2", [P("R40", "AC_R2"), P("R42", "AC_R2")])
    u1, r42 = P("U13", "AC_OPTO"), P("R42", "AC_OPTO")
    tr("AC_OPTO", [r42, (u1[0] + 1.2, r42[1]), (u1[0] + 1.2, u1[1]), u1], width=0.6)
    u2, n = P("U13", "AC_N"), P("J8", "AC_N")
    tr("AC_N", [u2, (u2[0] + 0.6, n[1]), n], width=0.6)
    rv = P("RV1", "AC_N")
    tr("AC_N", [n, (n[0], rv[1] + (rv[0] - n[0])), rv], layer=pcbnew.B_Cu)
    for fp in b.board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() in MAINS_NETS:
                x, y = b.xy(p.GetPosition())
                assert x >= MAINS["x"] and y >= MAINS["y"], (fp.GetReference(), p.GetNumber(), x, y)
    order = [P("U13", "AC_OPTO")[0], P("R42", "AC_OPTO")[0], P("R42", "AC_R2")[0], P("R40", "AC_R2")[0],
             P("R40", "AC_R1")[0], P("R39", "AC_R1")[0], P("R39", "AC_L")[0]]
    assert order == sorted(order), "chaîne de résistances 230 V dans le désordre"


def drc(board, path):
    pcbnew.WriteDRCReport(board, path, pcbnew.EDA_UNITS_MILLIMETRES, True)
    kinds = {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\[(\w+)\]:", line)
        if m:
            kinds[m.group(1)] = kinds.get(m.group(1), 0) + 1
    return kinds


def import_ses(board, ses_path):
    """Ajoute les pistes et vias de Freerouting. Les pistes déjà présentes (tracées par ce script) sont
    gardées ; un segment identique n'est pas ajouté deux fois."""
    import import_ses as I
    ses = I.parse(open(ses_path, encoding="utf-8").read())
    routes = I.find(ses, "routes")[0]
    res = I.find(routes, "resolution")[0]
    per_mm = float(res[2]) * (1000.0 if res[1] == "um" else 1.0)

    def pt(x, y):
        return pcbnew.VECTOR2I(MM(float(x) / per_mm), MM(-float(y) / per_mm))

    def q(v):                      # au centième de millimètre (décalé de 1 µm : 32,395 ne tombe pas sur l'arrondi)
        return int(round((v + 1000) / 10000.0))

    layers = {board.GetLayerName(i): i for i in range(pcbnew.PCB_LAYER_ID_COUNT)}
    seen = set()
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            seen.add(("via", q(t.GetPosition().x), q(t.GetPosition().y)))
        else:
            k = sorted([(q(t.GetStart().x), q(t.GetStart().y)), (q(t.GetEnd().x), q(t.GetEnd().y))])
            seen.add((t.GetLayer(), tuple(k)))
    n_t = n_v = n_dup = 0
    for netnode in I.find(I.find(routes, "network_out")[0], "net"):
        net = board.FindNet({v: k for k, v in ASCII_NETS.items()}.get(netnode[1], netnode[1]))
        if net is None:
            raise SystemExit(f"réseau inconnu dans la carte : {netnode[1]}")
        for wire in I.find(netnode, "wire"):
            path = I.find(wire, "path")[0]
            layer, width, coords = path[1], float(path[2]), path[3:]
            pts = [pt(coords[i], coords[i + 1]) for i in range(0, len(coords) - 1, 2)]
            for a, b in zip(pts, pts[1:]):
                k = (layers[layer], tuple(sorted([(q(a.x), q(a.y)), (q(b.x), q(b.y))])))
                if k in seen or k[1][0] == k[1][1]:
                    n_dup += 1
                    continue
                seen.add(k)
                tr = pcbnew.PCB_TRACK(board)
                tr.SetStart(a)
                tr.SetEnd(b)
                tr.SetWidth(MM(width / per_mm))
                tr.SetLayer(layers[layer])
                tr.SetNet(net)
                board.Add(tr)
                n_t += 1
        for via in I.find(netnode, "via"):
            m = re.search(r"_(\d+):(\d+)_um", via[1])
            pos = pt(via[2], via[3])
            k = ("via", q(pos.x), q(pos.y))
            if k in seen:
                n_dup += 1
                continue
            seen.add(k)
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pos)
            v.SetWidth(MM(int(m.group(1)) / 1000))
            v.SetDrill(MM(int(m.group(2)) / 1000))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(net)
            board.Add(v)
            n_v += 1
    return n_t, n_v, n_dup


PLANS = ("GND", "+3V3", "GND_ISO", "GND_CAN")      # réseaux portés par un plan ou une zone


def _dseg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def nettoyer(board):
    """Retire ce que le routage laisse d'inutile : segments de longueur nulle, vias reliés sur une seule
    couche (hors plans), bouts de piste qui ne mènent nulle part. Renvoie (segments, vias) retirés."""
    n_t = n_v = 0
    for t in list(board.GetTracks()):
        if t.GetClass() != "PCB_VIA" and (t.GetStart() - t.GetEnd()).EuclideanNorm() < 5000:
            board.Remove(t)
            n_t += 1
    eps = MM(0.02)
    changed = True
    while changed:
        changed = False
        tracks = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA"]
        vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
        pads = list(board.GetPads())

        def touches(pos, net, layer, me=None):
            for p in pads:
                if p.GetNetCode() == net and p.IsOnLayer(layer) and p.HitTest(pos):
                    return True
            for o in tracks:
                if o is me or o.GetNetCode() != net or o.GetLayer() != layer:
                    continue
                a, b = o.GetStart(), o.GetEnd()
                if _dseg(pos.x, pos.y, a.x, a.y, b.x, b.y) < eps:
                    return True
            return False

        for v in vias:
            if v.GetNetname() in PLANS:
                continue
            layers = [ly for ly in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
                      if touches(v.GetPosition(), v.GetNetCode(), ly)]
            if len(layers) < 2:
                board.Remove(v)
                n_v += 1
                changed = True
        vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
        for t in tracks:
            if t.GetNetname() in PLANS:
                continue
            for end in (t.GetStart(), t.GetEnd()):
                ok = touches(end, t.GetNetCode(), t.GetLayer(), me=t) or any(
                    v.GetNetCode() == t.GetNetCode() and (v.GetPosition() - end).EuclideanNorm() < eps for v in vias)
                if not ok:
                    board.Remove(t)
                    n_t += 1
                    changed = True
                    break
    return n_t, n_v


def coudre(b, netname, poly, n=3):
    """Vias de couture dans un îlot isolé : ils relient la zone des quatre couches (sans eux, les couches
    internes et le dessous de l'îlot ne sont reliés à rien). Placés après le routage, là où il reste de la place."""
    board, net = b.board, b.board.FindNet(netname)
    pts = [(T(k.x), T(k.y)) for k in (b.K(x, y) for x, y in poly)]

    def inside(x, y):
        c = False
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                c = not c
        return c

    pads = [(T(p.GetBoundingBox().GetLeft()), T(p.GetBoundingBox().GetTop()), T(p.GetBoundingBox().GetRight()),
             T(p.GetBoundingBox().GetBottom())) for p in board.GetPads()]
    segs, vias = [], []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            vias.append((T(t.GetPosition().x), T(t.GetPosition().y), T(t.GetWidth()) / 2, t.GetNetCode()))
        else:
            segs.append((T(t.GetStart().x), T(t.GetStart().y), T(t.GetEnd().x), T(t.GetEnd().y), T(t.GetWidth()) / 2,
                         t.GetNetCode()))
    r, iso = 0.3, 0.45
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    placed = []
    y = min(ys) + 1.0
    while y < max(ys) - 0.9 and len(placed) < n:
        x = min(xs) + 1.0
        while x < max(xs) - 0.9 and len(placed) < n:
            ok = all(inside(x + dx, y + dy) for dx in (-0.9, 0.9) for dy in (-0.9, 0.9))
            ok = ok and all(not (x0 - r - iso < x < x1 + r + iso and y0 - r - iso < y < y1 + r + iso) for x0, y0, x1, y1 in pads)
            ok = ok and all(_dseg(x, y, a, b_, c, d) > w + r + (0.0 if nc == net.GetNetCode() else iso)
                            for a, b_, c, d, w, nc in segs)
            ok = ok and all(math.hypot(x - vx, y - vy) > vr + r + iso for vx, vy, vr, _nc in vias)
            ok = ok and all(math.hypot(x - px, y - py) > 3.0 for px, py in placed)
            if ok:
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                v.SetWidth(MM(2 * r))
                v.SetDrill(MM(0.3))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(net)
                board.Add(v)
                placed.append((x, y))
            x += 0.5
        y += 0.5
    if len(placed) < 2:
        raise SystemExit(f"pas assez de place pour coudre l'îlot {netname} : {placed}")
    return len(placed)


def finir():
    for key in cles():
        nom = CARTES[key]["nom"]
        pcb = os.path.join(OUT, nom + ".kicad_pcb")
        board = pcbnew.LoadBoard(pcb)
        b = attach(key, board)
        if any(z.GetNetname() == "GND" and z.IsOnLayer(pcbnew.F_Cu) for z in board.Zones()):
            raise SystemExit("finir() a déjà été lancé sur cette carte : relancer placer puis le routage")
        print(nom, "pistes, vias, doublons :", import_ses(board, os.path.join(OUT, "routage", nom + ".ses")))
        full = [(-0.5, -0.5), (W + 0.5, -0.5), (W + 0.5, b.D + 0.5), (-0.5, b.D + 0.5)]
        print(nom, "nettoyage (segments, vias) :", nettoyer(board))
        if key == "a":
            mains_tracks(b)
            outer = [pcbnew.F_Cu, pcbnew.B_Cu]
            b.zone("GND_ISO", outer, RS485["inner"], prio=1, clearance=0.3, solid=True)
            b.zone("GND_CAN", outer, CAN["inner"], prio=1, clearance=0.3, solid=True)
            print(nom, "vias de couture RS485, CAN :", coudre(b, "GND_ISO", RS485["inner"]), coudre(b, "GND_CAN", CAN["inner"]))
            b.zone("GND", [pcbnew.F_Cu, pcbnew.B_Cu], LV_A)
        else:
            b.zone("GND", [pcbnew.F_Cu, pcbnew.B_Cu], full)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        rapport = os.path.join(OUT, nom + "-drc.txt")
        kinds = drc(board, rapport)
        for _tour in range(3):                 # liaisons laissées par Freerouting : petit routeur en grille
            if not kinds.get("unconnected_items"):
                break
            import completer
            print(nom, "liaisons terminées par completer.py :", completer.completer(board, rapport))
            if key == "a":                     # une piste ajoutée peut couper un îlot : vias de couture en plus
                for net_, poly_ in (("GND_ISO", RS485["inner"]), ("GND_CAN", CAN["inner"])):
                    try:
                        coudre(b, net_, poly_, n=12)
                    except SystemExit:          # îlot déjà cousu : plus de place, rien à ajouter
                        pass
            pcbnew.ZONE_FILLER(board).Fill(board.Zones())
            kinds = drc(board, rapport)
            pcbnew.SaveBoard(pcb, board)       # enregistré à chaque tour : rien de perdu si on interrompt
        pcbnew.SaveBoard(pcb, board)
        write_project(pcb)
        kinds = drc(board, rapport)
        print(nom, "DRC :", kinds or "aucune erreur")
    return 0


# ---------------------------------------------------------------------------------------------
# Fichiers de fabrication JLCPCB
# ---------------------------------------------------------------------------------------------
# Rien à poser par JLCPCB : trous, point de test, cavaliers à souder, et la pile de l'horloge (pile au lithium à
# picots : à souder à la main à la réception, les piles ne voyagent pas avec les cartes assemblées).
NON_MONTES = ("H", "TP", "JP", "BT")
GERBER_LAYERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"


def fabrication():
    """Par carte : Gerber + perçages (ZIP), nomenclature et positions au format JLCPCB, vues SVG."""
    parts = all_parts()
    for key in ("a", "b"):
        nom = CARTES[key]["nom"]
        pcb = os.path.join(OUT, nom + ".kicad_pcb")
        board = pcbnew.LoadBoard(pcb)
        if not any(z.GetNetname() == "GND" and z.IsOnLayer(pcbnew.F_Cu) for z in board.Zones()):
            raise SystemExit(f"{nom} n'est pas routée : lancer placer, dsn, Freerouting puis finir")
        out = os.path.join(OUT, "fabrication", nom)
        gdir = os.path.join(out, "gerber")
        os.makedirs(gdir, exist_ok=True)
        for f in os.listdir(gdir):
            os.remove(os.path.join(gdir, f))

        groups, rows, sans_lcsc = {}, [], []
        for fp in board.GetFootprints():
            ref = fp.GetReference()
            if ref.rstrip("0123456789") in NON_MONTES:
                continue
            _base, _spec, _pins, value, mpn = parts[ref]
            name = fp.GetFPID().GetLibItemName().wx_str()
            groups.setdefault((value, name, mpn), []).append(ref)
            p = fp.GetPosition()
            # mêmes coordonnées que les Gerber de KiCad : origine en haut à gauche de la carte, Y négatif vers le bas
            rows.append([ref, f"{T(p.x):.3f}mm", f"{-T(p.y):.3f}mm", "Bottom" if fp.IsFlipped() else "Top",
                         f"{fp.GetOrientationDegrees() % 360:.0f}"])
        with open(os.path.join(out, f"{nom}-bom-jlcpcb.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Comment", "Designator", "Footprint", "Manufacturer Part", "LCSC Part #"])
            for (value, name, mpn), refs in sorted(groups.items(), key=lambda kv: natural(sorted(kv[1], key=natural)[0])):
                if not LCSC.get(mpn):
                    sans_lcsc.append((value, mpn, len(refs)))
                w.writerow([value, ",".join(sorted(refs, key=natural)), name, mpn, LCSC.get(mpn, "")])
        with open(os.path.join(out, f"{nom}-cpl-jlcpcb.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
            w.writerows(sorted(rows, key=lambda r: natural(r[0])))

        run = lambda *a: subprocess.run(["kicad-cli", "pcb", "export", *a], check=True, capture_output=True)
        run("gerbers", "--layers", GERBER_LAYERS, "--subtract-soldermask", "--no-x2", "-o", gdir + "/", pcb)
        run("drill", "--format", "excellon", "--excellon-separate-th", "-o", gdir + "/", pcb)
        zpath = os.path.join(out, f"teshome-hub-din-{nom}-rev{REV}-gerber.zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for n in sorted(os.listdir(gdir)):
                z.write(os.path.join(gdir, n), n)
        for face, layers in (("dessus", "F.Cu,F.SilkS,F.Mask,Edge.Cuts"), ("dessous", "B.Cu,B.SilkS,B.Mask,Edge.Cuts")):
            extra = ["--mirror"] if face == "dessous" else []
            run("svg", "--layers", layers, "--exclude-drawing-sheet", "--page-size-mode", "2", *extra,
                "-o", os.path.join(out, f"{nom}-{face}.svg"), pcb)
        print(f"{nom} : {len(rows)} composants à poser ({sum(r[3] == 'Bottom' for r in rows)} dessous), "
              f"{len(groups)} lignes de nomenclature dont {len(sans_lcsc)} sans numéro LCSC, {os.path.relpath(zpath)}")
    return 0


def implantation():
    """Écrit implantation.json : contour réel (couche Fab) de chaque composant et position des trous.

    Le modèle 3D (hutschiene4m.py) lit ce fichier : il suit donc le placement KiCad sans importer pcbnew.
    """
    data = {}
    for key in ("a", "b"):
        cfg = CARTES[key]
        D = cfg["D"]
        board = pcbnew.LoadBoard(os.path.join(OUT, cfg["nom"] + ".kicad_pcb"))
        pieces = {}
        for fp in board.GetFootprints():
            ref = fp.GetReference()
            if ref.startswith("H"):
                continue
            xs, ys = [], []
            for g in fp.GraphicalItems():
                if g.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab) and g.GetClass() != "FP_TEXT":
                    bb = g.GetBoundingBox()
                    xs += [bb.GetLeft(), bb.GetRight()]
                    ys += [bb.GetTop(), bb.GetBottom()]
            if not xs:
                bb = fp.GetBoundingBox(False, False)
                xs, ys = [bb.GetLeft(), bb.GetRight()], [bb.GetTop(), bb.GetBottom()]
            nums = [(natural("P" + "".join(c for c in q.GetNumber() if c.isdigit())), q.GetPosition().x,
                     q.GetPosition().y) for q in fp.Pads()]
            _n, p1x, p1y = min(nums) if nums else (0, fp.GetPosition().x, fp.GetPosition().y)
            pieces[ref] = {
                "rect": [round(T(min(xs)), 2), round(D - T(max(ys)), 2), round(T(max(xs)), 2), round(D - T(min(ys)), 2)],
                "p1": [round(T(p1x), 2), round(D - T(p1y), 2)],
                "dessous": bool(fp.IsFlipped()), "valeur": fp.GetValue(),
            }
        data[key] = {"largeur": W, "hauteur": D, "trous": {k: list(v) for k, v in cfg["trous"].items()},
                     "decoupes": [list(d) for d in cfg.get("decoupes", [])], "pieces": pieces}
    data["a"]["vis"] = ["H1", "H2", "H3", "H4"]
    data["a"]["entretoises"] = ["H5", "H6", "H7"]
    data["a"]["zone_230V"] = MAINS
    data["a"]["fente"] = {"x": SLOT[0], "y0": SLOT[1], "y1": SLOT[2], "largeur": SLOT[3]}
    data["decalage_y_carte_b"] = B_OFFSET_Y
    path = os.path.join(OUT, "implantation.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(path, {k: len(data[k]["pieces"]) for k in ("a", "b")})
    return 0


def natural(ref):
    head = ref.rstrip("0123456789")
    return head, int(ref[len(head):] or 0)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "placer"
    sys.exit({"placer": placer, "dsn": dsn, "finir": finir, "fabrication": fabrication, "implantation": implantation}[cmd]())
