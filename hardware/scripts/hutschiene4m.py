"""
TES-HOME Hub rév. 0.3 « rail DIN 4 modules » : boîtier 71 × 90 × 58 mm.

Deux cartes empilées :
  - carte A « puissance et bus » (65 × 84 mm) contre le fond : alimentation 10-60 V, Ethernet W5500 + RJ45,
    RS485 isolé, RS232, CAN isolé, mesure de la batterie (tension, shunt), horloge + pile, buzzer, et la
    détection du secteur 230 V dans une zone isolée ;
  - carte B « radio et façade » (65 × 40 mm) sous la face avant : ESP32-S3, ESP32-H2, voyant d'état,
    voyant secteur, boutons, USB-C vertical.
  Les deux cartes sont reliées par une nappe FFC 30 voies et trois entretoises nylon.

Règle de câblage : toute la basse tension par la face du bas (réseau local, batterie, liaisons, CAN, shunt),
le secteur 230 V seul par la face du haut.

ATTENTION : profil intérieur supposé (parois 2 mm, gradin à 34 mm, face avant 45 mm, logement de rail 5 mm),
à confirmer sur un échantillon de boîtier 4 modules.
Usage : python3 -I hardware/scripts/hutschiene4m.py   → hardware/hutschiene-4m/
"""
import os
import subprocess
import tempfile

from build123d import Align, Box, Compound, Pos, export_step, export_stl

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "hutschiene-4m"))

BOX = {
    "W": 71.0, "H": 90.0, "D": 58.0,   # extérieur, 4 modules
    "wall": 2.0,                       # supposé
    "base_d": 34.0,                    # supposé
    "front_h": 45.0,                   # face avant normalisée 45 mm
    "rail_d": 5.0,                     # profondeur du logement du rail au dos (supposé)
}
PCB_T = 1.6
MAIN = {"x": 3.0, "y": 3.0, "w": 65.0, "h": 84.0, "z": 9.0}       # carte A
FRONT = {"w": 65.0, "h": 40.0, "z": 44.0}                          # carte B, centrée en Y

# Vis de la carte A et entretoises nylon M2 entre les cartes (coordonnées boîtier)
SCREWS_A = [(5.5, 23.5), (65.5, 29.0), (5.5, 84.0), (31.0, 84.0)]
STANDOFFS = [(5.0, 37.3), (65.5, 37.0), (29.0, 62.0)]
# Zone 230 V de la carte A (coordonnées carte) : rien d'autre ne doit s'y trouver ni s'en approcher à moins de 8 mm
MAINS_ZONE = {"x": 41.0, "y": 60.0, "w": 24.0, "h": 24.0, "gap": 8.0}

