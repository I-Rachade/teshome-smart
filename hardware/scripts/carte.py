"""
ATTENTION : cette carte correspond à la révision 0.1 du schéma (commit f6e8584). Le schéma est passé en
révision 0.3 (ADC ADS1115, D9, C28) ; ces pièces seront placées sur les cartes de la version rail DIN.

Carte TES-HOME Hub rév. 0.1 dans KiCad : empreintes, réseaux, placement, plans de masse, zones interdites.

Source unique : les feuilles de schema.py (réseaux et passifs) + les tables de brochage ci-dessous
(numéros de broches relevés dans les symboles KiCad et les fiches techniques).
Le script ne route PAS les pistes : le fichier produit est une carte placée, prête pour le routage
(à la main dans KiCad ou avec Freerouting) puis la relecture par un électronicien.

Usage : /usr/bin/python3 hardware/scripts/carte.py   (Python système : il faut le module pcbnew de KiCad 7)
Sorties dans hardware/kicad/ : teshome-hub.kicad_pcb, bom-jlcpcb.csv, cpl-jlcpcb.csv, placement.txt
"""
import csv
import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import schema  # noqa: E402

OUT = os.path.normpath(os.path.join(HERE, "..", "kicad"))
FPL = "/usr/share/kicad/footprints/"
W, D = 100.0, 70.0           # carte, mm ; coordonnées « carte » : origine avant gauche, y vers l'arrière
NOTCH = 7.0
HOLES = [(3.5, 28), (96.5, 20), (45, 66.5), (66, 66.5)]
MM = pcbnew.FromMM


def K(x, y):
    """Coordonnées carte → KiCad (y vers le bas, avant de la carte en bas de l'écran)."""
    return pcbnew.VECTOR2I(MM(x), MM(D - y))


# ---------------------------------------------------------------------------------------------
# Composants actifs et connecteurs : empreinte, rect. de placement (x, y, l, p comme boitier.py),
# rotation, brochage {pastille: réseau}, référence fabricant.
# ---------------------------------------------------------------------------------------------
def rng(a, b, net):
    return {str(i): net for i in range(a, b + 1)}


S3_PINS = {
    "1": "GND", "2": "+3V3", "3": "S3_EN", "4": "RS485_TX", "5": "RS485_RX", "6": "RS485_DE", "7": "H2_EN",
    "8": "H2_BOOT", "10": "H2_RX", "11": "H2_TX", "13": "USB_D−", "14": "USB_D+", "17": "ETH_INT",
    "18": "ETH_CS", "19": "ETH_MOSI", "20": "ETH_SCLK", "21": "ETH_MISO", "22": "ETH_RST", "23": "RTC_INT",
    "24": "LED_G", "25": "LED_B", "27": "BTN_PAIR", "31": "LED_R", "32": "BUZZER", "33": "I2C_SDA",
    "34": "I2C_SCL", "36": "RS232_RX", "37": "RS232_TX", "38": "SPARE_IO2", "39": "VIN_SENSE", "40": "GND",
    "41": "GND",
}
H2_PINS = {"1": "GND", "2": "GND", "3": "+3V3", "8": "H2_EN", "11": "GND", "14": "GND", "23": "H2_BOOT",
           "30": "H2_RX", "31": "H2_TX", **rng(36, 53, "GND")}
W5500_PINS = {
    "1": "ETH_TXN", "2": "ETH_TXP", "5": "ETH_RXN", "6": "ETH_RXP", "10": "EXRES1", "20": "W_TOCAP",
    "22": "W_1V2O", "25": "ETH_LED_LINK", "27": "ETH_LED_ACT", "30": "XTAL25_I", "31": "XTAL25_O",
    "32": "ETH_CS", "33": "ETH_SCLK", "34": "ETH_MISO", "35": "ETH_MOSI", "36": "ETH_INT", "37": "ETH_RST",
    **{p: "+3V3" for p in ("4", "8", "11", "15", "17", "21", "28", "43", "44", "45")},
    **{p: "GND" for p in ("3", "9", "14", "16", "19", "23", "29", "38", "39", "40", "41", "42", "48")},
}
ADM_PINS = {
    **{p: "GND" for p in ("1", "3", "9", "10")}, "2": "+3V3", "8": "+3V3", "4": "RS485_RX", "5": "RS485_DE",
    "6": "RS485_DE", "7": "RS485_TX", **{p: "GND_ISO" for p in ("11", "14", "16", "20")}, "12": "VISO",
    "19": "VISO", "13": "COM_A", "18": "COM_A", "15": "COM_B", "17": "COM_B",
}
MAX_PINS = {"1": "C1P", "2": "VPOS", "3": "C1N", "4": "C2P", "5": "C2N", "6": "VNEG", "10": "GND",
            "11": "RS232_TX", "12": "RS232_RX", "13": "COM232_RX", "14": "COM232_TX", "15": "GND", "16": "+3V3"}
