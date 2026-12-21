#!/usr/bin/env python3
"""Plans cotés des découpes et du marquage pour le boîtier Shiny Enclosure LK-DR03 (88 × 72 × 59 mm).

Les cotes du boîtier (72 × 87,5 × 58,7 ; façade 68 × 43 ; fente 57,1 × 5,5 ; paroi 2) viennent du plan
publié par le vendeur. Les autres lignes du boîtier (gradins, plan de la carte) sont relevées à la règle
sur ce même plan : elles servent seulement au dessin et ne sont pas cotées.
Les positions des découpes viennent de hardware/kicad-din/implantation.json, cartes centrées dans le boîtier.

Sortie : hardware/boitier-lk-dr03/*.svg, *.png, et un PDF de cinq feuilles.
Rév. B (21/12/2026) : cartes rév. 0.4 sur entretoises de 6 mm, feuille 5 (perçage du fond, colonnettes).
"""
import json
import pathlib

import cairosvg

RACINE = pathlib.Path(__file__).resolve().parents[1]
IMPL = json.loads((RACINE / "kicad-din" / "implantation.json").read_text())
SORTIE = RACINE / "boitier-lk-dr03"
REV = "B"
DATE = "2026-12-21"

# --- Boîtier, d'après le plan du vendeur -------------------------------------------------------------
W, H, D = 72.0, 87.5, 58.7           # cotés par le vendeur
NEZ_W, NEZ_H = 68.0, 43.0            # cotés par le vendeur
FENTE_W, FENTE_H = 57.1, 5.5         # cotés par le vendeur
# relevés à la règle sur le plan du vendeur (approximatifs, non cotés sur nos feuilles)
GRADIN2_Y = 13.1                     # début du 2e gradin, depuis chaque extrémité
FENTE_Y = 2.5                        # bord de la fente, depuis l'extrémité
Z_DOS, Z_G1, Z_G2 = 4.1, 30.2, 49.4  # dos du socle, dessus du 1er gradin, dessus du 2e gradin
Z_CARTE = 13.7                       # dessus de la carte A : fond 6,1 + entretoises 6 mm + carte 1,6 (rév. 0.4)
Z_TOIT1 = 28.2                       # dessous du toit du 1er gradin

# --- Cartes, centrées dans le boîtier ---------------------------------------------------------------
A, B = IMPL["a"], IMPL["b"]
XA = A["largeur"] / 2                # axe du boîtier en x carte : 32,5
JEU = 0.3


def cx(x):
    """x carte -> x depuis l'axe vertical du boîtier."""
    return round(x - XA, 2)


def piece(carte, ref):
    return IMPL[carte]["pieces"][ref]


def centre_b(ref):
    x0, y0, x1, y1 = piece("b", ref)["rect"]
    return round((x0 + x1) / 2 - B["largeur"] / 2, 2), round((y0 + y1) / 2 - B["hauteur"] / 2, 2)


# Ouvertures de façade : (repère, désignation, forme, x, y) depuis le centre de la façade
FACADE = [
    ("F1", "Status LED (light pipe)", ("rond", 3.1), *centre_b("D6")),
    ("F2", "Grid LED (light pipe)", ("rond", 3.1), *centre_b("D13")),
    ("F3", "Pairing push button", ("rond", 5.2), *centre_b("SW1")),
    ("F4", "Reset pin hole", ("rond", 2.0), *centre_b("SW2")),
    ("F5", "USB-C plug opening", ("rect", 13.0, 7.0, 1.5), *centre_b("J5")),
]

# Bornes : x depuis l'axe, d'après la broche 1 et le pas
J1X = [cx(piece("a", "J1")["p1"][0] + 3.5 * i) for i in range(2)]
J3X = [cx(piece("a", "J3")["p1"][0] + 3.5 * i) for i in range(10)]
J8L = cx(piece("a", "J8")["p1"][0])
J8N = round(J8L - 5.08, 2)
BROCHES_BAS = list(zip(J1X + J3X, ["+", "−", "A", "B", "TX", "RX", "G", "H", "L", "G", "S+", "S−"]))
GROUPES_BAS = [("LAN", None), ("10–60 V", J1X), ("RS485", J3X[0:2]), ("RS232", J3X[2:5]),
               ("CAN", J3X[5:8]), ("SHUNT", J3X[8:10])]
