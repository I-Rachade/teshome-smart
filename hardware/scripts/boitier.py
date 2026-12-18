"""
Modèle 3D du TES-HOME Hub rév. 0.1 : carte (volumes des composants) et boîtier en deux pièces.

Sorties dans hardware/boitier/ :
  boitier-base.step / .stl   fond avec parois, découpes connecteurs, colonnettes et fixations
  boitier-couvercle.step / .stl   couvercle vissé avec trous bouton, voyant, reset et aérations
  carte-rev0.1.step           carte et composants principaux (volumes, pour vérifier l'encombrement)
  assemblage.step             l'ensemble en position

Toutes les cotes en mm. Usage : python3 -I hardware/scripts/boitier.py
"""
import os

from build123d import (Align, Axis, Box, Cylinder, Compound, Location, Pos, Rot, export_step, export_stl)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "boitier"))

# --- Carte ---
PCB_W, PCB_D, PCB_T = 100.0, 70.0, 1.6
HOLES = [(3.5, 28), (96.5, 20), (45, 66.5), (66, 66.5)]
CORNER_NOTCH = 7.0  # coins de la carte découpés pour laisser passer les bossages des vis du couvercle

# (nom, x, y, largeur X, profondeur Y, hauteur) ; origine = coin avant gauche de la carte, dessus de la carte.
PARTS = [
    ("RJ45 LAN", 8, -2, 16, 21, 13.5),
    ("RJ45 FELICITY 485", 27.5, -2, 16, 21, 13.5),
    ("RJ45 FELICITY 232", 47, -2, 16, 21, 13.5),
    ("Bornier 12-60 V", 68, -1, 10.2, 8, 10),
    ("USB-C", 93.0, 27, 7.5, 9, 3.3),
    ("ESP32-S3-WROOM-1", 8, 44.5, 18, 25.5, 3.1),
    ("ESP32-H2-MINI-1", 78.5, 53.4, 13.2, 16.6, 2.4),
    ("W5500", 12, 27, 7, 7, 1.4),
    ("ADM2587E", 29, 28, 12.8, 10.3, 2.65),
    ("MAX3232E", 51.5, 30, 9.9, 3.9, 1.75),
    ("Cavaliers JP2", 29, 20.3, 12.7, 5, 8.5),
    ("LM5164", 77, 25, 5, 4, 1.7),
    ("L1 47uH", 79.5, 9.5, 12.5, 12.5, 6.0),
    ("TPS62162 + L2", 77, 32, 7, 4, 2),
    ("Pile CR1220", 31, 49, 13, 13, 4),
    ("Bouton appairage", 58, 54, 6, 6, 5),
    ("Voyant RGB", 50, 56, 2, 2, 1),
    ("Bouton reset", 68, 55, 4, 3, 2.5),
    ("Buzzer", 60, 44, 9, 9, 5),
]

# --- Boîtier ---
WALL = 2.5
GAP = 2.0                     # jeu autour de la carte
STANDOFF = 5.0                # hauteur des colonnettes sous la carte
INNER_W = PCB_W + 2 * GAP     # 104
INNER_D = PCB_D + 2 * GAP     # 74
INNER_H = 26.0
OUT_W = INNER_W + 2 * WALL    # 109
OUT_D = INNER_D + 2 * WALL    # 79
BASE_H = WALL + INNER_H       # fond + parois
LID_T = 2.5
PCB_Z = WALL + STANDOFF       # dessous de la carte
TOP_Z = PCB_Z + PCB_T         # dessus de la carte


def pcb_xy(x, y):
    """Coordonnées carte → boîtier (origine boîtier = coin avant gauche extérieur, z = 0 sous le fond)."""
    return WALL + GAP + x, WALL + GAP + y


def box_at(x, y, z, w, d, h):
    return Pos(x, y, z) * Box(w, d, h, align=(Align.MIN, Align.MIN, Align.MIN))


def cyl_at(x, y, z, r, h):
    return Pos(x, y, z) * Cylinder(r, h, align=(Align.CENTER, Align.CENTER, Align.MIN))


def part_groups():
    """Composants regroupés par couleur pour les rendus : connecteurs, modules radio, circuits."""
    groups = {"connecteurs": [], "modules": [], "circuits": []}
    for name, x, y, w, d, h in PARTS:
        bx, by = pcb_xy(x, y)
        solid = box_at(bx, by, TOP_Z, w, d, h)
        if name.startswith(("RJ45", "Bornier", "USB")):
            groups["connecteurs"].append(solid)
        elif name.startswith("ESP32"):
            groups["modules"].append(solid)
        else:
            groups["circuits"].append(solid)
    return {k: Compound(children=v) for k, v in groups.items()}


def make_pcb():
    px, py = pcb_xy(0, 0)
    board = box_at(px, py, PCB_Z, PCB_W, PCB_D, PCB_T)
    for cx, cy in ((0, 0), (PCB_W - CORNER_NOTCH, 0), (0, PCB_D - CORNER_NOTCH),
                   (PCB_W - CORNER_NOTCH, PCB_D - CORNER_NOTCH)):
        x, y = pcb_xy(cx, cy)
        board -= box_at(x, y, PCB_Z - 1, CORNER_NOTCH, CORNER_NOTCH, PCB_T + 2)
    for hx, hy in HOLES:
        x, y = pcb_xy(hx, hy)
        board -= cyl_at(x, y, PCB_Z - 1, 1.6, PCB_T + 2)
    return board


def make_board():
    g = part_groups()
    return Compound(children=[make_pcb(), g["connecteurs"], g["modules"], g["circuits"]])


