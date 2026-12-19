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
import json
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

# Le placement vient de KiCad : carte_din.py écrit implantation.json (contour réel de chaque composant,
# trous de fixation). Ici on ne garde que le nom, le groupe, la référence KiCad et la hauteur.
with open(os.path.join(HERE, "..", "kicad-din", "implantation.json"), encoding="utf-8") as _f:
    IMPL = json.load(_f)

# (nom, groupe, références KiCad, hauteur Z)
PARTS_A = [
    # face du bas : toute la basse tension
    ("RJ45 LAN", "conn", ["J2"], 13.5),
    ("Bornier alim 10-60 V (2 pts 3,5 mm)", "bornier", ["J1"], 9),
    ("Bornier bus, CAN et shunt (10 pts 3,5 mm)", "bornier", ["J3"], 9),
    ("W5500", "ci", ["U5"], 1.4),
    ("Fusible réarmable", "ci", ["F1"], 1.2),
    ("TVS d'entrée", "ci", ["D1"], 2.3),
    ("Q1 anti-inversion", "ci", ["Q1"], 1.1),
    ("ADM2587E", "ci", ["U6"], 2.65),
    ("ISOW1044 (CAN isolé)", "ci", ["U12"], 2.65),
    ("INA228 (courant batterie)", "ci", ["U11"], 1.1),
    ("ADS1115 (tension batterie)", "ci", ["U10"], 1.1),
    ("MAX3232E", "ci", ["U7"], 1.75),
    ("PCF85063 (horloge)", "ci", ["U9"], 1.6),
    ("Pile CR1220 (debout)", "ci", ["BT1"], 13.5),
    ("Connecteur FFC 30 voies", "conn", ["J9"], 2.5),
    # haut de la carte, côté gauche : alimentation à découpage
    ("Condensateurs entrée", "ci", ["C1A", "C1B"], 2.5),
    ("LM5164", "ci", ["U1"], 1.6),
    ("Inductance L1", "ci", ["L1"], 6.0),
    ("TPS62162", "ci", ["U2", "L2"], 1.2),
    ("Buzzer", "ci", ["BZ1"], 5),
    # haut de la carte, côté droit : zone 230 V, détection du secteur seulement
    ("Bornier secteur L/N (2 pts 5,08 mm)", "bornier", ["J8"], 12),
    ("Varistance", "ci", ["RV1"], 10),
    ("Résistance fusible", "ci", ["F4"], 3.5),
    ("Résistances 3 × 68 kΩ", "ci", ["R39", "R40", "R42"], 0.6),
    ("Optocoupleur LTV-814S", "ci", ["U13"], 3.5),
]
PARTS_B = [
    ("ESP32-S3-WROOM-1", "module", ["U3"], 3.1),
    ("ESP32-H2-MINI-1", "module", ["U4"], 2.4),
    ("Voyant RGB", "ci", ["D6"], 1),
    ("Voyant secteur", "ci", ["D13"], 1),
    ("Bouton appairage", "ci", ["SW1"], 9),
    ("Bouton reset", "ci", ["SW2"], 9),
    ("USB-C vertical (hauteur 10 mm)", "conn", ["J5"], 10),
    ("Connecteur FFC 30 voies", "conn", ["J10"], 2.5),
]


def _rects(parts, carte):
    out = []
    for name, group, refs, h in parts:
        r = [IMPL[carte]["pieces"][ref]["rect"] for ref in refs]
        x0, y0 = min(v[0] for v in r), min(v[1] for v in r)
        x1, y1 = max(v[2] for v in r), max(v[3] for v in r)
        out.append((name, group, round(x0, 2), round(y0, 2), round(x1 - x0, 2), round(y1 - y0, 2), h))
    return out


# (nom, groupe, x, y, largeur, profondeur Y, hauteur Z), coordonnées carte
MAIN_PARTS = _rects(PARTS_A, "a")
FRONT_PARTS = _rects(PARTS_B, "b")
# nom → (x de la borne 1, pas signé, nombre de bornes), coordonnées carte : pour les trous de tournevis
BORNES = {
    "Bornier alim": (IMPL["a"]["pieces"]["J1"]["p1"][0], 3.5, 2),
    "Bornier bus": (IMPL["a"]["pieces"]["J3"]["p1"][0], 3.5, 10),
    "Bornier secteur": (IMPL["a"]["pieces"]["J8"]["p1"][0], -5.08, 2),
}
# Vis de la carte A et entretoises nylon M2 entre les cartes (coordonnées boîtier)
SCREWS_A = [(MAIN["x"] + x, MAIN["y"] + y) for x, y in (IMPL["a"]["trous"][h] for h in IMPL["a"]["vis"])]
STANDOFFS = [(MAIN["x"] + x, MAIN["y"] + y) for x, y in (IMPL["a"]["trous"][h] for h in IMPL["a"]["entretoises"])]
# Zone 230 V de la carte A (coordonnées carte) : rien d'autre ne doit s'y trouver ni s'en approcher à moins de 8 mm
_z = IMPL["a"]["zone_230V"]
MAINS_ZONE = {"x": _z["x"], "y": _z["y"], "w": MAIN["w"] - _z["x"], "h": MAIN["h"] - _z["y"], "gap": _z["gap"]}


def bornes(name):
    """Positions x (carte) des bornes d'un bornier."""
    for k, (x1, pitch, n) in BORNES.items():
        if name.startswith(k):
            return [x1 + i * pitch for i in range(n)]
    raise KeyError(name)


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
    j9 = next(p for p in MAIN_PARTS if p[0].startswith("Connecteur FFC"))
    groups["nappe"].append(box(MAIN["x"] + j9[2] + (j9[4] - 15.5) / 2, MAIN["y"] + j9[3] - 1.0,
                               MAIN["z"] + PCB_T + 1.0, 15.5, 0.3, fz - 1.0 - MAIN["z"] - PCB_T - 1.0))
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
            for bx_ in bornes(name):
                yy = my + y + 2.5 if y < 0.5 else my + y + d - 5.5
                cuts.append(box(mx + bx_ - 1.2, yy, BOX["base_d"] - t - 1, 2.4, 3.0, t + 2))
    fx, fy = front_origin()
    for name, _g, x, y, w, d, _h in FRONT_PARTS:
        cx, cy = fx + x + w / 2, fy + y + d / 2
        if name.startswith("Voyant"):
            cuts.append(box(cx - 1.6, cy - 1.6, BOX["D"] - t - 1, 3.2, 3.2, t + 2))
        elif name == "Bouton appairage":
            cuts.append(box(cx - 2.5, cy - 2.5, BOX["D"] - t - 1, 5, 5, t + 2))
        elif name.startswith("USB-C vertical"):
            cuts.append(box(cx - 4.5, cy - 1.7, BOX["D"] - t - 1, 9, 3.4, t + 2))
        elif name == "Bouton reset":
            cuts.append(box(cx - 0.8, cy - 0.8, BOX["D"] - t - 1, 1.6, 1.6, t + 2))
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
        over = 1.5 if n.startswith("Bornier") else 0.0        # les embases dépassent un peu du bord, vers la paroi
        if x < 0 or x + w > MAIN["w"] or y + d > MAIN["h"] + over:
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
