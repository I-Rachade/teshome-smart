"""
TES-HOME Hub rév. 0.2 « Hutschiene / rail DIN » : concept 3D dans le boîtier ABS 90 × 84 × 57 mm
(Alibaba, Shenzhen Kelaimei, modèle 0-05, IP54).

ATTENTION : la page du vendeur ne donne que les cotes extérieures. Le profil intérieur ci-dessous
(gradins, épaisseur de paroi, hauteur de la face avant de 45 mm) est celui des boîtiers rail DIN
courants et doit être remplacé par les cotes mesurées sur un échantillon ou le plan du vendeur.
Toutes les cotes sont dans BOX ci-dessous.

Axes : X le long du rail (84 mm), Y vertical (90 mm, y = 0 en bas), Z profondeur (z = 0 contre le rail).
Usage : python3 -I hardware/scripts/hutschiene.py   → hardware/hutschiene/*.step, *.stl, *.png
"""
import os
import subprocess
import tempfile

from build123d import Align, Box, Compound, Pos, export_step, export_stl

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "hutschiene"))

BOX = {
    "W": 84.0, "H": 90.0, "D": 57.0,   # extérieur (vendeur)
    "wall": 2.0,                       # supposé
    "base_d": 34.0,                    # profondeur du corps large avant le gradin (supposé)
    "front_h": 45.0,                   # face avant normalisée 45 mm (supposé)
}
PCB_T = 1.6
MAIN = {"x": 3.0, "y": 3.0, "w": 78.0, "h": 84.0, "z": 5.0}      # carte principale, face composants vers l'avant
FRONT = {"w": 40.0, "h": 40.0, "z": 50.0}                          # carte de façade (voyant, boutons)


def box(x, y, z, w, d, h):
    return Pos(x, y, z) * Box(w, d, h, align=(Align.MIN, Align.MIN, Align.MIN))


def make_case():
    W, H, D, t, bd, fh = (BOX[k] for k in ("W", "H", "D", "wall", "base_d", "front_h"))
    y0 = (H - fh) / 2
    outer = box(0, 0, 0, W, H, bd) + box(0, y0, bd - 0.01, W, fh, D - bd + 0.01)
    inner = box(t, t, t, W - 2 * t, H - 2 * t, bd - t + 0.01) + \
        box(t, y0 + t, bd - 0.5, W - 2 * t, fh - 2 * t, D - bd - t + 0.5)
    case = outer - inner
    # Rainure du rail DIN 35 mm au dos (repère visuel)
    case -= box(-1, (H - 35) / 2, -0.01, W + 2, 35, 1.0)
    return case


# Composants : (nom, groupe, x, y, largeur, profondeur Y, hauteur Z) sur la carte principale, coordonnées carte
MAIN_PARTS = [
    ("RJ45 LAN", "conn", 1, -4, 16, 21, 13.5),
    ("Bornier alim 12-60 V (2 pts)", "bornier", 21, 0, 10.2, 8, 10),
    ("Bornier RS485 A/B/GND (3 pts)", "bornier", 34, 0, 15.2, 8, 10),
    ("Bornier RS232 TX/RX/GND (3 pts)", "bornier", 52, 0, 15.2, 8, 10),
    ("USB-C", "conn", 69.5, -1.5, 9, 7.5, 3.3),
    ("ESP32-S3-WROOM-1", "module", 3, 58.5, 18, 25.5, 3.1),
    ("ESP32-H2-MINI-1", "module", 58, 67.4, 13.2, 16.6, 2.4),
    ("W5500", "ci", 5, 28, 7, 7, 1.4),
    ("ADM2587E", "ci", 35, 20, 12.8, 10.3, 2.65),
    ("MAX3232E", "ci", 54, 22, 9.9, 3.9, 1.75),
    ("LM5164 + L1", "ci", 22, 36, 14, 12.5, 6.0),
    ("TPS62162", "ci", 40, 40, 6, 4, 1.2),
    ("Pile CR1220", "ci", 52, 44, 13, 13, 4),
    ("Buzzer", "ci", 26, 52, 9, 9, 5),
    ("Nappe 2x5 vers façade", "conn", 32, 66, 12.7, 5, 9),
]
FRONT_PARTS = [
    ("Voyant RGB", "ci", 18.5, 28, 3, 3, 1),
    ("Bouton appairage", "ci", 8, 10, 6, 6, 5),
    ("Bouton reset", "ci", 28, 10, 4, 3, 2.5),
    ("Nappe 2x5", "conn", 13.6, 2, 12.7, 5, 9),
]