USB_PINS = {**{p: "VBUS_USB" for p in ("A4", "A9", "B4", "B9")}, **{p: "GND" for p in ("A1", "A12", "B1", "B12")},
            "A5": "CC1", "B5": "CC2", "A6": "USB_D+", "B6": "USB_D+", "A7": "USB_D−", "B7": "USB_D−",
            "S1": "GND_CHASSIS"}

# ref: (bibliothèque:empreinte, (x, y, l, p) ou None = placement auto, rotation, brochage, valeur, réf. fabricant)
ACTIVE = {
    "U3": ("RF_Module:ESP32-S3-WROOM-1", (8, 44.5, 18, 25.5), 0, S3_PINS, "ESP32-S3-WROOM-1-N8R2",
           "ESP32-S3-WROOM-1-N8R2"),
    "U4": ("H2", (78.5, 53.4, 13.2, 16.6), 0, H2_PINS, "ESP32-H2-MINI-1", "ESP32-H2-MINI-1-N4"),
    "U5": ("Package_QFP:LQFP-48_7x7mm_P0.5mm", (12, 27, 7, 7), 0, W5500_PINS, "W5500", "W5500"),
    "U6": ("Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm", (29, 28, 12.8, 10.3), "iso", ADM_PINS, "ADM2587E",
           "ADM2587EBRWZ"),
    "U7": ("Package_SO:SOIC-16_3.9x9.9mm_P1.27mm", (51.5, 30, 9.9, 3.9), 90, MAX_PINS, "MAX3232E", "MAX3232EIDR"),
    "U1": ("Package_SO:HSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.1mm", (77, 25, 5, 4), 0,
           {"1": "GND", "2": "VIN", "3": "EN_5V", "4": "RON_5V", "5": "FB_5V", "7": "BST_5V", "8": "SW_5V",
            "9": "GND"}, "LM5164", "LM5164DDAR"),
    "U2": ("Package_SON:WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm", (77, 32, 7, 4), 0,
           {"1": "GND", "2": "+5V", "3": "+5V", "4": "GND", "5": "+3V3", "6": "+3V3", "7": "SW_3V3",
            "8": "PG_3V3", "9": "GND"}, "TPS62162 (3,3 V fixe)", "TPS62162DSGR"),
    "U8": ("Package_TO_SOT_SMD:SOT-23-6", None, 0,
           {"1": "USB_D+", "6": "USB_D+", "2": "GND", "3": "USB_D−", "4": "USB_D−", "5": "VBUS_USB"},
           "USBLC6-2SC6", "USBLC6-2SC6"),
    "U9": ("Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", None, 0,
           {"1": "XTAL32_I", "2": "XTAL32_O", "3": "RTC_INT", "4": "GND", "5": "I2C_SDA", "6": "I2C_SCL",
            "8": "VRTC"}, "PCF85063AT", "PCF85063AT/1"),
    "Q1": ("Package_SO:PowerPAK_SO-8_Single", None, 0, {"1": "VIN", "2": "VIN", "3": "VIN", "4": "Q1_G",
                                                       "5": "VIN_F"}, "Si7489DP", "SI7489DP-T1-E3"),
    "Q2": ("Package_TO_SOT_SMD:SOT-23", None, 0, {"1": "BUZZER", "2": "GND", "3": "BUZ_N"}, "2N7002", "2N7002"),
    "D5": ("Package_TO_SOT_SMD:SOT-23", None, 0, {"1": "COM_A", "2": "COM_B", "3": "GND_ISO"}, "SM712",
           "SM712-02HTG"),
    "D7": ("Package_TO_SOT_SMD:SOT-23", None, 0, {"1": "+3V3", "2": "VBAT", "3": "VRTC"}, "BAT54C", "BAT54C"),
    "D6": ("LED_SMD:LED_RGB_Wuerth-PLCC4_3.2x2.8mm_150141M173100", (50, 56, 2, 2), 0,
           {"1": "+3V3", "2": "LED_RK", "3": "LED_GK", "4": "LED_BK"}, "LED RGB anode commune", "150141M173100"),
    "J1": ("TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
           (68, -1, 10.2, 8), 0, {"1": "VIN_RAW", "2": "GND"}, "Bornier 2 pts 5,08", "MKDS 1,5/2-5,08"),
    "J2": ("Connector_RJ:RJ45_Hanrun_HR911105A_Horizontal", (8, -2, 16, 21), 0,
           {"1": "ETH_TXP", "2": "ETH_TXN", "3": "ETH_RXP", "4": "ETH_TCT", "5": "ETH_RCT", "6": "ETH_RXN",
            "8": "GND_CHASSIS", "9": "ETH_LED_ACT", "10": "LEDA_ACT", "11": "ETH_LED_LINK", "12": "LEDA_LINK",
            "SH": "GND_CHASSIS"}, "RJ45 LAN + transfo", "HR911105A"),
    "J3": ("Connector_RJ:RJ45_Amphenol_54602-x08_Horizontal", (27.5, -2, 16, 21), 0,
           {"3": "A_P34", "4": "B_P34", "5": "A_P56", "6": "B_P56", "8": "GND_ISO"}, "RJ45 FELICITY 485",
           "54602-908LF"),
    "J4": ("Connector_RJ:RJ45_Amphenol_54602-x08_Horizontal", (47, -2, 16, 21), 0,
           {"3": "COM232_TX", "6": "COM232_RX", "4": "GND"}, "RJ45 FELICITY 232", "54602-908LF"),
    "J5": ("Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", (93.0, 27, 7.5, 9), "usb", USB_PINS, "USB-C",
           "TYPE-C-31-M-12"),
    "JP2": ("Connector_PinHeader_2.54mm:PinHeader_2x05_P2.54mm_Vertical", (29, 20.3, 12.7, 5), 90,
            {"1": "COM_A", "3": "COM_A", "5": "COM_B", "7": "COM_B", "2": "A_P34", "4": "A_P56", "6": "B_P34",
             "8": "B_P56", "9": "TERM", "10": "COM_B"}, "Barrette 2×5", "2×5 2,54 mm"),
    "Y1": ("Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", None, 0,
           {"1": "XTAL25_I", "2": "GND", "3": "XTAL25_O", "4": "GND"}, "25 MHz 18 pF", "25 MHz 3225"),
}