RJ = [cx(v) for v in (piece("a", "J2")["rect"][0], piece("a", "J2")["rect"][2])]
T2 = [cx(v) for v in (piece("a", "J1")["rect"][0], piece("a", "J1")["rect"][2])]
T10 = [cx(v) for v in (piece("a", "J3")["rect"][0], piece("a", "J3")["rect"][2])]
SEC = [cx(v) for v in (piece("a", "J8")["rect"][0], piece("a", "J8")["rect"][2])]
BAS = (round(RJ[0] - JEU, 2), round(T10[1] + JEU, 2))      # ouverture unique côté basse tension
HAUT = (round(SEC[0] - JEU, 2), round(SEC[1] + JEU, 2))    # ouverture côté 230 V

# Marquage de façade : (texte, x, y, hauteur de capitale, gras)
MARQUAGE = [
    ("TES-HOME", 0, 10.0, 4.5, True), ("SMART HUB", 0, 3.6, 2.2, False),
    ("ÉTAT", FACADE[0][3], -4.6, 1.8, False), ("SECTEUR", FACADE[1][3], -4.6, 1.8, False),
    ("APPAIRAGE", 0, -8.0, 1.6, False), ("RESET", FACADE[3][3] + 6.4, FACADE[3][4], 1.6, False),
    ("USB-C", FACADE[4][3], -9.8, 1.6, False),
]

NOIR, GRIS, ROUGE, BLEU = "#111", "#888", "#c8102e", "#0b5cad"
POLICE = "DejaVu Sans"


class Feuille:
    def __init__(self, largeur, hauteur, titre, numero):
        self.w, self.h = largeur, hauteur
        self.e = [f'<rect width="{largeur}" height="{hauteur}" fill="#fff"/>',
                  f'<rect x="6" y="6" width="{largeur - 12}" height="{hauteur - 12}" fill="none" stroke="{NOIR}" '
                  f'stroke-width="0.35"/>']
        self.texte(10, 13.5, "TES-HOME Smart Hub: customisation of DIN-rail enclosure LK-DR03", 4.0, gras=True)
        self.texte(10, 19.5, titre, 3.1)
        self.texte(10, hauteur - 9, f"Sheet {numero}/5   Rev {REV}   {DATE}   Dimensions in mm, general tolerance ±0.2",
                   2.8)
        self.texte(largeur - 10, hauteur - (9 if largeur > 250 else 14),
                   "PRELIMINARY: do not machine before our written approval", 2.8, ancre="end", couleur=ROUGE,
                   gras=True)

    def add(self, s):
        self.e.append(s)

    def texte(self, x, y, t, taille=3.0, ancre="start", couleur=NOIR, gras=False, rot=None, italique=False):
        t = t.replace("&", "&amp;").replace("<", "&lt;")
        tr = f' transform="rotate({rot} {x} {y})"' if rot is not None else ""
        self.add(f'<text x="{x:.2f}" y="{y:.2f}" font-family="{POLICE}" font-size="{taille}" text-anchor="{ancre}" '
                 f'fill="{couleur}"{" font-weight=\"bold\"" if gras else ""}'
                 f'{" font-style=\"italic\"" if italique else ""}{tr}>{t}</text>')

    def ligne(self, x1, y1, x2, y2, couleur=NOIR, ep=0.35, tirets=None):
        d = f' stroke-dasharray="{tirets}"' if tirets else ""
        self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{couleur}" '
                 f'stroke-width="{ep}"{d}/>')

    def rect(self, x, y, w, h, couleur=NOIR, ep=0.35, fond="none", r=0, tirets=None, opacite=1.0):
        d = f' stroke-dasharray="{tirets}"' if tirets else ""
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r:.2f}" fill="{fond}" '
                 f'fill-opacity="{opacite}" stroke="{couleur}" stroke-width="{ep}"{d}/>')

    def cercle(self, x, y, r, couleur=NOIR, ep=0.35, fond="none"):
        self.add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fond}" stroke="{couleur}" '
                 f'stroke-width="{ep}"/>')

    def fleche(self, x, y, dx, dy, couleur=BLEU):
        n = (dx * dx + dy * dy) ** 0.5
        ux, uy = dx / n, dy / n
        a, l = 0.7, 2.4
        self.add(f'<polygon points="{x:.2f},{y:.2f} {x - ux * l - uy * a:.2f},{y - uy * l + ux * a:.2f} '
                 f'{x - ux * l + uy * a:.2f},{y - uy * l - ux * a:.2f}" fill="{couleur}"/>')

    def cote_h(self, x1, x2, y, texte, y_rappel=None, couleur=BLEU, dessus=True):
        """Cote horizontale entre x1 et x2 à la hauteur y, lignes de rappel depuis y_rappel."""
        if y_rappel is not None:
            for x in (x1, x2):
                self.ligne(x, y_rappel, x, y + (1.2 if y > y_rappel else -1.2), couleur, 0.18)
        self.ligne(x1, y, x2, y, couleur, 0.25)
        self.fleche(x1, y, -1, 0, couleur)
        self.fleche(x2, y, 1, 0, couleur)
        self.texte((x1 + x2) / 2, y - 1.0 if dessus else y + 3.3, texte, 3.0, "middle", couleur)

    def cote_v(self, y1, y2, x, texte, x_rappel=None, couleur=BLEU):
        if x_rappel is not None:
            for y in (y1, y2):
                self.ligne(x_rappel, y, x + (1.2 if x > x_rappel else -1.2), y, couleur, 0.18)
        self.ligne(x, y1, x, y2, couleur, 0.25)
        self.fleche(x, y1, 0, -1, couleur)
        self.fleche(x, y2, 0, 1, couleur)
        self.texte(x - 1.0, (y1 + y2) / 2, texte, 3.0, "middle", couleur, rot=-90)

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}mm" height="{self.h}mm" '
                f'viewBox="0 0 {self.w} {self.h}">' + "".join(self.e) + "</svg>")


