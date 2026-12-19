"""
TES-HOME Hub rév. 0.3 « rail DIN 3 modules » : toutes les fonctions dans un boîtier 53 × 90 × 58 mm.

Deux cartes empilées :
  - carte A « puissance et bus » (47 × 84 mm) contre le fond : alimentation 10-60 V, Ethernet W5500 + RJ45,
    RS485 isolé, RS232, horloge + pile, buzzer, borniers débrochables au pas de 3,5 mm sur la face du bas,
    bus CAN isolé et entrée shunt (mesure du courant batterie) sur la face du haut ;
  - carte B « radio et façade » (47 × 40 mm) sous la face avant : ESP32-S3, ESP32-H2, voyant, boutons,
    USB-C vertical. Les antennes sont loin du rail métallique, ce qui aide la portée WiFi et Zigbee.
  Les deux cartes sont reliées par une nappe FFC 16 voies.

Un seul bornier 5 points regroupe RS485 (A, B) et RS232 (TX, RX) avec la masse commune.
ATTENTION : profil intérieur supposé (parois 2 mm, gradin à 34 mm, face avant 45 mm), à confirmer sur échantillon.
Usage : python3 -I hardware/scripts/hutschiene3m.py   → hardware/hutschiene-3m/
"""
import os
import subprocess
import tempfile

from build123d import Align, Box, Compound, Pos, export_step, export_stl

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "hutschiene-3m"))

BOX = {
    "W": 53.0, "H": 90.0, "D": 58.0,   # extérieur, 3 modules
    "wall": 2.0,                       # supposé
    "base_d": 34.0,                    # supposé
    "front_h": 45.0,                   # face avant normalisée 45 mm
    "rail_d": 5.0,                     # profondeur du logement du rail au dos (supposé)
}
PCB_T = 1.6
MAIN = {"x": 3.0, "y": 3.0, "w": 47.0, "h": 84.0, "z": 9.0}       # carte A
FRONT = {"w": 47.0, "h": 40.0, "z": 44.0}                          # carte B, centrée en Y

MAIN_PARTS = [
    ("RJ45 LAN", "conn", 0.5, -4, 16, 21, 13.5),
    ("Bornier alim 10-60 V (2 pts 3,5 mm)", "bornier", 18.5, 0, 7.0, 8, 9),
    ("Bornier bus A/B/TX/RX/GND (5 pts 3,5 mm)", "bornier", 27.5, 0, 17.5, 8, 9),
    ("W5500", "ci", 4, 24, 7, 7, 1.4),
    ("ADM2587E", "ci", 31, 11, 12.8, 10.3, 2.65),
    ("MAX3232E", "ci", 32, 25, 9.9, 3.9, 1.75),
    ("LM5164 + L1", "ci", 3, 38, 14, 12.5, 6.0),
    ("Condensateurs entrée", "ci", 19, 38, 10, 6, 6.0),
    ("TPS62162", "ci", 33, 40, 6, 4, 1.2),
    ("Pile CR1220", "ci", 31, 60, 13, 13, 4),
    ("Buzzer", "ci", 5, 64, 9, 9, 5),
    ("Connecteur FFC 16 voies", "conn", 17, 50, 14, 5, 2.5),
    # face du haut : bus CAN de la batterie et shunt de mesure du courant
    ("Bornier CAN H/L/GND (3 pts 3,5 mm)", "bornier", 16, 76, 10.5, 8, 9),
    ("Bornier shunt S+/S− (2 pts 3,5 mm)", "bornier", 28.5, 76, 7.0, 8, 9),
    ("ISOW1044 (CAN isolé)", "ci", 16, 62.5, 12.8, 10.3, 2.65),
    ("INA228 (courant batterie)", "ci", 37.5, 77, 3.0, 3.0, 1.1),
]
FRONT_PARTS = [
    ("ESP32-S3-WROOM-1", "module", 1, 14.5, 18, 25.5, 3.1),
    ("ESP32-H2-MINI-1", "module", 32.5, 23.4, 13.2, 16.6, 2.4),
    ("Voyant RGB", "ci", 23, 18, 3, 3, 1),
    ("Bouton appairage", "ci", 21.5, 4, 6, 6, 9),
    ("Bouton reset", "ci", 33, 5, 4, 3, 9),
    ("USB-C vertical (hauteur 10 mm)", "conn", 4, 3, 9, 4, 10),
    ("Connecteur FFC 16 voies", "conn", 17, 25, 14, 5, 2.5),
]


def box(x, y, z, w, d, h):
    return Pos(x, y, z) * Box(w, d, h, align=(Align.MIN, Align.MIN, Align.MIN))