# Composant passif → près de quel composant le placer (et dans quelle zone).
NEAR = {
    "F1": "J1", "D1": "J1", "D2": "Q1", "R1": "Q1", "C1": "U1", "R2": "U1", "R3": "U1", "R4": "U1",
    "C2": "U1", "L1": (85.75, 15.75), "R5": "U1", "R6": "U1", "C3": "L1", "D3": "U2", "D4": "J5", "C4": "U2",
    "L2": "U2", "C5": "U2", "R7": "U2", "R8": "U1", "R9": "U3", "C6": "U3",
    "R10": "U3", "C7": "U3", "R11": "U4", "C8": "U4", "R12": "U4", "C9": "U3", "C10": "U4", "TP1": "U3",
    "Y1": "U5", "C11": "U5", "C12": "U5", "R13": "U5", "R14": "J2", "R15": "J2", "R16": "U5", "C13": "U5",
    "R17": "J2", "C14": "J2", "C24": "U5", "C25": "U5", "R31": "U5", "R32": "U5", "FB1": "U5", "C27": "U5",
    "R33": "U5", "R34": "U5", "C26": "U5",
    "R18": "JP2", "R19": "U6", "R20": "U6", "C15": "U6", "C16": "U6", "D5": "JP2",
    "C17": "U7", "C18": "U7", "C19": "U7", "C20": "U7", "C21": "U7",
    "U8": "J5", "R21": "J5", "R22": "J5", "U9": (31, 41), "D7": "BT1", "Y2": "U9", "BT1": (31, 49),
    "C22": "U9", "R23": "U9", "R24": "U9", "R25": "U9", "SW1": (58, 54), "R26": "SW1", "C23": "SW1",
    "SW2": (68, 55), "R27": "D6", "R28": "D6", "R29": "D6", "BZ1": (60, 44), "D8": "BZ1", "R30": "Q2",
    "Q1": "J1", "Q2": "BZ1", "D6": None,
}
FIXED_PASSIVE = {"L1": (79.5, 9.5, 12.5, 12.5), "BT1": (31, 49, 13, 13), "SW1": (58, 54, 6, 6), "SW2": (68, 55, 4, 3),
                 "BZ1": (60, 44, 9, 9)}