def facade(f, ox, oy, k, marquage=False, cotes=True):
    """Vue de face à l'échelle k ; (ox, oy) = centre de la façade sur la feuille."""
    def X(x):
        return ox + x * k

    def Y(y):
        return oy - y * k

    f.rect(X(-W / 2), Y(H / 2), W * k, H * k, r=0.8 * k)
    for s in (1, -1):                                   # gradins et fentes existantes
        y = s * (H / 2 - GRADIN2_Y)
        f.ligne(X(-W / 2), Y(y), X(W / 2), Y(y), NOIR, 0.25)
        y0 = s * (H / 2 - FENTE_Y)
        y1 = s * (H / 2 - FENTE_Y - FENTE_H)
        f.rect(X(-FENTE_W / 2), Y(max(y0, y1)), FENTE_W * k, FENTE_H * k, GRIS, 0.25, tirets="1.2 0.8")
    f.rect(X(-NEZ_W / 2), Y(NEZ_H / 2), NEZ_W * k, NEZ_H * k, NOIR, 0.45, r=0.8 * k)
    if not marquage:
        f.texte(X(0), Y(H / 2 - FENTE_Y - FENTE_H / 2) + 1, "existing slot 57.1 × 5.5 (your drawing)", 2.6, "middle",
                GRIS)
        f.texte(X(0), Y(-(H / 2 - FENTE_Y - FENTE_H / 2)) + 1, "existing slot 57.1 × 5.5 (your drawing)", 2.6,
                "middle", GRIS)
        f.ligne(X(-NEZ_W / 2 - 3), Y(0), X(NEZ_W / 2 + 3), Y(0), GRIS, 0.18, "6 1.5 1 1.5")
        f.ligne(X(0), Y(NEZ_H / 2 + 3), X(0), Y(-NEZ_H / 2 - 3), GRIS, 0.18, "6 1.5 1 1.5")
    for rep, nom, forme, x, y in FACADE:
        coul = ROUGE if not marquage else NOIR
        if forme[0] == "rond":
            f.cercle(X(x), Y(y), forme[1] / 2 * k, coul, 0.5, "#fde8ec" if not marquage else "#ddd")
        else:
            _, lw, lh, r = forme
            f.rect(X(x - lw / 2), Y(y + lh / 2), lw * k, lh * k, coul, 0.5, "#fde8ec" if not marquage else "#ddd",
                   r * k)
        if not marquage:
            dx = 3.2 if forme[0] == "rond" else forme[1] / 2 + 0.8
            f.texte(X(x + dx) if rep != "F2" else X(x - dx), Y(y) - 2.2, rep, 3.4,
                    "start" if rep != "F2" else "end", ROUGE, True)
    if marquage:
        for t, x, y, cap, gras in MARQUAGE:
            f.texte(X(x), Y(y - cap / 2), t, cap / 0.729 * k, "middle", NOIR, gras)
        # repères des bornes sur les deux gradins
        ypin = -(H / 2 - 10.65)
        ygrp = -(H / 2 - 17.4)
        for x, t in BROCHES_BAS:
            f.texte(X(x), Y(ypin - 0.7), t, 1.4 / 0.729 * k, "middle")
        f.texte(X((RJ[0] + RJ[1]) / 2), Y(ygrp - 0.8), "LAN", 1.6 / 0.729 * k, "middle")
        for t, xs in GROUPES_BAS[1:]:
            f.texte(X((xs[0] + xs[-1]) / 2), Y(ygrp - 0.8), t, 1.6 / 0.729 * k, "middle")
            f.ligne(X(xs[0] - 1.2), Y(ygrp - 1.6), X(xs[-1] + 1.2), Y(ygrp - 1.6), NOIR, 0.15 * k)
        f.texte(X(J8N), Y(-ypin - 0.7), "N", 1.4 / 0.729 * k, "middle")
        f.texte(X(J8L), Y(-ypin - 0.7), "L", 1.4 / 0.729 * k, "middle")
        f.texte(X((J8N + J8L) / 2), Y(-ygrp - 0.8), "SECTEUR 230 V~", 1.6 / 0.729 * k, "middle")
    if cotes:
        f.cote_h(X(-W / 2), X(W / 2), Y(H / 2) - 9, "72 (your drawing)", Y(H / 2), GRIS)
        f.cote_v(Y(H / 2), Y(-H / 2), X(-W / 2) - 9, "87.5 (your drawing)", X(-W / 2), GRIS)
        f.cote_h(X(-NEZ_W / 2), X(NEZ_W / 2), Y(NEZ_H / 2) + 6, "front panel 68 × 43 (your drawing)", None, GRIS,
                 dessus=False)
    f.texte(X(0), Y(H / 2) - 16, "TOP END: mains terminal 230 V", 3.0, "middle", GRIS, italique=True)
    f.texte(X(0), Y(-H / 2) + 6, "BOTTOM END: LAN and low-voltage terminals", 3.0, "middle", GRIS, italique=True)


