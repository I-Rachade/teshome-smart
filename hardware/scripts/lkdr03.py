#!/usr/bin/env python3
"""Les cartes rév. 0.4 dans le boîtier LK-DR03 (Shiny Enclosure, 88 × 72 × 59 mm) : contrôle et vues.

Profil du boîtier : cotes du plan du vendeur (72 × 87,5 × 58,7, façade 68 × 43, paroi 2) et cotes relevées
à la règle sur ce plan (gradins, dos, colonnettes), à ±0,3 mm. Même source que plan_boitier_lkdr03.py.
Positions des composants : hardware/kicad-din/implantation.json (écrit par carte_din.py implantation).

Repère boîtier : x en largeur depuis l'axe (−36 à +36), y en longueur depuis l'extrémité basse (0 à 87,5),
z en profondeur depuis le fond des crochets de rail (0) jusqu'à la façade (58,7).

Le script contrôle que chaque composant tient dans l'intérieur du boîtier, ou sort par une ouverture prévue,
puis écrit dans hardware/boitier-lk-dr03/ajustement/ :
  coupe-longueur.png  coupe dans la longueur : profil du boîtier, cartes, composants les plus hauts
  vue-dessus.png      carte A dans le contour intérieur, trous à percer dans le fond, colonnettes
  ajustement.json     cotes de montage et résultat des contrôles
  assemblage-lkdr03.step  boîtier simplifié + cartes + composants (si build123d est installé)

Usage : python3 -I hardware/scripts/lkdr03.py
"""
import json
import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mp  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

RACINE = pathlib.Path(__file__).resolve().parents[1]
IMPL = json.loads((RACINE / "kicad-din" / "implantation.json").read_text(encoding="utf-8"))
SORTIE = RACINE / "boitier-lk-dr03" / "ajustement"

# --- Boîtier ------------------------------------------------------------------------------------------
W, L, D = 72.0, 87.5, 58.7           # largeur, longueur, profondeur (plan du vendeur)
NEZ_W, NEZ_L = 68.0, 43.0            # façade (plan du vendeur)
T = 2.0                              # paroi (plan du vendeur)
Z_DOS, Z_G1, Z_G2 = 4.1, 30.2, 49.4  # dos du socle, dessus du 1er et du 2e gradin (relevés)
G2 = 13.1                            # début du 2e gradin depuis chaque extrémité (relevé)
COL_Y, COL_Z = 18.7, 13.0            # colonnettes moulées : à 18,7 mm de chaque extrémité, dessus à 13,0 (relevés)

# Intérieur : trois volumes (x0, x1, y0, y1, z0, z1)
FOND = Z_DOS + T
CAVITE = [
    (-W / 2 + T, W / 2 - T, T, L - T, FOND, Z_G1 - T),                       # 1er gradin, toute la longueur
    (-W / 2 + T, W / 2 - T, G2 + T, L - G2 - T, FOND, Z_G2 - T),            # 2e gradin
    (-NEZ_W / 2 + T, NEZ_W / 2 - T, (L - NEZ_L) / 2 + T, (L + NEZ_L) / 2 - T, FOND, D - T),   # nez (façade)
]

# --- Montage des cartes (choix de la rév. 0.4) --------------------------------------------------------
PCB = 1.6
A, B = IMPL["a"], IMPL["b"]
XA = A["largeur"] / 2
YA = (L - A["hauteur"]) / 2                  # carte A centrée en longueur
YB = YA + IMPL["decalage_y_carte_b"]         # y boîtier du bord bas de la carte B
ENTRETOISE_A = 6.0                           # fond → carte A : entretoises nylon M2 de 6 mm
Z_A = FOND + ENTRETOISE_A                    # dessous de la carte A
ENTRETOISE_B = 30.0 + 1.0                    # carte A → carte B : entretoise M2 30 mm + rondelle nylon 1 mm
Z_B = Z_A + PCB + ENTRETOISE_B               # dessous de la carte B