ISO_NETS = {"COM_A", "COM_B", "GND_ISO", "VISO", "TERM", "A_P34", "A_P56", "B_P34", "B_P56"}
CATHODE_ON_B = {"D3", "D4", "D8"}     # diodes dont la cathode est sur net_b dans schema.py
MPN = {"F1": "MF-MSMF050-2 (72 V)", "D1": "SMBJ64A", "D2": "BZT52C12", "D3": "PMEG6030EP", "D4": "PMEG6030EP",
       "D8": "1N4148W", "L1": "SRR1260-470M", "Y2": "32,768 kHz 7 pF 2012", "BT1": "CR1220-VCN (support)",
       "SW1": "TL3342", "SW2": "TL3342", "BZ1": "CMT-8504-100-SMT"}


def passive_fp(ref, value):
    v = value.replace(",", ".")
    if ref.startswith("R"):
        return "Resistor_SMD:R_0603_1608Metric"
    if ref.startswith("FB"):
        return "Inductor_SMD:L_0603_1608Metric"
    if ref.startswith("C"):
        if "100 V" in v:
            return "Capacitor_SMD:C_1210_3225Metric"
        if "kV" in v:
            return "Capacitor_SMD:C_1206_3216Metric"
        m = re.match(r"([\d.]+)\s*µF", v)
        if m and float(m.group(1)) >= 4.7:
            return "Capacitor_SMD:C_0805_2012Metric"
        return "Capacitor_SMD:C_0603_1608Metric"
    return {
        "L1": "Inductor_SMD:L_Bourns_SRR1260", "L2": "Inductor_SMD:L_1210_3225Metric",
        "F1": "Fuse:Fuse_1812_4532Metric", "D1": "Diode_SMD:D_SMB", "D2": "Diode_SMD:D_SOD-123",
        "D3": "Diode_SMD:D_SOD-123F", "D4": "Diode_SMD:D_SOD-123F", "D8": "Diode_SMD:D_SOD-123",
        "Y2": "Crystal:Crystal_SMD_2012-2Pin_2.0x1.2mm",
        "BT1": "Battery:Battery_Panasonic_CR1220-VCN_Vertical_CircularHoles",
        "SW1": "Button_Switch_SMD:SW_SPST_TL3342", "SW2": "Button_Switch_SMD:SW_SPST_TL3342",
        "BZ1": "Buzzer_Beeper:MagneticBuzzer_CUI_CMT-8504-100-SMT",
        "TP1": "TestPoint:TestPoint_Pad_D1.0mm",
    }[ref]


def expand(p):
    """« 2× 22 µF » → deux composants ; « 10 µF + 4× 100 nF » → 10 µF puis 4 × 100 nF."""
    parts = []
    for chunk in p.value.split(" + "):
        m = re.match(r"(\d+)×\s*(.+)", chunk.strip())
        n, val = (int(m.group(1)), m.group(2)) if m else (1, chunk.strip())
        parts += [val] * n
    if len(parts) == 1:
        return [(p.ref, parts[0])]
    return [(f"{p.ref}{chr(65 + i)}", v) for i, v in enumerate(parts)]