def feuille_facade():
    f = Feuille(210, 297, "Front panel: five openings. Front view, device on the rail, mains terminal on top.", 1)
    k = 2.0
    ox, oy = 105, 132
    facade(f, ox, oy, k)
    # cotes graphiques depuis les axes de la façade
    def X(x):
        return ox + x * k

    def Y(y):
        return oy - y * k
    ybas = Y(-H / 2) + 14
    for i, (rep, nom, forme, x, y) in enumerate(FACADE):
        pass
    # tableau
    y0 = 240
    f.texte(14, y0 - 5, "Positions are measured from the centre of the 68 × 43 front panel: x to the right, y upwards.",
            3.0)
    cols = [14, 30, 82, 140, 162, 184]
    for c, t in zip(cols, ["Mark", "Feature", "Opening", "x", "y", "Tolerance"]):
        f.texte(c, y0 + 2, t, 3.0, gras=True)
    f.ligne(12, y0 + 4, 198, y0 + 4, NOIR, 0.3)
    for i, (rep, nom, forme, x, y) in enumerate(FACADE):
        yy = y0 + 9.5 + i * 6
        o = f"round hole Ø {forme[1]:.1f}" if forme[0] == "rond" else \
            f"rectangle {forme[1]:.1f} × {forme[2]:.1f}, corners R {forme[3]:.1f}"
        for c, t in zip(cols, [rep, nom, o, f"{x:+.2f}", f"{y:+.2f}", "±0.15"]):
            f.texte(c, yy, t, 3.0, couleur=ROUGE if c == cols[0] else NOIR, gras=c == cols[0])
    f.texte(14, y0 + 44, "All openings go through the front wall, edges deburred. The grey dashed slots are the "
            "existing ones of the standard LK-DR03.", 2.8, couleur=GRIS)
    return f