# (nom, groupe, x, y, largeur, profondeur Y, hauteur Z), coordonnées carte
MAIN_PARTS = [
    # face du bas : toute la basse tension
    ("RJ45 LAN", "conn", 0.5, -4, 16, 21, 13.5),
    ("Bornier alim 10-60 V (2 pts 3,5 mm)", "bornier", 17.5, 0, 7.0, 8, 9),
    ("Bornier bus A/B/TX/RX/GND (5 pts 3,5 mm)", "bornier", 25.5, 0, 17.5, 8, 9),
    ("Bornier CAN H/L/GND (3 pts 3,5 mm)", "bornier", 44.0, 0, 10.5, 8, 9),
    ("Bornier shunt S+/S− (2 pts 3,5 mm)", "bornier", 55.5, 0, 7.0, 8, 9),
    ("W5500", "ci", 4, 24, 7, 7, 1.4),
    ("Q1 anti-inversion", "ci", 18, 10, 5.2, 6.2, 1.1),
    ("TVS d'entrée", "ci", 24.5, 10.5, 4.4, 3.6, 2.3),
    ("LM5164", "ci", 19, 19.5, 4.9, 3.9, 1.6),
    ("Condensateurs entrée", "ci", 26, 21.5, 10, 6, 6.0),
    ("Inductance L1", "ci", 17, 29, 12.5, 12.5, 6.0),
    ("TPS62162", "ci", 34, 30, 6, 4, 1.2),
    ("ADS1115 (tension batterie)", "ci", 35, 36.5, 3.0, 3.0, 1.1),
    ("ADM2587E", "ci", 31, 10, 12.8, 10.3, 2.65),
    ("MAX3232E", "ci", 38, 22.5, 9.9, 3.9, 1.75),
    ("ISOW1044 (CAN isolé)", "ci", 46, 10.5, 12.8, 10.3, 2.65),
    ("INA228 (courant batterie)", "ci", 60, 10, 3.0, 3.0, 1.1),
    ("PCF85063 (horloge)", "ci", 47, 31, 4.9, 3.9, 1.6),
    ("Pile CR1220", "ci", 45, 38, 13, 13, 4),
    ("Buzzer", "ci", 5, 36, 9, 9, 5),
    ("Connecteur FFC 30 voies", "conn", 22.5, 46, 19.5, 5, 2.5),
    # face du haut : zone 230 V, détection du secteur seulement
    ("Bornier secteur L/N (2 pts 5,08 mm)", "bornier", 50, 76, 10.2, 8, 9),
    ("Varistance", "ci", 52, 67, 8, 4.5, 10),
    ("Résistance fusible", "ci", 51, 61.5, 9.5, 3.5, 3.5),
    ("Résistances 3 × 68 kΩ", "ci", 43.5, 61.5, 3.2, 9.6, 0.6),
    ("Optocoupleur LTV-814S", "ci", 32, 71, 10, 4.6, 3.5),
]
FRONT_PARTS = [
    ("ESP32-S3-WROOM-1", "module", 1, 14.5, 18, 25.5, 3.1),
    ("ESP32-H2-MINI-1", "module", 50.5, 23.4, 13.2, 16.6, 2.4),
    ("Voyant RGB", "ci", 20.5, 11, 3, 3, 1),
    ("Voyant secteur", "ci", 41.5, 11, 3, 3, 1),
    ("Bouton appairage", "ci", 29.5, 4, 6, 6, 9),
    ("Bouton reset", "ci", 45, 5, 4, 3, 9),
    ("USB-C vertical (hauteur 10 mm)", "conn", 4, 3, 9, 4, 10),
    ("Connecteur FFC 30 voies", "conn", 22.75, 25, 19.5, 5, 2.5),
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
    groups["nappe"].append(box(MAIN["x"] + 24.5, MAIN["y"] + 48, MAIN["z"] + PCB_T + 2.5, 15.5, 0.3,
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
            pitch = 5.08 if "5,08" in name else 3.5
            n = round(w / pitch)
            for i in range(n):
                cx = mx + x + pitch / 2 + i * pitch
                cuts.append(box(cx - 1.2, my + y + 2.5, BOX["base_d"] - t - 1, 2.4, 3.0, t + 2))
    fx, fy = front_origin()
    for name, _g, x, y, w, d, _h in FRONT_PARTS:
        if name.startswith("Voyant"):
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
    rects = [(n, x, y, w, d) for n, _g, x, y, w, d, _h in MAIN_PARTS]
    rects += [("vis", sx - MAIN["x"] - 2, sy - MAIN["y"] - 2, 4, 4) for sx, sy in SCREWS_A]
    rects += [("entretoise", sx - MAIN["x"] - 2, sy - MAIN["y"] - 2, 4, 4) for sx, sy in STANDOFFS]
    for i, (n, x, y, w, d) in enumerate(rects):
        if x < 0 or x + w > MAIN["w"] or y + d > MAIN["h"]:
            msgs.append(f"HORS CARTE A : {n}")
        for n2, x2, y2, w2, d2 in rects[i + 1:]:
            if x < x2 + w2 and x + w > x2 and y < y2 + d2 and y + d > y2:
                msgs.append(f"CHEVAUCHEMENT carte A : {n} / {n2}")
    z = MAINS_ZONE
    hv = ("Bornier secteur", "Varistance", "Résistance fusible", "Résistances 3", "Optocoupleur")
    for n, x, y, w, d in rects:
        inside = x >= z["x"] and y >= z["y"]
        if n.startswith(hv):
            if not inside and not n.startswith("Optocoupleur"):
                msgs.append(f"230 V HORS ZONE : {n}")
        elif x + w > z["x"] - z["gap"] and y + d > z["y"] - z["gap"]:
            msgs.append(f"TROP PRÈS DE LA ZONE 230 V : {n}")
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