# Hauteur au-dessus de la carte (mm) : relevées sur les fiches, ou estimées (« ~ »)
HAUTEURS_A = {
    "J2": 13.4, "J1": 11.0, "J3": 11.0, "J8": 12.0, "BT1": 13.5, "L1": 6.0, "BZ1": 5.0, "RV1": 10.0,
    "F4": 3.5, "U13": 3.5, "C1A": 2.5, "C1B": 2.5, "U6": 2.65, "U12": 2.65, "J9": 2.5, "U5": 1.4,
    "U7": 1.75, "U1": 1.6, "U2": 1.2, "D1": 2.3,
}
HAUTEURS_B = {"U3": 3.1, "U4": 2.4, "J5": 10.0, "SW1": 9.0, "SW2": 9.0, "D6": 1.0, "D13": 1.0}
# Pièces qui sortent volontairement : par l'extrémité basse (−y), haute (+y) ou la façade (+z)
SORTIES = {"J2": "bas", "J1": "bas", "J3": "bas", "J8": "haut", "J5": "facade"}
NOMS = {"J2": "RJ45", "J1": "Batterie", "J3": "Bornier 10 pts", "J8": "Secteur 230 V", "BT1": "Pile CR1220",
        "L1": "Bobine 5 V", "BZ1": "Buzzer", "RV1": "Varistance", "U3": "ESP32-S3", "U4": "ESP32-H2",
        "J5": "USB-C", "SW1": "Bouton", "SW2": "Reset", "J10": "Nappe", "J9": "Nappe"}


def boites():
    """(carte, ref, x0, x1, y0, y1, z0, z1) en repère boîtier."""
    out = []
    for carte, haut, y0c, zc in (("a", HAUTEURS_A, YA, Z_A), ("b", HAUTEURS_B, YB, Z_B)):
        for ref, p in IMPL[carte]["pieces"].items():
            x0, y0, x1, y1 = p["rect"]
            if p["dessous"]:
                h = 2.5
                z0, z1 = zc - h, zc
            else:
                h = haut.get(ref, 1.0)
                z0, z1 = zc + PCB, zc + PCB + h
            out.append((carte, ref, x0 - XA, x1 - XA, y0 + y0c, y1 + y0c, z0, z1))
    return out


def dedans(x, y, z, eps=0.05):
    return any(c[0] - eps <= x <= c[1] + eps and c[2] - eps <= y <= c[3] + eps and c[4] - eps <= z <= c[5] + eps
               for c in CAVITE)


def boite_dedans(b, pas=0.5):
    """Vrai si toute la boîte est dans la cavité (points de sa surface tous les 0,5 mm)."""
    _c, _r, x0, x1, y0, y1, z0, z1 = b

    def grille(a, c):
        n = max(1, int((c - a) / pas))
        return [a + (c - a) * i / n for i in range(n + 1)]

    xs, ys, zs = grille(x0, x1), grille(y0, y1), grille(z0, z1)
    for x in xs:
        for y in ys:
            for z in (z0, z1):
                if not dedans(x, y, z):
                    return False, (x, y, z)
    for z in zs:
        for x in xs:
            for y in (y0, y1):
                if not dedans(x, y, z):
                    return False, (x, y, z)
        for y in ys:
            for x in (x0, x1):
                if not dedans(x, y, z):
                    return False, (x, y, z)
    return True, None