def face_extremite(f, ox, oy, k, bas=True):
    """Vue d'une extrémité depuis l'extérieur ; x comme en vue de face ; Z = distance au rail."""
    s = 1 if bas else -1                                # en bas : façade vers le haut de la feuille

    def X(x):
        return ox + x * k

    def Z(z):
        return oy - s * (z - Z_DOS) * k

    def boite(x0, x1, z0, z1, **kw):
        f.rect(X(x0), min(Z(z0), Z(z1)), (x1 - x0) * k, abs(Z(z1) - Z(z0)), **kw)

    boite(-W / 2, W / 2, Z_G1, Z_G2, couleur=GRIS, ep=0.25)             # 2e gradin, en retrait
    boite(-NEZ_W / 2, NEZ_W / 2, Z_G2, D, couleur=GRIS, ep=0.25)        # façade
    boite(-W / 2, W / 2, Z_DOS, Z_G1, ep=0.5)                           # face du 1er gradin, celle qu'on usine
    f.ligne(X(0), Z(Z_DOS) + s * 3, X(0), Z(D) - s * 3, GRIS, 0.18, "6 1.5 1 1.5")
    f.texte(X(0) + 1.5, Z(D - 2.5) + 1, "centre line", 2.6, couleur=GRIS)
    # plan de la carte
    f.ligne(X(-W / 2 + 2), Z(Z_CARTE), X(W / 2 - 2), Z(Z_CARTE), "#2a7", 0.3, "2 1")
    f.texte(X(-W / 2) - 2, Z(Z_CARTE) + 1, "PCB top", 2.6, "end", "#2a7")
    f.texte(X(-W / 2) - 2, Z(Z_CARTE) + 4.5, "(on 6 mm standoffs)", 2.2, "end", "#2a7")
    f.texte(X(W / 2) + 3, Z((Z_DOS + Z_G1) / 2) + 1, "lower step:", 2.6, couleur=NOIR)
    f.texte(X(W / 2) + 3, Z((Z_DOS + Z_G1) / 2) + 4.5, "face to machine", 2.6, couleur=NOIR)
    f.texte(X(W / 2) + 3, Z((Z_G1 + Z_G2) / 2) + 1, "second step", 2.6, couleur=GRIS)
    f.texte(X(W / 2) + 3, Z((Z_G2 + D) / 2) + 1, "front panel", 2.6, couleur=GRIS)
    f.texte(X(0) + 16, Z((Z_G2 + D) / 2) + 1.2, "FRONT", 3.4, "middle", GRIS, True)
    f.texte(X(0), Z(Z_DOS + 3.6) + 1.2, "DIN RAIL SIDE", 3.2, "middle", GRIS, True)
    f.texte(X(-W / 2) + 2, Z(Z_DOS + 3.6) + 1, "left side", 2.6, "start", GRIS, italique=True)
    f.texte(X(W / 2) - 2, Z(Z_DOS + 3.6) + 1, "right side", 2.6, "end", GRIS, italique=True)
    return X, Z, boite