def make_case():
    W, H, D, t, bd, fh = (BOX[k] for k in ("W", "H", "D", "wall", "base_d", "front_h"))
    y0 = (H - fh) / 2
    outer = box(0, 0, 0, W, H, bd) + box(0, y0, bd - 0.01, W, fh, D - bd + 0.01)
    inner = box(t, t, t, W - 2 * t, H - 2 * t, bd - t + 0.01) + \
        box(t, y0 + t, bd - 0.5, W - 2 * t, fh - 2 * t, D - bd - t + 0.5)
    case = outer - inner
    r = BOX["rail_d"]
    case += box(t, (H - 35) / 2 - t, t - 0.01, W - 2 * t, 35 + 2 * t, r)      # fond surélevé derrière le rail
    case -= box(-1, (H - 35) / 2, -0.01, W + 2, 35, r)
    return case


def front_origin():
    return MAIN["x"], (BOX["H"] - FRONT["h"]) / 2


def place_main():
    groups = {"pcb": [], "conn": [], "bornier": [], "module": [], "ci": [], "nappe": []}
    z = MAIN["z"]
    groups["pcb"].append(box(MAIN["x"], MAIN["y"], z, MAIN["w"], MAIN["h"], PCB_T))
    for _n, g, x, y, w, d, h in MAIN_PARTS:
        groups[g].append(box(MAIN["x"] + x, MAIN["y"] + y, z + PCB_T, w, d, h))
    fx, fy = front_origin()
    fz = FRONT["z"]
    groups["pcb"].append(box(fx, fy, fz, FRONT["w"], FRONT["h"], PCB_T))
    for n, g, x, y, w, d, h in FRONT_PARTS:
        if n.startswith("Connecteur FFC"):   # au dos de la carte B
            groups[g].append(box(fx + x, fy + y, fz - h, w, d, h))
        else:
            groups[g].append(box(fx + x, fy + y, fz + PCB_T, w, d, h))
    # nappe FFC entre les deux connecteurs (repère visuel)
    groups["nappe"].append(box(MAIN["x"] + 19, MAIN["y"] + 52, MAIN["z"] + PCB_T + 2.5, 10, 0.3,
                               fz - 2.5 - MAIN["z"] - PCB_T - 2.5))
    return {k: Compound(children=v) for k, v in groups.items() if v}


def cutouts(case):
    """Découpes à faire dans le boîtier acheté (gabarit de perçage)."""
    t = BOX["wall"]
    mx, my, mz = MAIN["x"], MAIN["y"], MAIN["z"] + PCB_T
    cuts = []
    for name, _g, x, y, w, d, h in MAIN_PARTS:
        if y < 0.5 and name.startswith(("RJ45", "USB", "Bornier")):
            # face du bas (y = 0) : ouverture pour la prise ou l'entrée des fils
            zz = mz + (h * 0.15 if name.startswith("Bornier") else 0)
            hh = h * 0.6 if name.startswith("Bornier") else h
            cuts.append(box(mx + x - 0.4, -1, zz - 0.4, w + 0.8, t + 2, hh + 0.8))
        if y + d > MAIN["h"] - 0.5 and name.startswith("Bornier"):
            # face du haut (y = H) : entrée des fils du shunt et du CAN
            cuts.append(box(mx + x - 0.4, BOX["H"] - t - 1, mz + h * 0.15 - 0.4, w + 0.8, t + 2, h * 0.6 + 0.8))
        if name.startswith("Bornier"):
            # trous de tournevis dans l'épaulement avant, au-dessus des vis
            n = round(w / 3.5)
            for i in range(n):
                cx = mx + x + 1.75 + i * 3.5
                cuts.append(box(cx - 1.2, my + y + 2.5, BOX["base_d"] - t - 1, 2.4, 3.0, t + 2))
    fx, fy = front_origin()
    for name, _g, x, y, w, d, _h in FRONT_PARTS:
        if name == "Voyant RGB":
            cuts.append(box(fx + x - 0.1, fy + y - 0.1, BOX["D"] - t - 1, 3.2, 3.2, t + 2))
        elif name == "Bouton appairage":
            cuts.append(box(fx + x + 0.5, fy + y + 0.5, BOX["D"] - t - 1, 5, 5, t + 2))
        elif name.startswith("USB-C vertical"):
            cuts.append(box(fx + x, fy + y + 0.3, BOX["D"] - t - 1, 9, 3.4, t + 2))
        elif name == "Bouton reset":
            cuts.append(box(fx + x + 1.2, fy + y + 0.7, BOX["D"] - t - 1, 1.6, 1.6, t + 2))
    for c in cuts:
        case -= c
    return case


