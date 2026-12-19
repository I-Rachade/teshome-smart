#!/usr/bin/env python3
"""Boîtier rail DIN 4 modules à imprimer en 3D, pour les cartes A et B de hardware/kicad-din (rév. 0.3).

Même enveloppe que hutschiene4m.py (71 × 90 × 58 mm), mais découpée en pièces qui s'impriment et se montent :

  socle        dos, clip de rail intégré (languette souple), colonnettes de la carte A
  capot        gradins et façade, toutes les ouvertures, colonnettes de la carte B
  entretoise   × 3, entre la carte A et la carte B
  poussoir     × 1, bouton d'appairage
  guide        × 2, guides de lumière (filament transparent)

Empilement aux trois points H5, H6, H7 de la carte A (mêmes x, y que les trous de la carte B) :
  vis par le dos → socle → carte A → entretoise ← carte B ← colonnette du capot ← vis par la façade
Les deux vis du dos (H5, H6) et les trois vis de façade serrent le capot sur le socle. H7 n'a pas de vis
au dos, sa tête tomberait dans la gorge du rail.

Lancer : python3 -I hardware/scripts/boitier_impression.py
Sortie : hardware/hutschiene-4m/impression-3d/
"""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from build123d import Align, Box, Compound, Cylinder, Pos, Rot, RectangleRounded, export_step, export_stl, extrude

import hutschiene4m as H

OUT = os.path.join(H.OUT, "impression-3d")
IMPL = H.IMPL
W, HT, D, T = H.BOX["W"], H.BOX["H"], H.BOX["D"], H.BOX["wall"]
BD, FH = H.BOX["base_d"], H.BOX["front_h"]
Y0 = (HT - FH) / 2                                   # bas de la façade
MX, MY = H.MAIN["x"], H.MAIN["y"]
ZA = H.MAIN["z"]                                     # dessous de la carte A
ZA_TOP = ZA + H.PCB_T
FX, FY = H.front_origin()
ZB = H.FRONT["z"]                                    # dessous de la carte B
ZB_TOP = ZB + H.PCB_T

JEU = 0.2                                            # jeu d'emboîtement entre deux pièces imprimées
PLAQUE = 2.0                                         # épaisseur du dos
RAIL = {"y0": 27.0, "y1": 63.0, "gorge": 7.0, "prof": 5.0, "sol": 2.0, "dent": 3.4}
D_VIS, D_PASSAGE = 1.8, 2.3                          # vis M2 : avant-trou autotaraudeur, passage
D_PUITS, D_FRAISAGE = 4.3, 4.6                       # logement de la tête : en façade, au dos

box = H.box