def feuille_bas():
    f = Feuille(297, 210, "Bottom end (low voltage): one opening for the LAN socket and 12 terminal positions. "
                "Seen from outside, left and right as in the front view.", 2)
    k = 2.0
    ox, oy = 148, 152
    X, Z, boite = face_extremite(f, ox, oy, k, True)
    z0 = Z_CARTE - 2.0
    boite(BAS[0], BAS[1], z0, Z_TOIT1, couleur=ROUGE, ep=0.6, fond="#fde8ec", opacite=0.9)
    # enveloppes des connecteurs
    boite(RJ[0], RJ[1], Z_CARTE, Z_CARTE + 13.4, couleur=NOIR, ep=0.3, fond="#e8e8e8")
    f.texte(X((RJ[0] + RJ[1]) / 2), Z(Z_CARTE + 7.5), "RJ45", 3.2, "middle")
    f.texte(X((RJ[0] + RJ[1]) / 2), Z(Z_CARTE + 4.0), "16.1 × 13.4", 2.4, "middle")
    for (a, b), n in ((T2, 2), (T10, 10)):
        boite(a, b, Z_CARTE, Z_CARTE + 7.25, couleur=NOIR, ep=0.3, fond="#cfe8cf")
    for x, t in BROCHES_BAS:
        f.cercle(X(x), Z(Z_CARTE + 3.6), 0.9 * k / 2.0, NOIR, 0.25, "#fff")
        f.texte(X(x), Z(Z_CARTE + 8.6), t, 2.4, "middle")
    f.texte(X((T2[0] + T10[1]) / 2), Z(Z_CARTE + 11.9), "pluggable terminal blocks, 3.5 mm pitch: 2 + 10 positions",
            2.4, "middle")
    # cotes en x depuis l'axe
    yb = Z(Z_DOS) + 12
    f.cote_h(X(BAS[0]), X(0), yb, f"{-BAS[0]:.2f}", Z(z0))
    f.cote_h(X(0), X(BAS[1]), yb, f"{BAS[1]:.2f}", Z(z0))
    f.cote_h(X(BAS[0]), X(BAS[1]), yb + 8, f"opening width {BAS[1] - BAS[0]:.2f}", None)
    f.cote_h(X(-FENTE_W / 2), X(FENTE_W / 2), yb + 16, "your existing opening: 57.1 wide (to be widened on both sides)",
             None, GRIS)
    f.cote_v(Z(Z_TOIT1), Z(z0), X(W / 2) + 36, "height: see note", None, ROUGE)
    f.texte(12, 27, "Opening B1 (red): from 2.0 mm below the PCB top surface up to the inside of the roof of the lower "
            "step, over the width given below.", 3.0)
    f.texte(12, 32, "The height is fixed by your housing. We confirm it on your 3D file before you cut. "
            "Grey and green boxes: our connectors, for information.", 3.0)
    return f


def feuille_haut():
    f = Feuille(297, 210, "Top end (mains 230 V): one opening for a 2-position terminal. Seen from outside, "
                "left and right as in the front view.", 3)
    k = 2.0
    ox, oy = 148, 50
    X, Z, boite = face_extremite(f, ox, oy, k, False)
    z0 = Z_CARTE - 2.0
    boite(HAUT[0], HAUT[1], z0, Z_TOIT1, couleur=ROUGE, ep=0.6, fond="#fde8ec", opacite=0.9)
    boite(SEC[0], SEC[1], Z_CARTE, Z_CARTE + 9.0, couleur=NOIR, ep=0.3, fond="#f6d9a8")
    for x, t in ((J8N, "N"), (J8L, "L")):
        f.cercle(X(x), Z(Z_CARTE + 4.3), 1.6, NOIR, 0.25, "#fff")
        f.texte(X(x), Z(Z_CARTE + 10.4) + 1, t, 2.8, "middle")
    yb = Z(Z_DOS) - 6
    f.cote_h(X(0), X(HAUT[0]), yb, f"{HAUT[0]:.2f}", Z(z0))
    f.cote_h(X(0), X(HAUT[1]), yb - 8, f"{HAUT[1]:.2f}", Z(z0))
    f.cote_h(X(HAUT[0]), X(HAUT[1]), Z(Z_TOIT1) + 9, f"width {HAUT[1] - HAUT[0]:.2f}", None, dessus=False)
    f.rect(X(-FENTE_W / 2), min(Z(z0), Z(Z_TOIT1)), X(HAUT[0]) - X(-FENTE_W / 2) - 0.6, abs(Z(Z_TOIT1) - Z(z0)),
           GRIS, 0.3, "#eee", tirets="1.5 1", opacite=0.7)
    f.rect(X(HAUT[1]) + 0.6, min(Z(z0), Z(Z_TOIT1)), X(FENTE_W / 2) - X(HAUT[1]) - 0.6, abs(Z(Z_TOIT1) - Z(z0)),
           GRIS, 0.3, "#eee", tirets="1.5 1", opacite=0.7)
    f.texte(X(-8), Z((z0 + Z_TOIT1) / 2) - 3, "MUST BE CLOSED", 3.4, "middle", ROUGE, True)
    f.texte(X(-8), Z((z0 + Z_TOIT1) / 2) + 1.5, "(mains voltage behind this wall)", 2.6, "middle", ROUGE)
    f.texte(X(-8), Z((z0 + Z_TOIT1) / 2) + 6, "grey dashed: your existing opening, 57.1 wide", 2.4, "middle", GRIS)
    f.texte(12, 172, "Opening T1 (red): from 2.0 mm below the PCB top surface up to the inside of the roof of the lower "
            "step, over the width shown.", 3.0)
    f.texte(12, 177, "Safety: this end carries 230 V AC. Apart from T1, the end wall and the front-facing surface of "
            "the lower step must stay closed", 3.0)
    f.texte(12, 182, "(no opening wider than 4 mm). If the standard LK-DR03 has openings there, please offer a closed "
            "version or a blanking part.", 3.0)
    f.texte(12, 187, f"Orange box: our mains header ({SEC[1] - SEC[0]:.1f} wide × about 9 high above the PCB), for information. "
            "Plug height to be confirmed by us.", 3.0, couleur=GRIS)
    return f