def check(groups):
    """Contrôles d'encombrement simples."""
    msgs = []
    top_base = BOX["base_d"] - BOX["wall"]
    for name, _g, x, y, w, d, h in MAIN_PARTS:
        top = MAIN["z"] + PCB_T + h
        in_front = BOX["H"] / 2 - BOX["front_h"] / 2 + BOX["wall"] <= MAIN["y"] + y and \
            MAIN["y"] + y + d <= BOX["H"] / 2 + BOX["front_h"] / 2 - BOX["wall"]
        limit = BOX["D"] - BOX["wall"] if in_front else top_base
        if top > limit:
            msgs.append(f"TROP HAUT : {name} ({top:.1f} > {limit:.1f} mm)")
        if MAIN["x"] + x + w > BOX["W"] - BOX["wall"] + 0.01 or MAIN["x"] + x < BOX["wall"] - 0.01:
            msgs.append(f"DÉBORDE EN X : {name}")
    fx, fy = front_origin()
    for name, _g, x, y, w, d, h in FRONT_PARTS:
        if name.startswith("Connecteur"):
            continue
        top = FRONT["z"] + PCB_T + h
        if top > BOX["D"] - BOX["wall"] + 0.01:
            msgs.append(f"TROP HAUT (carte B) : {name} ({top:.1f} mm)")
    yb0, yb1 = fy, fy + FRONT["h"]
    for name, _g, x, y, w, d, h in MAIN_PARTS:
        y0, y1 = MAIN["y"] + y, MAIN["y"] + y + d
        top = MAIN["z"] + PCB_T + h
        if y1 > yb0 and y0 < yb1 and top > FRONT["z"] - 3 and not name.startswith("Connecteur"):
            msgs.append(f"TOUCHE LA CARTE B : {name}")
    lo = (BOX["H"] - BOX["front_h"]) / 2 + BOX["wall"]
    if yb0 < lo - 0.01 or yb1 > BOX["H"] - lo + 0.01:
        msgs.append("CARTE B TROP HAUTE pour la face avant")
    return msgs


def render(case, groups):
    with tempfile.TemporaryDirectory() as tmp:
        cut = case - box(-1, -1, -1, BOX["W"] / 2 + 1, BOX["H"] + 2, BOX["D"] + 2)   # demi-boîtier coupé
        export_stl(case, f"{tmp}/case.stl")
        export_stl(cut, f"{tmp}/cut.stl")
        for k, v in groups.items():
            export_stl(v, f"{tmp}/{k}.stl")
        colors = {"pcb": "[0.10,0.42,0.24]", "conn": "[0.55,0.57,0.60]", "bornier": "[0.10,0.45,0.75]",
                  "module": "[0.82,0.83,0.85]", "ci": "[0.15,0.15,0.17]", "nappe": "[0.85,0.65,0.20]"}
        parts = "\n".join(f'color({c}) import("{tmp}/{k}.stl");' for k, c in colors.items() if k in groups)
        scenes = {
            "rendu-coupe": f'color([0.93,0.93,0.90]) import("{tmp}/cut.stl");\n{parts}',
            "rendu-ferme": f'color([0.93,0.93,0.90]) import("{tmp}/case.stl");',
            "rendu-cartes": parts,
            "rendu-dessous": f'color([0.93,0.93,0.90]) import("{tmp}/case.stl");\n{parts}',
        }
        cams = {"rendu-coupe": "60,0,320", "rendu-ferme": "55,0,30", "rendu-cartes": "35,0,20",
                "rendu-dessous": "110,0,20"}
        for name, scad in scenes.items():
            p = f"{tmp}/{name}.scad"
            with open(p, "w") as f:
                f.write(scad)
            rx, ry, rz = cams[name].split(",")
            subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1600x1200x24", "openscad", "-o",
                            os.path.join(OUT, name + ".png"), "--imgsize=1400,1000", "--viewall", "--autocenter",
                            f"--camera=0,0,0,{rx},{ry},{rz},0", "--colorscheme=Tomorrow", p],
                           check=True, capture_output=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    case = cutouts(make_case())
    groups = place_main()
    export_step(case, os.path.join(OUT, "boitier-din-decoupes.step"))
    export_stl(case, os.path.join(OUT, "boitier-din-decoupes.stl"))
    export_step(Compound(children=[case, *groups.values()]), os.path.join(OUT, "assemblage-din.step"))
    for m in check(groups):
        print(m)
    render(case, groups)
    print("ok :", sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