def cyl(x, y, z0, z1, d):
    return Pos(x, y, z0) * Cylinder(d / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def a(ref):
    x, y = IMPL["a"]["trous"][ref]
    return MX + x, MY + y


def centre_b(ref):
    x0, y0, x1, y1 = IMPL["b"]["pieces"][ref]["rect"]
    return FX + (x0 + x1) / 2, FY + (y0 + y1) / 2


VIS_A = [a(h) for h in IMPL["a"]["vis"]]             # H1..H4 : carte A vissée sur le socle
PILES = [a(h) for h in IMPL["a"]["entretoises"]]     # H5..H7 : empilement socle, A, entretoise, B, capot
LED = [centre_b("D6"), centre_b("D13")]
BP, RST, USB = centre_b("SW1"), centre_b("SW2"), centre_b("J5")
H_BOUTON = next(p[6] for p in H.FRONT_PARTS if p[0] == "Bouton appairage")
H_LED = next(p[6] for p in H.FRONT_PARTS if p[0] == "Voyant RGB")


def rect_a(ref):
    x0, y0, x1, y1 = IMPL["a"]["pieces"][ref]["rect"]
    return MX + x0, MX + x1


RJ = rect_a("J2")
BORNES_BAS = (rect_a("J1")[0], rect_a("J3")[1])
SECTEUR = rect_a("J8")
ENC_BAS = (RJ[0] - 0.4, BORNES_BAS[1] + 0.4)         # encoche du capot, extrémité basse
ENC_HAUT = (SECTEUR[0] - 0.4, SECTEUR[1] + 0.4)      # encoche du capot, extrémité haute
Z_ENC_RJ = ZA_TOP + 13.5 + 0.5
Z_ENC_BORNES = ZA_TOP + 12.4
Z_ENC_SECTEUR = ZA_TOP + 16.5


def capot():
    ext = box(0, 0, 0, W, HT, BD) + box(0, Y0, BD - 0.01, W, FH, D - BD + 0.01)
    cav = box(T, T, -1, W - 2 * T, HT - 2 * T, BD - T + 1) + \
        box(T, Y0 + T, BD - T - 0.01, W - 2 * T, FH - 2 * T, D - BD + 0.01)
    c = ext - cav
    # butées du socle sur les deux flancs, en escalier pour s'imprimer sans support (façade sur le plateau)
    for x0, s in ((T, 1), (W - T, -1)):
        for z, h, p in ((PLAQUE + 0.1, 1.0, 0.5), (PLAQUE + 1.1, 0.2, 0.33), (PLAQUE + 1.3, 0.2, 0.17)):
            c += box(x0 if s > 0 else x0 - p, T, z, p, HT - 2 * T, h)
    # encoches ouvertes vers le dos : le capot descend par-dessus les connecteurs
    c -= box(ENC_BAS[0], -1, -1, RJ[1] + 0.4 - ENC_BAS[0], T + 1.01, Z_ENC_RJ + 1)
    c -= box(RJ[1] + 0.4 - 0.01, -1, -1, ENC_BAS[1] - RJ[1] - 0.4 + 0.01, T + 1.01, Z_ENC_BORNES + 1)
    c -= box(ENC_HAUT[0], HT - T - 0.01, -1, ENC_HAUT[1] - ENC_HAUT[0], T + 1.01, Z_ENC_SECTEUR + 1)
    zi = D - T                                        # dessous de la façade
    # colonnettes de la carte B, avec puits pour la tête de vis en façade
    for x, y in PILES:
        c += cyl(x, y, ZB_TOP, zi + 0.01, 5.0)
    for x, y in PILES:
        c -= cyl(x, y, ZB_TOP + 3.4, D + 1, D_PUITS)
        c -= cyl(x, y, ZB_TOP - 1, D, D_PASSAGE)
    # cheminées des voyants : elles guident la lumière et tiennent le guide transparent
    for x, y in LED:
        c += cyl(x, y, ZB_TOP + H_LED + 1.4, zi + 0.01, 5.0)
        c -= cyl(x, y, ZB_TOP, D + 1, 3.4)
    c -= cyl(BP[0], BP[1], zi - 1, D + 1, 5.4)        # bouton d'appairage
    c -= cyl(RST[0], RST[1], zi - 1, D + 1, 2.2)      # trou de réinitialisation
    c -= Pos(USB[0], USB[1], zi - 1) * extrude(RectangleRounded(13.0, 7.0, 2.0), T + 2)
    return c


def socle():
    x0, x1 = T + JEU, W - T - JEU
    s = box(x0, T + JEU, 0, x1 - x0, HT - 2 * T - 2 * JEU, PLAQUE)
    # bouchons des encoches du capot, sous les connecteurs
    b0, b1 = ENC_BAS[0] + 0.15, ENC_BAS[1] - 0.15
    s += box(b0, 0, 0, b1 - b0, T + JEU + 0.01, ZA - 0.4)
    s += box(b0, 0, 0, RJ[1] + 0.25 - b0, T, ZA_TOP - 0.2)              # plus haut sous la prise RJ45
    h0, h1 = ENC_HAUT[0] + 0.15, ENC_HAUT[1] - 0.15
    s += box(h0, HT - T - JEU - 0.01, 0, h1 - h0, T + JEU + 0.01, ZA - 0.4)
    # zone du rail : deux gorges pour les ailes du rail, un bloc plein entre les deux
    r = RAIL
    xz0, xz1 = T + 0.8, W - T - 0.8                   # en retrait des butées du capot
    zs = r["prof"] + r["sol"]
    s += box(xz0, r["y0"] - 1.6, 0, xz1 - xz0, r["y1"] - r["y0"] + 3.2, zs)
    s -= box(xz0 - 1, r["y0"], -1, xz1 - xz0 + 2, r["gorge"], r["prof"] + 1)
    s -= box(xz0 - 1, r["y1"] - r["gorge"], -1, xz1 - xz0 + 2, r["gorge"], r["prof"] + 1)
    # crochets fixes du haut
    for xa, xb in ((8.0, 27.0), (44.0, 63.0)):
        s += box(xa, r["y1"] - 2.4, 0, xb - xa, 2.4 + 0.01, r["dent"])
    # languette souple du bas : bras, dent, tirette
    ya0, ya1 = 21.8, 24.4                             # bras
    s -= box(10.0, 19.0, -1, 42.0, r["y0"] - 1.6 - 19.0, 20)            # couloir du bras
    s -= box(45.0, T + JEU, -1, 7.0, 21.0 - T - JEU - 1, 20)            # couloir de la tirette
    s -= box(45.0, -1, -1, 7.0, T + JEU + 1.01, r["dent"] + 0.4 + 1)    # elle passe sous le bouchon du bas
    s -= box(29.0, r["y0"] - 1.6 - 0.01, -1, 16.0, 1.6 + 0.02, r["dent"] + 0.3 + 1)   # passage de la dent
    s += box(9.0, ya0, 0, 37.0, ya1 - ya0, r["dent"])                   # bras, encastré à gauche
    dent = box(30.0, ya1 - 0.01, 0, 14.0, r["y0"] + 2.4 - ya1, r["dent"])
    for i in range(10):                               # chanfrein d'entrée en escalier, côté plateau
        dent -= box(29.0, r["y0"] + 2.4 - 2.0 + i * 0.2, i * 0.2 - 0.2, 16.0, 3.0, 0.2)
    s += dent
    tir = box(46.0 - 0.01, -5.0, 0, 4.6, ya1 + 5.0, r["dent"])
    tir -= box(47.3, -4.0, -1, 2.0, 3.0, 10)          # fente pour un tournevis
    s += tir
    # colonnettes de la carte A
    for x, y in VIS_A:
        s += cyl(x, y, 0, ZA, 5.0)
    for x, y in PILES:
        s += cyl(x, y, 0, ZA, 5.6)
    for x, y in VIS_A:
        s -= cyl(x, y, 1.0, ZA + 1, D_VIS)
    for x, y in PILES[:2]:                            # H5, H6 : vis par le dos, tête noyée dans le bloc
        s -= cyl(x, y, -1, r["prof"], D_FRAISAGE)
        s -= cyl(x, y, 0, ZA + 1, D_PASSAGE)
    # la colonnette H7 reste pleine : elle porte la carte, sans vis
    x, y = PILES[2]
    s -= box(x - 4, r["y1"] - r["gorge"], -1, 8, r["gorge"], r["prof"] + 1)     # la gorge reste libre dessous
    return s


def entretoise():
    return cyl(0, 0, 0, ZB - ZA_TOP, 4.5) - cyl(0, 0, -1, ZB - ZA_TOP + 1, D_VIS)


def poussoir():
    """Collerette entre le bouton et la façade, tige qui dépasse de 0,5 mm."""
    z0 = ZB_TOP + H_BOUTON + 0.1
    col = D - T - 0.3 - z0
    return cyl(0, 0, 0, col, 7.5) + cyl(0, 0, col - 0.01, D + 0.5 - z0, 5.0)


def guide():
    """Guide de lumière : collerette sous la cheminée, tige Ø 3 jusqu'au ras de la façade."""
    z_col = ZB_TOP + H_LED + 0.6
    z_chem = ZB_TOP + H_LED + 1.4
    return cyl(0, 0, 0, z_chem - z_col, 4.6) + cyl(0, 0, z_chem - z_col - 0.01, D - z_col, 3.0)


def assemblage():
    p = {"capot": capot(), "socle": socle()}
    p["entretoises"] = Compound(children=[Pos(x, y, ZA_TOP) * entretoise() for x, y in PILES])
    p["poussoir"] = Pos(BP[0], BP[1], ZB_TOP + H_BOUTON + 0.1) * poussoir()
    p["guides"] = Compound(children=[Pos(x, y, ZB_TOP + H_LED + 0.6) * guide() for x, y in LED])
    return p


def volume_commun(u, v):
    try:
        i = u & v
        return i.volume if i is not None else 0.0
    except Exception:
        return 0.0


def controle(p, groupes):
    msgs = []
    for n, s in p.items():
        solides = s.solids()
        if n in ("capot", "socle") and len(solides) != 1:
            msgs.append(f"{n} : {len(solides)} solides au lieu d'un")
        if not s.is_valid:
            msgs.append(f"{n} : géométrie invalide")
    noms = list(p)
    for i, u in enumerate(noms):
        for v in noms[i + 1:]:
            vol = volume_commun(p[u], p[v])
            if vol > 0.05:
                msgs.append(f"collision {u} / {v} : {vol:.2f} mm³")
    for n, s in p.items():
        for g, comp in groupes.items():
            if g == "nappe":
                continue
            vol = volume_commun(s, comp)
            if vol > 0.05:
                msgs.append(f"collision {n} / {g} : {vol:.2f} mm³")
    # petites pièces des cartes sous les colonnettes, les cheminées et les entretoises
    def touche(cx, cy, r, rect):
        x0, y0, x1, y1 = rect
        dx = max(x0 - cx, 0, cx - x1)
        dy = max(y0 - cy, 0, cy - y1)
        return dx * dx + dy * dy < r * r
    for ref, pc in IMPL["b"]["pieces"].items():
        if ref.startswith("H"):
            continue
        r = [FX + pc["rect"][0], FY + pc["rect"][1], FX + pc["rect"][2], FY + pc["rect"][3]]
        for x, y in PILES:
            if touche(x, y, 2.5 if not pc["dessous"] else 2.25, r):
                msgs.append(f"carte B : {ref} sous une colonnette ou une entretoise en ({x:.1f}, {y:.1f})")
    for ref, pc in IMPL["a"]["pieces"].items():
        if ref.startswith("H") or pc["dessous"]:
            continue
        r = [MX + pc["rect"][0], MY + pc["rect"][1], MX + pc["rect"][2], MY + pc["rect"][3]]
        for x, y in PILES:
            if touche(x, y, 2.25, r):
                msgs.append(f"carte A : {ref} sous une entretoise en ({x:.1f}, {y:.1f})")
    return msgs


def rendu(p, groupes):
    with tempfile.TemporaryDirectory() as tmp:
        for k, v in {**p, **groupes}.items():
            export_stl(v, f"{tmp}/{k}.stl")
        export_stl(p["capot"] - box(-1, -1, -1, W / 2 + 1, HT + 2, D + 2), f"{tmp}/capot-coupe.stl")
        coul = {"pcb": "[0.10,0.42,0.24]", "conn": "[0.55,0.57,0.60]", "bornier": "[0.10,0.45,0.75]",
                "module": "[0.82,0.83,0.85]", "ci": "[0.15,0.15,0.17]", "nappe": "[0.85,0.65,0.20]"}
        cartes = "\n".join(f'color({c}) import("{tmp}/{k}.stl");' for k, c in coul.items() if k in groupes)
        pieces = (f'color([0.35,0.38,0.42]) import("{tmp}/socle.stl");\n'
                  f'color([0.95,0.75,0.2]) import("{tmp}/entretoises.stl");\n'
                  f'color([0.9,0.3,0.2]) import("{tmp}/poussoir.stl");\n'
                  f'color([0.6,0.9,1.0]) import("{tmp}/guides.stl");\n')
        scenes = {
            "vue-ferme": (f'color([0.93,0.93,0.90]) import("{tmp}/capot.stl");\n{pieces}{cartes}', "60,0,25"),
            "vue-coupe": (f'color([0.93,0.93,0.90]) import("{tmp}/capot-coupe.stl");\n{pieces}{cartes}', "62,0,320"),
            "vue-socle": (f'color([0.35,0.38,0.42]) import("{tmp}/socle.stl");', "40,0,25"),
            "vue-dos": (f'color([0.93,0.93,0.90]) import("{tmp}/capot.stl");\n{pieces}', "180,0,180"),
            "vue-dos-3d": (f'color([0.35,0.38,0.42]) import("{tmp}/socle.stl");', "215,0,20"),
            "vue-capot-dedans": (f'color([0.93,0.93,0.90]) import("{tmp}/capot.stl");', "140,0,30"),
        }
        for nom, (scad, cam) in scenes.items():
            f = f"{tmp}/{nom}.scad"
            with open(f, "w") as fh:
                fh.write(scad)
            rx, ry, rz = cam.split(",")
            subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1600x1200x24", "openscad", "-o",
                            os.path.join(OUT, nom + ".png"), "--imgsize=1400,1000", "--viewall", "--autocenter",
                            f"--camera=0,0,0,{rx},{ry},{rz},0", "--colorscheme=Tomorrow", f],
                           check=True, capture_output=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    p = assemblage()
    groupes = H.place_main()
    msgs = controle(p, groupes)
    for m in msgs:
        print("ATTENTION", m)
    # fichiers d'impression, chaque pièce posée sur le plateau dans le bon sens
    stl = {
        "socle": p["socle"],                                              # dos sur le plateau
        "capot": Pos(0, HT, D) * Rot(180, 0, 0) * p["capot"],             # façade sur le plateau
        "entretoise-x3": entretoise(),
        "poussoir": poussoir(),
        "guide-lumiere-x2": guide(),
    }
    infos = {}
    for n, s in stl.items():
        export_stl(s, os.path.join(OUT, f"teshome-hub-din-{n}.stl"), tolerance=0.01, angular_tolerance=0.1)
        bb = s.bounding_box()
        infos[n] = {"mm": [round(bb.size.X, 1), round(bb.size.Y, 1), round(bb.size.Z, 1)],
                    "cm3": round(s.volume / 1000, 2)}
    export_step(Compound(children=list(p.values())), os.path.join(OUT, "teshome-hub-din-boitier.step"))
    export_step(Compound(children=[*p.values(), *groupes.values()]),
                os.path.join(OUT, "teshome-hub-din-assemblage.step"))
    json.dump({"pieces": infos, "alertes": msgs}, open(os.path.join(OUT, "pieces.json"), "w"), indent=1,
              ensure_ascii=False)
    print(json.dumps(infos, ensure_ascii=False))
    rendu(p, groupes)
    print("ok :", sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