def place_main():
    groups = {"pcb": [], "conn": [], "bornier": [], "module": [], "ci": []}
    z = MAIN["z"]
    groups["pcb"].append(box(MAIN["x"], MAIN["y"], z, MAIN["w"], MAIN["h"], PCB_T))
    for _n, g, x, y, w, d, h in MAIN_PARTS:
        groups[g].append(box(MAIN["x"] + x, MAIN["y"] + y, z + PCB_T, w, d, h))
    fx = (BOX["W"] - FRONT["w"]) / 2
    fy = (BOX["H"] - FRONT["h"]) / 2
    fz = FRONT["z"]
    groups["pcb"].append(box(fx, fy, fz, FRONT["w"], FRONT["h"], PCB_T))
    for _n, g, x, y, w, d, h in FRONT_PARTS:
        if g == "conn":   # la nappe est soudée au dos de la carte de façade
            groups[g].append(box(fx + x, fy + y, fz - h, w, d, h))
        else:
            groups[g].append(box(fx + x, fy + y, fz + PCB_T, w, d, h))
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
        if name.startswith("Bornier"):
            # trous de tournevis dans l'épaulement avant, au-dessus des vis
            n = round(w / 5.08)
            for i in range(n):
                cx = mx + x + 2.54 + i * 5.08
                cuts.append(box(cx - 1.75, my + y + 2.5, BOX["base_d"] - t - 1, 3.5, 3.5, t + 2))
    fx = (BOX["W"] - FRONT["w"]) / 2
    fy = (BOX["H"] - FRONT["h"]) / 2
    for name, _g, x, y, w, d, _h in FRONT_PARTS:
        if name == "Voyant RGB":
            cuts.append(box(fx + x - 0.1, fy + y - 0.1, BOX["D"] - t - 1, 3.2, 3.2, t + 2))
        elif name == "Bouton appairage":
            cuts.append(box(fx + x + 0.5, fy + y + 0.5, BOX["D"] - t - 1, 5, 5, t + 2))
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
    return msgs


def render(case, groups):
    with tempfile.TemporaryDirectory() as tmp:
        cut = case - box(-1, -1, -1, BOX["W"] / 2 + 1, BOX["H"] + 2, BOX["D"] + 2)   # demi-boîtier coupé
        export_stl(case, f"{tmp}/case.stl")
        export_stl(cut, f"{tmp}/cut.stl")
        for k, v in groups.items():
            export_stl(v, f"{tmp}/{k}.stl")
        colors = {"pcb": "[0.10,0.42,0.24]", "conn": "[0.55,0.57,0.60]", "bornier": "[0.10,0.45,0.75]",
                  "module": "[0.82,0.83,0.85]", "ci": "[0.15,0.15,0.17]"}
        parts = "\n".join(f'color({c}) import("{tmp}/{k}.stl");' for k, c in colors.items() if k in groups)
        scenes = {
            "rendu-coupe": f'color([0.93,0.93,0.90]) import("{tmp}/cut.stl");\n{parts}',
            "rendu-ferme": f'color([0.93,0.93,0.90]) import("{tmp}/case.stl");',
            "rendu-cartes": parts,
            "rendu-dessous": f'color([0.93,0.93,0.90]) import("{tmp}/case.stl");\n{parts}',
        }
        cams = {"rendu-coupe": "60,0,320", "rendu-ferme": "55,0,30", "rendu-cartes": "35,0,20",
                "rendu-dessous": "110,0,10"}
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