def passives():
    out = []
    for sh in schema.SHEETS:
        for p in sh["passives"]:
            if p.ref in ACTIVE:
                continue
            for ref, val in expand(p):
                a, b = p.net_a, p.net_b
                if p.ref in CATHODE_ON_B:
                    a, b = b, a
                pins = {"1": a} if b in ("—", "") else {"1": a, "2": b}
                if p.ref == "BZ1":
                    pins = {"1": p.net_a, "2": p.net_b}
                out.append((ref, p.ref, val, passive_fp(p.ref, val), pins))
    return out


# ---------------------------------------------------------------------------------------------
def make_h2():
    """ESP32-H2-MINI-1 : même boîtier que la famille MINI (13,2 × 16,6 mm). Pastilles reprises de
    l'empreinte KiCad ESP32-C6-MINI-1 (bibliothèque officielle, version de développement).
    À comparer au dessin de la fiche ESP32-H2-MINI-1 avant fabrication."""
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID("TESHOME", "ESP32-H2-MINI-1"))

    def pad(num, x, y, w, h, rot=0):
        p = pcbnew.PAD(fp)
        p.SetNumber(num)
        p.SetShape(pcbnew.PAD_SHAPE_RECT)
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetLayerSet(p.SMDMask())
        p.SetSize(pcbnew.VECTOR2I(MM(w), MM(h)))
        p.SetPos0(pcbnew.VECTOR2I(MM(x), MM(y)))
        p.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        if rot:
            p.SetOrientationDegrees(rot)
        fp.Add(p)

    for i in range(11):                       # 1–11 côté gauche, 25–35 côté droit
        pad(str(1 + i), -5.9, -4 + 0.8 * i, 0.8, 0.4)
        pad(str(35 - i), 5.9, -4 + 0.8 * i, 0.8, 0.4)
    for i in range(13):                       # 12–24 en bas, 36–48 en haut
        pad(str(12 + i), -4.8 + 0.8 * i, 4.9, 0.8, 0.4, 90)
        pad(str(48 - i), -4.8 + 0.8 * i, -4.9, 0.8, 0.4, 90)
    for x in (-1.975, 0, 1.975):
        for y in (-1.975, 0, 1.975):
            pad("49", x, y, 1.45, 1.45)
    for num, x, y in (("50", 5.95, -4.95), ("51", 5.95, 4.95), ("52", -5.95, 4.95), ("53", -5.95, -4.95)):
        pad(num, x, y, 0.7, 0.7)
    for layer, (x0, y0, x1, y1) in ((pcbnew.F_CrtYd, (-6.85, -11.4, 6.85, 5.7)),
                                    (pcbnew.F_Fab, (-6.6, -11.15, 6.6, 5.45)),
                                    (pcbnew.F_SilkS, (-6.75, -11.3, 6.75, 5.6))):
        r = pcbnew.FP_SHAPE(fp, pcbnew.SHAPE_T_RECT)
        r.SetStart0(pcbnew.VECTOR2I(MM(x0), MM(y0)))
        r.SetEnd0(pcbnew.VECTOR2I(MM(x1), MM(y1)))
        r.SetDrawCoord()
        r.SetLayer(layer)
        r.SetWidth(MM(0.05 if layer != pcbnew.F_SilkS else 0.12))
        fp.Add(r)
    return fp, (-6.6, -11.15, 6.6, 5.45)


def load(spec):
    if spec == "H2":
        return make_h2()
    lib, name = spec.split(":")
    fp = pcbnew.FootprintLoad(FPL + lib + ".pretty", name)
    if fp is None:
        raise SystemExit(f"empreinte introuvable : {spec}")
    if name == "ESP32-S3-WROOM-1":
        return fp, (-9.0, -12.25, 9.0, 13.25)   # corps du module (antenne en haut)
    return fp, None


def body_box(fp, body):
    """Rectangle du corps en coordonnées KiCad absolues (mm)."""
    if body is not None:
        pos = fp.GetPosition()
        x0, y0, x1, y1 = body
        ang = fp.GetOrientationDegrees() % 360
        if ang not in (0, 0.0):
            raise SystemExit("corps fixe seulement sans rotation")
        px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
        return px + x0, py + y0, px + x1, py + y1
    bb = fp.GetBoundingBox(False, False)
    return pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())