def feuille_marquage():
    f = Feuille(210, 297, "Printing: black, one colour. Front view at scale 2:1. Text is French: print exactly as "
                "drawn, with accents.", 4)
    facade(f, 105, 132, 2.0, marquage=True, cotes=False)
    y0 = 236
    lignes = [
        "Front panel: TES-HOME, capital height 4.5 mm, bold. SMART HUB 2.2 mm. ÉTAT and SECTEUR 1.8 mm.",
        "APPAIRAGE, RESET and USB-C 1.6 mm. Positions as drawn, centred on the openings of sheet 1.",
        "Second step, front-facing surface: group names, capital height 1.6 mm, with a 0.15 mm line under each low-voltage group.",
        "Lower step, front-facing surface, between the slot and the second step: one mark per terminal, 1.4 mm, "
        "centred on the terminal.",
        "Terminal marks from left to right (bottom): +  −  A  B  TX  RX  G  H  L  G  S+  S−, pitch 3.5 mm. "
        "Top: N and L, pitch 5.08 mm.",
        "Colour: black (or dark grey RAL 7016) on the light grey housing. Process: silk screen, pad print or UV "
        "print, your choice.",
        "We supply this artwork as a vector PDF at scale. Please send a print proof with the confirmation drawing.",
    ]
    for i, t in enumerate(lignes):
        f.texte(12, y0 + i * 5.6, t, 2.7)
    return f


# Fond : 4 trous pour les vis M2 de la carte A (vis par l'arrière dans des entretoises de 6 mm).
# x depuis l'axe, y depuis le centre (vers le haut = vers le 230 V), en vue de face.
TROUS_FOND = {h: (cx(A["trous"][h][0]), round(A["trous"][h][1] - A["hauteur"] / 2, 2)) for h in A["vis"]}