def controles():
    msgs, marges = [], {}
    bs = boites()
    for b in bs:
        carte, ref = b[0], b[1]
        if ref in SORTIES:
            sens = SORTIES[ref]
            # la partie dans le boîtier doit tenir ; seule la partie hors des parois sort
            if sens == "bas":
                b2 = (*b[:4], max(b[4], T), *b[5:])
            elif sens == "haut":
                b2 = (*b[:5], min(b[5], L - T), *b[6:])
            else:
                b2 = (*b[:7], min(b[7], D - T))
            ok, pt = boite_dedans(b2)
            if not ok:
                msgs.append(f"COLLISION {carte.upper()} {ref} ({NOMS.get(ref, '')}) au point {pt}")
            continue
        ok, pt = boite_dedans(b)
        if not ok:
            msgs.append(f"COLLISION {carte.upper()} {ref} ({NOMS.get(ref, '')}) au point {tuple(round(v, 2) for v in pt)}")
    # cartes elles-mêmes
    for nom, y0, h, z in (("carte A", YA, A["hauteur"], Z_A), ("carte B", YB, B["hauteur"], Z_B)):
        ok, pt = boite_dedans(("", nom, -XA, XA, y0, y0 + h, z, z + PCB))
        if not ok:
            msgs.append(f"COLLISION {nom} au point {pt}")
    # marges utiles
    toit1 = Z_G1 - T
    bas1, haut1 = G2, L - G2                     # zones sous le toit du 1er gradin (paroi du gradin comprise)
    for b in bs:
        if b[0] == "a" and (b[4] < bas1 or b[5] > haut1) and b[1] in HAUTEURS_A:
            marges[b[1]] = round(toit1 - b[7], 2)
    usb = next(b for b in bs if b[1] == "J5")
    marges["J5 (USB-C) derrière la façade"] = round(D - T - usb[7], 2)
    entre = min(Z_B - 2.5 - b[7] for b in bs if b[0] == "a" and YB < b[5] and b[4] < YB + B["hauteur"])
    marges["carte A → nappe et dessous de la carte B"] = round(entre, 2)
    return msgs, marges


def trous_fond():
    """Trous Ø 2,2 mm à percer dans le fond : vis M2 par l'arrière dans les entretoises de 6 mm."""
    return {h: (round(A["trous"][h][0] - XA, 2), round(A["trous"][h][1] + YA, 2)) for h in A["vis"]}


def colonnettes_genantes():
    """Les colonnettes moulées (dessus à 13,0) dépassent le dessous de la carte A (posée plus bas) : à couper."""
    return round(COL_Z - Z_A, 2)


# --- Vues ---------------------------------------------------------------------------------------------
COUL = {"pcb": "#2e7d32", "case": "#9e9e9e", "conn": "#90a4ae", "ci": "#455a64", "hv": "#c62828"}
HV = {"J8", "RV1", "F4", "R39", "R40", "R42", "U13"}


def profil_exterieur():
    g = [(0, Z_DOS), (0, Z_G1), (G2, Z_G1), (G2, Z_G2), ((L - NEZ_L) / 2, Z_G2), ((L - NEZ_L) / 2, D),
         ((L + NEZ_L) / 2, D), ((L + NEZ_L) / 2, Z_G2), (L - G2, Z_G2), (L - G2, Z_G1), (L, Z_G1), (L, Z_DOS),
         (0, Z_DOS)]
    return g