def courtyard(fp, body):
    """Rectangle englobant de la zone d'encombrement (courtyard) ou, à défaut, du corps, en mm KiCad."""
    fp.BuildCourtyardCaches()
    poly = fp.GetCourtyard(pcbnew.F_CrtYd)
    if poly.OutlineCount():
        bb = poly.BBox()
        return (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()),
                pcbnew.ToMM(bb.GetBottom()))
    return tuple(v + m for v, m in zip(body_box(fp, body), (-0.25, -0.25, 0.25, 0.25)))


def main():
    os.makedirs(OUT, exist_ok=True)
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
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

    nets = {}

    def net(name):
        if name not in nets:
            n = pcbnew.NETINFO_ITEM(board, name)
            board.Add(n)
            nets[name] = n
        return nets[name]

    # --- Contour avec coins découpés ---
    pts = [(NOTCH, 0), (W - NOTCH, 0), (W - NOTCH, NOTCH), (W, NOTCH), (W, D - NOTCH), (W - NOTCH, D - NOTCH),
           (W - NOTCH, D), (NOTCH, D), (NOTCH, D - NOTCH), (0, D - NOTCH), (0, NOTCH), (NOTCH, NOTCH)]
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(K(*a))
        s.SetEnd(K(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        board.Add(s)

    occupied = []          # rectangles KiCad (x0, y0, x1, y1) déjà pris
    for hx, hy in HOLES:
        fp = pcbnew.FootprintLoad(FPL + "MountingHole.pretty", "MountingHole_3.2mm_M3")
        fp.SetReference(f"H{HOLES.index((hx, hy)) + 1}")
        fp.SetPosition(K(hx, hy))
        board.Add(fp)
        k = K(hx, hy)
        cx, cy = pcbnew.ToMM(k.x), pcbnew.ToMM(k.y)
        occupied.append((cx - 3.6, cy - 3.6, cx + 3.6, cy + 3.6))
    for cx, cy in ((0, 0), (W - NOTCH, 0), (0, D - NOTCH), (W - NOTCH, D - NOTCH)):
        occupied.append((cx - 0.5, cy - 0.5, cx + NOTCH + 0.5, cy + NOTCH + 0.5))

    # Zones antennes : rien devant ni sous l'antenne des modules (S3 : 6,5 mm ; H2 : 5,5 mm), jusqu'au bord.
    antennas = [(3, 0, 31, 6.0), (73.5, 0, 93.0, 5.6)]   # en coordonnées KiCad (x0, y0, x1, y1)
    occupied += [(x0, y0, x1, y1 + 0.3) for x0, y0, x1, y1 in antennas]

    # Zone isolée RS485 : côté bus de l'ADM2587E, barrette JP2, RJ45 Felicity 485.
    ISO = (26.6, D - 33.15, 46.3, D + 1)   # KiCad

    placed = {}
    log = []

    def add_fp(ref, spec, value, pins, mpn):
        fp, body = load(spec)
        fp.SetReference(ref)
        fp.SetValue(value)
        rt = fp.Reference()
        rt.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8)))
        rt.SetTextThickness(MM(0.12))
        fp.Value().SetVisible(False)
        for p in fp.Pads():
            n = pins.get(p.GetNumber())
            if n:
                p.SetNet(net(n))
        board.Add(fp)
        placed[ref] = (fp, body, value, mpn, spec)
        unused = set(pins) - {p.GetNumber() for p in fp.Pads()}
        if unused:
            raise SystemExit(f"{ref} : broches absentes de l'empreinte {sorted(unused)}")
        return fp, body

    def put_rect(fp, body, rect):
        """Centre le corps de l'empreinte sur le rectangle (coordonnées carte)."""
        x, y, w, d = rect
        tx, ty = x + w / 2, y + d / 2
        fp.SetPosition(K(tx, ty))
        bx0, by0, bx1, by1 = body_box(fp, body)
        k = K(tx, ty)
        dx = pcbnew.ToMM(k.x) - (bx0 + bx1) / 2
        dy = pcbnew.ToMM(k.y) - (by0 + by1) / 2
        fp.SetPosition(pcbnew.VECTOR2I(fp.GetPosition().x + MM(dx), fp.GetPosition().y + MM(dy)))

    # --- Actifs et connecteurs ---
    for ref, (spec, rect, rot, pins, value, mpn) in ACTIVE.items():
        fp, body = add_fp(ref, spec, value, pins, mpn)
        if rot == "iso":       # pastilles 11–20 (côté isolé) vers l'avant de la carte
            for r in (90, 270):
                fp.SetOrientationDegrees(r)
                p11 = [p for p in fp.Pads() if p.GetNumber() == "11"][0]
                if p11.GetPosition().y > fp.GetPosition().y:
                    break
        elif rot == "usb":     # ouverture de la prise vers le bord droit
            for r in (90, 270):
                fp.SetOrientationDegrees(r)
                a1 = [p for p in fp.Pads() if p.GetNumber() == "A1"][0]
                if a1.GetPosition().x < fp.GetPosition().x:
                    break
        elif rot:
            fp.SetOrientationDegrees(rot)
        if rect:
            put_rect(fp, body, rect)
            occupied.append(courtyard(fp, body))

    # --- Passifs ---
    for ref, base, val, spec, pins in passives():
        fp, body = add_fp(ref, spec, val, pins, MPN.get(base, ""))
        if base in FIXED_PASSIVE:
            put_rect(fp, body, FIXED_PASSIVE[base])
            occupied.append(courtyard(fp, body))

    def auto_place(ref):
        fp, body, *_ = placed[ref]
        base = re.sub(r"[A-H]$", "", ref) if ref not in ACTIVE else ref
        target = NEAR.get(base, NEAR.get(ref))
        if isinstance(target, tuple):
            k = K(*target)
            tx, ty = pcbnew.ToMM(k.x), pcbnew.ToMM(k.y)
        elif target in placed:
            p = placed[target][0].GetPosition()
            tx, ty = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
        else:
            tx, ty = W / 2, D / 2
        iso = any(p.GetNetname() in ISO_NETS for p in fp.Pads() if p.GetNetname()) and \
            not any(p.GetNetname() in ("GND", "+3V3") for p in fp.Pads())
        for rot in (0, 90):
            fp.SetOrientationDegrees(rot)
            if try_place(fp, body, tx, ty, iso):
                return True
        fp.SetOrientationDegrees(0)
        log.append(f"{ref} : aucune place trouvée")
        return False

    def try_place(fp, body, tx, ty, iso):
        bx0, by0, bx1, by1 = body_box(fp, body)
        pos = fp.GetPosition()
        ox, oy = (bx0 + bx1) / 2 - pcbnew.ToMM(pos.x), (by0 + by1) / 2 - pcbnew.ToMM(pos.y)
        hw, hh = (bx1 - bx0) / 2 + 0.15, (by1 - by0) / 2 + 0.15
        step = 0.5
        for radius in range(0, 120):
            cands = []
            for i in range(-radius, radius + 1):
                for j in (-radius, radius):
                    cands += [(i, j), (j, i)]
            cands.sort(key=lambda c: c[0] ** 2 + c[1] ** 2)
            for i, j in cands:
                cx, cy = tx + i * step, ty + j * step
                r = (cx - hw, cy - hh, cx + hw, cy + hh)
                if r[0] < 0.6 or r[1] < 0.6 or r[2] > W - 0.6 or r[3] > D - 0.6:
                    continue
                inside_iso = r[0] >= ISO[0] and r[2] <= ISO[2] and r[1] >= ISO[1]
                touches_iso = not (r[2] <= ISO[0] - 1 or r[0] >= ISO[2] + 1 or r[3] <= ISO[1] - 1)
                if iso and not inside_iso:
                    continue
                if not iso and touches_iso:
                    continue
                if any(not (r[2] <= o[0] or r[0] >= o[2] or r[3] <= o[1] or r[1] >= o[3]) for o in occupied):
                    continue
                fp.SetPosition(pcbnew.VECTOR2I(MM(cx - ox), MM(cy - oy)))
                occupied.append(r)
                return True
        return False

    def area(ref):
        bb = placed[ref][0].GetBoundingBox(False, False)
        return bb.GetWidth() * bb.GetHeight()

    order = [r for r in placed if placed[r][0].GetPosition() == pcbnew.VECTOR2I(0, 0)]
    order.sort(key=area, reverse=True)       # les plus gros d'abord
    for ref in order:
        auto_place(ref)

    # --- Plans de cuivre ---
    def zone(netname, layers, poly, prio=0, clearance=0.3):
        z = pcbnew.ZONE(board)
        ls = pcbnew.LSET()
        for la in layers:
            ls.AddLayer(la)
        z.SetLayerSet(ls)
        z.SetNetCode(net(netname).GetNetCode())
        o = z.Outline()
        o.NewOutline()
        for x, y in poly:
            o.Append(MM(x), MM(y))
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(MM(clearance))
        z.SetMinThickness(MM(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        board.Add(z)
        return z

    full = [(0, 0), (W, 0), (W, D), (0, D)]
    iso_poly = [(ISO[0], ISO[1]), (ISO[2], ISO[1]), (ISO[2], D), (ISO[0], D)]
    zone("GND", [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.B_Cu], full, 0)
    zone("+3V3", [pcbnew.In2_Cu], full, 0)
    zone("GND_ISO", [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu], iso_poly, 1, clearance=1.0)

    def rule_area(name, poly, footprints=True):
        z = pcbnew.ZONE(board)
        z.SetLayerSet(pcbnew.LSET.AllCuMask(4))
        z.SetIsRuleArea(True)
        z.SetZoneName(name)
        z.SetDoNotAllowCopperPour(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(footprints)
        o = z.Outline()
        o.NewOutline()
        for x, y in poly:
            o.Append(MM(x), MM(y))
        board.Add(z)

    for i, (x0, y0, x1, y1) in enumerate(antennas):
        rule_area(f"Antenne {('S3', 'H2')[i]}", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], footprints=False)
    # Saignée d'isolation sous l'ADM2587E (aucun cuivre entre côté logique et côté bus)
    u6 = placed["U6"][0].GetPosition()
    ux, uy = pcbnew.ToMM(u6.x), pcbnew.ToMM(u6.y)
    rule_area("Isolation ADM2587E", [(ISO[0] - 0.01, uy - 1.0), (ISO[2], uy - 1.0), (ISO[2], uy + 1.0),
                                     (ISO[0] - 0.01, uy + 1.0)], footprints=False)

    # Remplissage des zones : touche B dans KiCad (le remplissage en script plante avec KiCad 7 sans projet).

    path = os.path.join(OUT, "teshome-hub.kicad_pcb")
    pcbnew.SaveBoard(path, board)

    # --- Nomenclature et positions au format JLCPCB ---
    groups = {}
    for ref, (fp, body, value, mpn, spec) in placed.items():
        key = (value, spec.split(":")[-1] if spec != "H2" else "ESP32-H2-MINI-1", mpn)
        groups.setdefault(key, []).append(ref)
    with open(os.path.join(OUT, "bom-jlcpcb.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "Manufacturer Part", "LCSC Part #", "Quantité"])
        for (value, footprint, mpn), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
            lcsc = "C2913204" if mpn == "ESP32-S3-WROOM-1-N8R2" else ""
            w.writerow([value, ",".join(sorted(refs)), footprint, mpn, lcsc, len(refs)])
    with open(os.path.join(OUT, "cpl-jlcpcb.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for ref, (fp, *_rest) in sorted(placed.items()):
            p = fp.GetPosition()
            w.writerow([ref, f"{pcbnew.ToMM(p.x):.3f}mm", f"{D - pcbnew.ToMM(p.y):.3f}mm", "Top",
                        f"{fp.GetOrientationDegrees() % 360:.0f}"])

    with open(os.path.join(OUT, "placement.txt"), "w", encoding="utf-8") as f:
        f.write(f"{len(placed)} composants, {len(nets)} réseaux\n")
        f.write("\n".join(log) + "\n")
    print(f"{len(placed)} composants, {len(nets)} réseaux -> {path}")
    for line in log:
        print("ATTENTION", line)


if __name__ == "__main__":
    main()