def feuille_fond():
    f = Feuille(210, 297, "Base: four holes to drill, four moulded posts to shorten. Front view, as sheet 1 "
                "(looking through the front panel).", 5)
    k = 2.0
    ox, oy = 105, 128

    def X(x):
        return ox + x * k

    def Y(y):
        return oy - y * k
    f.rect(X(-W / 2), Y(H / 2), W * k, H * k, r=0.8 * k)
    f.rect(X(-W / 2 + 2), Y(H / 2 - 2), (W - 4) * k, (H - 4) * k, GRIS, 0.25)
    f.rect(X(-A["largeur"] / 2), Y(A["hauteur"] / 2), A["largeur"] * k, A["hauteur"] * k, "#2a7", 0.3, tirets="2 1")
    f.texte(X(0), Y(-A["hauteur"] / 2) - 3, "our PCB outline (65 × 82), for information", 2.6, "middle", couleur="#2a7")
    f.rect(X(-W / 2) - 8, Y(35 / 2), W * k + 16, 35 * k, GRIS, 0.2, "#e6e6e6", tirets="1 1", opacite=0.5)
    f.texte(X(W / 2) - 3, Y(35 / 2) + 4, "DIN rail 35 (behind the base)", 2.6, "end", GRIS)
    for y in (H / 2 - 18.7, -(H / 2 - 18.7)):
        f.ligne(X(-W / 2), Y(y), X(W / 2), Y(y), ROUGE, 0.25, "3 1.5")
    f.texte(X(W / 2) + 2, Y(H / 2 - 18.7) + 1, "posts", 2.6, couleur=ROUGE)
    f.texte(X(W / 2) + 2, Y(-(H / 2 - 18.7)) + 1, "posts", 2.6, couleur=ROUGE)
    for h, (x, y) in TROUS_FOND.items():
        f.cercle(X(x), Y(y), 1.1 * k, ROUGE, 0.5, "#fde8ec")
        f.texte(X(x) + (4 if x < 0 else -4), Y(y) - 3, h.replace("H", "B"), 3.4, "start" if x < 0 else "end", ROUGE, True)
    f.ligne(X(-W / 2 - 3), Y(0), X(W / 2 + 3), Y(0), GRIS, 0.18, "6 1.5 1 1.5")
    f.ligne(X(0), Y(H / 2 + 3), X(0), Y(-H / 2 - 3), GRIS, 0.18, "6 1.5 1 1.5")
    f.texte(X(0), Y(H / 2) - 4, "TOP END (230 V)", 3.0, "middle", GRIS, italique=True)
    f.texte(X(0), Y(-H / 2) + 7, "BOTTOM END (low voltage)", 3.0, "middle", GRIS, italique=True)
    y0 = 236
    cols = [14, 30, 90, 120, 150]
    for c, t in zip(cols, ["Mark", "Feature", "x", "y", "Tolerance"]):
        f.texte(c, y0 + 2, t, 3.0, gras=True)
    f.ligne(12, y0 + 4, 198, y0 + 4, NOIR, 0.3)
    for i, (h, (x, y)) in enumerate(TROUS_FOND.items()):
        yy = y0 + 9.5 + i * 6
        for c, t in zip(cols, [h.replace("H", "B"), "through hole Ø 2.2", f"{x:+.2f}", f"{y:+.2f}", "±0.15"]):
            f.texte(c, yy, t, 3.0, couleur=ROUGE if c == cols[0] else NOIR, gras=c == cols[0])
    lignes = [
        "x from the centre line, y from the middle of the 87.5 length (positive towards the top end). Holes go through "
        "the base;",
        "M2 screws from the rail side into 6 mm nylon standoffs. Any moulded post that is higher than 12.0 mm "
        "(measured from the",
        "bottom of the rail hooks) must be cut down to 12.0 mm, or removed, so that the PCB rests on the standoffs "
        "only.",
    ]
    for i, t in enumerate(lignes):
        f.texte(12, y0 + 32 + i * 4.6, t, 2.6)
    return f


def main():
    SORTIE.mkdir(exist_ok=True)
    feuilles = [("1-front-openings", feuille_facade()), ("2-bottom-end", feuille_bas()),
                ("3-top-end", feuille_haut()), ("4-printing", feuille_marquage()), ("5-base", feuille_fond())]
    pdfs = []
    for nom, f in feuilles:
        svg = f.svg()
        base = SORTIE / f"lk-dr03-rev{REV}-{nom}"
        base.with_suffix(".svg").write_text(svg)
        cairosvg.svg2png(bytestring=svg.encode(), write_to=str(base.with_suffix(".png")), dpi=200)
        cairosvg.svg2pdf(bytestring=svg.encode(), write_to=str(base.with_suffix(".pdf")))
        pdfs.append(base.with_suffix(".pdf"))
    try:
        from pypdf import PdfWriter
        w = PdfWriter()
        for p in pdfs:
            w.append(str(p))
        w.write(str(SORTIE / f"tes-home-hub-lk-dr03-drawings-rev{REV}.pdf"))
        for p in pdfs:
            p.unlink()
    except ImportError:
        print("pypdf absent : les PDF restent séparés")
    donnees = {
        "boitier": {"modele": "LK-DR03", "vendeur": "Shenzhen Shiny Enclosure Technology Co., Ltd.",
                    "largeur": W, "hauteur": H, "profondeur": D, "facade": [NEZ_W, NEZ_H]},
        "facade": [{"repere": r, "nom": n, "forme": list(fo), "x": x, "y": y} for r, n, fo, x, y in FACADE],
        "extremite_basse": {"ouverture_x": BAS, "rj45_x": RJ, "bornes_2_x": T2, "bornes_10_x": T10,
                            "broches": BROCHES_BAS},
        "extremite_haute": {"ouverture_x": HAUT, "embase_x": SEC, "N": J8N, "L": J8L},
        "fond": {"trous_2_2": TROUS_FOND, "colonnettes": "coupées à 12,0 mm du fond des crochets (ou supprimées)"},
    }
    (SORTIE / "cotes.json").write_text(json.dumps(donnees, indent=1, ensure_ascii=False))
    print(json.dumps(donnees, ensure_ascii=False))


if __name__ == "__main__":
    main()