def make_base():
    base = box_at(0, 0, 0, OUT_W, OUT_D, BASE_H)
    base -= box_at(WALL, WALL, WALL, INNER_W, INNER_D, INNER_H + 1)

    # Colonnettes M3 (insert laiton 4 mm) sous les trous de la carte
    for hx, hy in HOLES:
        x, y = pcb_xy(hx, hy)
        base += cyl_at(x, y, WALL - 0.01, 3.5, STANDOFF + 0.01)
        base -= cyl_at(x, y, WALL, 2.0, STANDOFF + 1)

    # Bossages d'angle pour les vis du couvercle (M3 × 10, insert)
    corners = [(WALL + 4, WALL + 4), (OUT_W - WALL - 4, WALL + 4), (WALL + 4, OUT_D - WALL - 4),
               (OUT_W - WALL - 4, OUT_D - WALL - 4)]
    for cx, cy in corners:
        base += cyl_at(cx, cy, WALL - 0.01, 4.0, INNER_H + 0.01)
        base -= cyl_at(cx, cy, BASE_H - 8, 2.0, 9)

    # Découpes face avant (y = 0) pour les connecteurs, avec 0,5 mm de jeu
    for name, x, y, w, d, h in PARTS:
        if y < 0:
            bx, _ = pcb_xy(x, y)
            base -= box_at(bx - 0.5, -1, TOP_Z - 0.3, w + 1, WALL + 2, h + 0.8)
    # USB-C sur le côté droit
    _n, x, y, w, d, h = next(p for p in PARTS if p[0] == "USB-C")
    _, by = pcb_xy(x, y)
    base -= box_at(OUT_W - WALL - 1, by - 0.6, TOP_Z - 0.4, WALL + 2, d + 1.2, h + 1)

    # Aérations sur les côtés gauche et droit (convection, pas de ventilateur)
    for i in range(6):
        z = WALL + 8 + i * 2.6
        base -= box_at(-1, 20, z, WALL + 2, 40, 1.4)
        base -= box_at(OUT_W - WALL - 1, 46, z, WALL + 2, 25, 1.4)

    # Fond : 2 trous en trou de serrure pour le mur, 2 taraudages M4 pour une pince rail DIN 35 mm du commerce
    for kx in (25, OUT_W - 25):
        base -= cyl_at(kx, OUT_D - 18, -1, 4.0, WALL + 2)
        base -= box_at(kx - 1.75, OUT_D - 18, -1, 3.5, 8, WALL + 2)
        base -= cyl_at(kx, OUT_D - 10, -1, 1.75, WALL + 2)
    for dx in (OUT_W / 2 - 10, OUT_W / 2 + 10):
        base -= cyl_at(dx, OUT_D / 2, -1, 1.7, WALL + 2)
    return base


def make_lid():
    z0 = BASE_H
    lid = box_at(0, 0, z0, OUT_W, OUT_D, LID_T)
    # Lèvre de centrage qui entre dans le fond
    lip = box_at(WALL + 0.3, WALL + 0.3, z0 - 2, INNER_W - 0.6, INNER_D - 0.6, 2)
    lip -= box_at(WALL + 1.8, WALL + 1.8, z0 - 2.1, INNER_W - 3.6, INNER_D - 3.6, 2.2)
    lid += lip
    corners = [(WALL + 4, WALL + 4), (OUT_W - WALL - 4, WALL + 4), (WALL + 4, OUT_D - WALL - 4),
               (OUT_W - WALL - 4, OUT_D - WALL - 4)]
    for cx, cy in corners:
        lid -= box_at(cx - 5, cy - 5, z0 - 2.2, 10, 10, 2.2)  # dégagement de la lèvre autour des bossages
        lid -= cyl_at(cx, cy, z0 - 1, 1.7, LID_T + 2)          # passage vis M3
        lid -= cyl_at(cx, cy, z0 + LID_T - 1.7, 3.1, 2)        # tête de vis noyée

    def through(name, r):
        _n, x, y, w, d, _h = next(p for p in PARTS if p[0] == name)
        cx, cy = pcb_xy(x + w / 2, y + d / 2)
        return cyl_at(cx, cy, z0 - 3, r, LID_T + 4)

    lid -= through("Bouton appairage", 2.6)   # poussoir imprimé de 5 mm
    lid -= through("Voyant RGB", 1.6)         # conduit de lumière 3 mm
    lid -= through("Bouton reset", 0.9)       # trombone
    # Grille d'aération au-dessus de l'alimentation
    for i in range(5):
        x, y = pcb_xy(76, 8 + i * 4)
        lid -= box_at(x, y, z0 - 3, 18, 1.6, LID_T + 4)
    return lid


def main():
    os.makedirs(OUT, exist_ok=True)
    board = make_board()
    base = make_base()
    lid = make_lid()
    export_step(base, os.path.join(OUT, "boitier-base.step"))
    export_stl(base, os.path.join(OUT, "boitier-base.stl"))
    lid_print = Pos(0, 0, -BASE_H) * lid  # à plat pour l'impression
    export_step(lid, os.path.join(OUT, "boitier-couvercle.step"))
    export_stl(Rot(180, 0, 0) * lid_print, os.path.join(OUT, "boitier-couvercle.stl"))
    export_step(board, os.path.join(OUT, "carte-rev0.1.step"))
    export_step(Compound(children=[base, lid, board]), os.path.join(OUT, "assemblage.step"))
    print(f"Boîtier {OUT_W:.0f} × {OUT_D:.0f} × {BASE_H + LID_T:.1f} mm")
    # Contrôles simples : chaque composant tient sous le couvercle
    for name, _x, _y, _w, _d, h in PARTS:
        if TOP_Z + h > BASE_H - 2.5:
            print("TROP HAUT :", name)


if __name__ == "__main__":
    main()