def vue_coupe(path):
    fig, ax = plt.subplots(figsize=(11, 7.6), dpi=150)
    ax.add_patch(mp.Polygon(profil_exterieur(), closed=True, fc="#eceff1", ec="#616161", lw=1.4))
    for c in CAVITE:
        ax.add_patch(mp.Rectangle((c[2], c[4]), c[3] - c[2], c[5] - c[4], fc="#ffffff", ec="none"))
    ax.add_patch(mp.Rectangle((YA, Z_A), A["hauteur"], PCB, fc=COUL["pcb"], ec="k", lw=0.5))
    ax.add_patch(mp.Rectangle((YB, Z_B), B["hauteur"], PCB, fc=COUL["pcb"], ec="k", lw=0.5))
    # colonnettes moulées, à couper à ras du dessous de la carte
    for y in (COL_Y, L - COL_Y):
        ax.add_patch(mp.Rectangle((y - 1.5, FOND), 3, COL_Z - FOND, fc="none", ec="#e65100", lw=0.8, ls="--"))
    for b in sorted(boites(), key=lambda b: b[7] - b[6]):
        if b[7] - b[6] < 1.6 and b[1] not in ("J10",):
            continue
        col = COUL["hv"] if b[1] in HV else (COUL["conn"] if b[1][0] in "JB" else COUL["ci"])
        ax.add_patch(mp.Rectangle((b[4], b[6]), b[5] - b[4], b[7] - b[6], fc=col, ec="k", lw=0.4, alpha=0.85))
    for ref, dy in (("J2", 0), ("J8", 0), ("BT1", 0), ("U3", 0), ("J5", 0), ("L1", 0)):
        b = next(b for b in boites() if b[1] == ref)
        ax.annotate(NOMS[ref], ((b[4] + b[5]) / 2, b[7]), (b[4] + 1, b[7] + 4.5 + dy), fontsize=7,
                    arrowprops=dict(arrowstyle="-", lw=0.5))
    # entretoises
    for y in (YA + A["trous"]["H1"][1], YA + A["trous"]["H3"][1]):
        ax.add_patch(mp.Rectangle((y - 1.75, FOND), 3.5, ENTRETOISE_A, fc="#fff8e1", ec="k", lw=0.5))
    yh = YA + A["trous"]["H5"][1]
    ax.add_patch(mp.Rectangle((yh - 1.75, Z_A + PCB), 3.5, ENTRETOISE_B, fc="#fff8e1", ec="k", lw=0.5))
    cotes = [(Z_A, "carte A " + f"{Z_A:.1f}"), (Z_B, "carte B " + f"{Z_B:.1f}"), (Z_G1 - T, f"toit 1er gradin {Z_G1 - T:.1f}"),
             (Z_G2 - T, f"toit 2e gradin {Z_G2 - T:.1f}"), (D - T, f"façade {D - T:.1f}"), (FOND, f"fond {FOND:.1f}")]
    for z, t in cotes:
        ax.plot([L + 1, L + 4], [z, z], color="#1565c0", lw=0.6)
        ax.text(L + 4.5, z, t, fontsize=7, va="center", color="#1565c0")
    ax.text(1, -4.5, "extrémité basse : RJ45, batterie, bornier 10 pts", fontsize=8)
    ax.text(L - 1, -4.5, "extrémité haute : 230 V", fontsize=8, ha="right", color=COUL["hv"])
    ax.text(COL_Y + 2, FOND + 1, "colonnettes moulées\n(à couper)", fontsize=6, color="#e65100")
    ax.set_xlim(-8, L + 30)
    ax.set_ylim(-8, D + 8)
    ax.set_aspect("equal")
    ax.set_xlabel("longueur du boîtier (mm)")
    ax.set_ylabel("profondeur depuis le rail (mm)")
    ax.set_title("TES-HOME Hub rév. 0.4 dans le LK-DR03 : coupe dans la longueur (tous les composants projetés)",
                 fontsize=10)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def vue_dessus(path):
    fig, ax = plt.subplots(figsize=(8.2, 9.6), dpi=150)
    ax.add_patch(mp.Rectangle((-W / 2, 0), W, L, fc="#eceff1", ec="#616161", lw=1.2))
    ax.add_patch(mp.Rectangle((-W / 2 + T, T), W - 2 * T, L - 2 * T, fc="#fff", ec="#9e9e9e", lw=0.6))
    ax.add_patch(mp.Rectangle((-NEZ_W / 2, (L - NEZ_L) / 2), NEZ_W, NEZ_L, fc="none", ec="#1565c0", lw=0.8, ls=":"))
    ax.add_patch(mp.Rectangle((-XA, YA), A["largeur"], A["hauteur"], fc="#c8e6c9", ec=COUL["pcb"], lw=1.0))
    z = A["zone_230V"]
    ax.add_patch(mp.Rectangle((z["x"] - XA, z["y"] + YA), A["largeur"] - z["x"], A["hauteur"] - z["y"],
                              fc="#ffcdd2", ec=COUL["hv"], lw=0.8, ls="--"))
    for ref, p in A["pieces"].items():
        x0, y0, x1, y1 = p["rect"]
        if (x1 - x0) * (y1 - y0) < 12 and ref not in HAUTEURS_A:
            continue
        col = COUL["hv"] if ref in HV else "#546e7a"
        ax.add_patch(mp.Rectangle((x0 - XA, y0 + YA), x1 - x0, y1 - y0, fc="none", ec=col, lw=0.6))
        if ref in NOMS:
            ax.text((x0 + x1) / 2 - XA, (y0 + y1) / 2 + YA, NOMS[ref], fontsize=6, ha="center", va="center")
    for h, (x, y) in trous_fond().items():
        ax.add_patch(mp.Circle((x, y), 1.1, fc="k"))
        ax.text(x + (2 if x < 0 else -2), y + 1.6, f"{h}\n({x:+.1f} ; {y:.1f})", fontsize=6,
                ha="left" if x < 0 else "right")
    for h in A["entretoises"]:
        x, y = A["trous"][h]
        ax.add_patch(mp.RegularPolygon((x - XA, y + YA), 6, radius=2.0, fc="#fff8e1", ec="k", lw=0.6))
    for y in (COL_Y, L - COL_Y):
        ax.axhline(y, color="#e65100", lw=0.6, ls="--")
    ax.text(W / 2 + 1, COL_Y, "colonnettes\nmoulées", fontsize=6, color="#e65100", va="center")
    ax.text(W / 2 + 1, L - COL_Y, "colonnettes\nmoulées", fontsize=6, color="#e65100", va="center")
    ax.axhspan((L - 35) / 2, (L + 35) / 2, xmin=0, xmax=0.04, color="#bdbdbd")
    ax.text(-W / 2 - 1, L / 2, "rail 35 mm", fontsize=6, rotation=90, ha="right", va="center")
    ax.set_xlim(-W / 2 - 8, W / 2 + 14)
    ax.set_ylim(-6, L + 6)
    ax.set_aspect("equal")
    ax.set_title("Carte A dans le fond du LK-DR03 (vue de face, façade enlevée)\n"
                 "● trous Ø 2,2 à percer dans le fond (x depuis l'axe ; y depuis l'extrémité basse)   "
                 "⬡ entretoises vers la carte B", fontsize=8)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def step(path):
    try:
        from build123d import Align, Box, Compound, Pos, export_step
    except ImportError:
        print("build123d absent : pas de fichier STEP")
        return

    def bx(x0, x1, y0, y1, z0, z1):
        return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN,) * 3)

    ext = bx(-W / 2, W / 2, 0, L, Z_DOS, Z_G1) + bx(-W / 2, W / 2, G2, L - G2, Z_G1 - 0.01, Z_G2) + \
        bx(-NEZ_W / 2, NEZ_W / 2, (L - NEZ_L) / 2, (L + NEZ_L) / 2, Z_G2 - 0.01, D)
    cav = None
    for c in CAVITE:
        b = bx(c[0], c[1], c[2], c[3], c[4], c[5] + 0.02)
        cav = b if cav is None else cav + b
    boitier = ext - cav
    boitier.label = "LK-DR03 (simplifié)"
    pieces = [bx(-XA, XA, YA, YA + A["hauteur"], Z_A, Z_A + PCB), bx(-XA, XA, YB, YB + B["hauteur"], Z_B, Z_B + PCB)]
    for b in boites():
        if b[7] - b[6] > 0.05 and b[3] - b[2] > 0.05 and b[5] - b[4] > 0.05:
            pieces.append(bx(b[2], b[3], b[4], b[5], b[6], b[7]))
    cartes = Compound(children=pieces)
    cartes.label = "Cartes rév. 0.4"
    export_step(Compound(children=[boitier, cartes]), str(path))


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    msgs, marges = controles()
    res = {
        "boitier": {"modele": "LK-DR03", "exterieur": [W, L, D], "paroi": T, "fond_interieur_z": FOND},
        "carte_a": {"taille": [A["largeur"], A["hauteur"]], "y_bord_bas": YA, "z_dessous": Z_A,
                    "entretoise": "M2 nylon 6 mm, vis M2 × 8 par l'arrière du fond"},
        "carte_b": {"taille": [B["largeur"], B["hauteur"]], "y_bord_bas": YB, "z_dessous": Z_B,
                    "entretoise": "M2 nylon 30 mm + rondelle nylon 1 mm"},
        "trous_fond": trous_fond(),
        "colonnettes_a_couper_mm": colonnettes_genantes(),
        "marges_mm": marges,
        "collisions": msgs,
    }
    (SORTIE / "ajustement.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    vue_coupe(SORTIE / "coupe-longueur.png")
    vue_dessus(SORTIE / "vue-dessus.png")
    step(SORTIE / "assemblage-lkdr03.step")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 1 if msgs else 0


if __name__ == "__main__":
    sys.exit(main())
