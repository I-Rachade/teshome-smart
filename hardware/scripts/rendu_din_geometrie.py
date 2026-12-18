"""
Géométrie détaillée du TES-HOME Hub rail DIN 4 modules pour le rendu réaliste (Blender).

Reprend les positions de hutschiene4m.py et ajoute le détail visuel : profil arrondi, clip et rail DIN,
ouïes, étiquette de façade, borniers débrochables avec vis, RJ45, modules radio avec blindage, pattes des
circuits, petits composants passifs. Les petits passifs sont placés au hasard : ils illustrent la densité
de la carte, ce ne sont pas les positions du routage.

Sortie : un STL par (groupe, matière) dans le dossier donné, nommé  groupe__matiere.stl
Usage : python3 -I hardware/scripts/rendu_din_geometrie.py /tmp/rendu_din [--sans-passifs]
        --sans-passifs : sans les petits composants placés au hasard (pour l'aperçu précis des cartes)
"""
import os
import random
import sys
from collections import defaultdict

from build123d import (Align, Axis, Box, Circle, Compound, Cylinder, FontStyle, Plane, Polygon, Pos, Rectangle,
                       RectangleRounded, RegularPolygon, Rot, Spline, Text, export_stl, extrude, fillet, offset, trace)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hutschiene4m as H  # noqa: E402

W, HH, D, T = H.BOX["W"], H.BOX["H"], H.BOX["D"], H.BOX["wall"]
BD, FH, REC = H.BOX["base_d"], H.BOX["front_h"], H.BOX["rail_d"]
Y0, Y1 = (HH - FH) / 2, (HH + FH) / 2
SEAM = 20.0
AX, AY, AZ = H.MAIN["x"], H.MAIN["y"], H.MAIN["z"] + H.PCB_T          # origine carte A, dessus du circuit
BX, BY = H.front_origin()
BZ = H.FRONT["z"] + H.PCB_T                                             # dessus de la carte B
PW, PH = H.MAIN["w"], H.MAIN["h"]                                       # carte A
QW, QH = H.FRONT["w"], H.FRONT["h"]                                     # carte B
SCREWS_A, STANDOFFS = H.SCREWS_A, H.STANDOFFS
PASSIFS = True
ECLATE_B = 30.0                                                         # décalage de la carte B en vue éclatée
FONT_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FONT_R = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"

PARTS = defaultdict(list)
MN = (Align.MIN, Align.MIN, Align.MIN)
CZ = (Align.CENTER, Align.CENTER, Align.MIN)


def add(group, mat, *solids):
    PARTS[(group, mat)].extend(solids)


def bx(x, y, z, w, d, h):
    return Pos(x, y, z) * Box(w, d, h, align=MN)


def cz(cx, cy, z, r, h):
    return Pos(cx, cy, z) * Cylinder(r, h, align=CZ)


def cy_(cx, y, czz, r, h):
    """Cylindre d'axe Y, de y à y + h."""
    return Pos(cx, y, czz) * Rot(-90, 0, 0) * Cylinder(r, h, align=CZ)


def rr(cx, cy, z, w, d, r, h):
    return Pos(cx, cy, z) * extrude(RectangleRounded(w, d, r), h)


def text(s, cx, cy, z, size, bold=True, th=0.04):
    t = Text(s, font_size=size, font_path=FONT_B if bold else FONT_R,
             font_style=FontStyle.BOLD if bold else FontStyle.REGULAR, align=(Align.CENTER, Align.CENTER))
    return Pos(cx, cy, z) * extrude(t, th)


# ---------------------------------------------------------------- boîtier
def profile():
    pts = [(0, 0), (27.5, 0), (27.5, REC), (62.5, REC), (62.5, 0), (HH, 0), (HH, BD), (Y1, BD),
           (Y1, D), (Y0, D), (Y0, BD), (0, BD)]
    sk = Polygon(*pts, align=None)
    vs = [v for v in sk.vertices() if not (27 < v.X < 63 and v.Y < REC + 0.1)]
    return fillet(vs, 1.6)


def make_case():
    sk = profile()
    outer = extrude(Plane.YZ * sk, W)
    try:
        es = [e for e in outer.edges() if abs(e.center().X) < 0.01 or abs(e.center().X - W) < 0.01]
        outer = fillet(es, 0.7)
    except Exception as exc:  # le rendu ajoute de toute façon un arrondi d'arête
        print("arrondi latéral ignoré :", exc)
    inner = Pos(T, 0, 0) * extrude(Plane.YZ * offset(sk, amount=-T), W - 2 * T)
    case = outer - inner
    # crochet fixe du haut du logement de rail
    case += bx(5, 61.3, 0, W - 10, 1.2, 3.6)
    # glissière du clip au dos
    case -= bx(W / 2 - 6.2, -1, -0.1, 12.4, 29.5, 1.3)
    # plots de fixation de la carte A
    for sx, sy in SCREWS_A:
        case += cz(sx, sy, 1.0, 2.6, H.MAIN["z"] - 1.0)
        case -= cz(sx, sy, 3.0, 0.9, 8)
    # taquets de la carte B dans le nez
    for yy in (30, 56):
        case += bx(T - 0.1, yy, H.FRONT["z"] - 1.6, 1.6, 5, 1.6)
        case += bx(W - T - 1.5, yy, H.FRONT["z"] - 1.6, 1.6, 5, 1.6)
    # joint entre le socle et le capot
    case -= (bx(-1, -1, SEAM - 0.2, W + 2, HH + 2, 0.4) - bx(0.35, 0.35, SEAM - 1, W - 0.7, HH - 0.7, 3))
    # ouïes d'aération sur la face du haut, côté basse tension seulement
    for i in range(6):
        x = 8.0 + i * 5.5
        case -= bx(x, HH - T - 1, 23.5, 1.6, T + 2, 8.5)
        case -= bx(x, HH - T - 1, 7.5, 1.6, T + 2, 9)
    # ouvertures de la face du bas : RJ45 et borniers
    for name, _g, x, y, w, d, h in H.MAIN_PARTS:
        if name.startswith("RJ45"):
            case -= bx(AX + x - 0.3, -1, AZ - 0.3, w + 0.6, T + 2, h + 0.6)
        elif name.startswith("Bornier") and y < 0.5:
            case -= bx(AX + x - 0.3, -1, AZ - 0.2, w + 0.6, T + 2, 9.0)
        elif name.startswith("Bornier"):                  # face du haut
            case -= bx(AX + x - 0.3, HH - T - 1, AZ - 0.2, w + 0.6, T + 2, 9.0)
    # façade : logement de l'étiquette et perçages
    case -= rr(W / 2, HH / 2, D - 0.3, W - 6, 40, 2.0, 1)
    for c in front_holes(1.0, D - T - 1, T + 2):
        case -= c
    return case


def front_holes(grow, z, h):
    """Perçages de façade (voyant, bouton, reset, USB-C). grow = jeu ajouté."""
    out = []
    for name, _g, x, y, w, d, _h in H.FRONT_PARTS:
        cx, cy = BX + x + w / 2, BY + y + d / 2
        if name.startswith("Voyant"):
            out.append(cz(cx, cy, z, 1.5 + grow * 0.1, h))
        elif name == "Bouton appairage":
            out.append(cz(cx, cy, z, 2.5 + grow * 0.2, h))
        elif name == "Bouton reset":
            out.append(cz(cx, cy, z, 0.8, h))
        elif name.startswith("USB-C"):
            out.append(rr(cx, cy, z, 9.0 + grow * 0.6, 3.3 + grow * 0.6, 1.6, h))
    return out




# Marquage des bornes : (début du nom, titres [(décalage x, texte)], repères de bornes, taille des repères)
MARKS = [
    ("Bornier alim", [(None, "10-60 V")], ("+", "−"), 2.4),
    ("Bornier bus", [(3.5, "RS485"), (10.5, "RS232")], ("A", "B", "TX", "RX", "G"), 1.7),
    ("Bornier CAN", [(None, "CAN")], ("H", "L", "G"), 1.7),
    ("Bornier shunt", [(None, "SHUNT")], ("+", "−"), 2.2),
    ("Bornier secteur", [(None, "SECTEUR 230 V~")], ("L", "N"), 2.0),
]


def build_case():
    case = make_case()
    base = case & bx(-5, -5, -5, W + 10, HH + 10, SEAM + 5)
    cover = case & bx(-5, -5, SEAM, W + 10, HH + 10, D)
    add("base", "abs", base)
    add("cover", "abs", cover)
    # clip du rail (coulisse noire avec languette)
    clip = bx(W / 2 - 6, -7, 0, 12, 34.5, 1.1) + bx(W / 2 - 6, -7, 0, 12, 6.5, 3.2) + \
        bx(W / 2 - 6, 26.3, 0, 12, 1.2, 3.6)
    clip -= rr(W / 2, -3.6, -1, 6.5, 2.2, 1.0, 6)
    add("base", "abs_noir", clip)
    # étiquette
    label = rr(W / 2, HH / 2, D - 0.3, W - 6.2, 39.8, 1.9, 0.25)
    for c in front_holes(1.0, D - 1, 2):
        label -= c
    add("cover", "etiquette", label)
    zt = D - 0.05
    cxl = W / 2
    pr = [text("TES-HOME", cxl, 59.5, zt, 5.4), text("SMART HUB", cxl, 54.0, zt, 2.4, bold=False),
          bx(cxl - 11, 51.2, zt, 22, 0.25, 0.04)]
    for name, _g, x, y, w, d, _h in H.FRONT_PARTS:
        cx, cy = BX + x + w / 2, BY + y + d / 2
        if name == "Voyant RGB":
            pr.append(text("ÉTAT", cx, cy + 3.6, zt, 1.7, bold=False))
        elif name == "Voyant secteur":
            pr.append(text("SECTEUR", cx, cy + 3.6, zt, 1.7, bold=False))
        elif name == "Bouton appairage":
            pr.append(text("APPAIRAGE", cx, cy - 4.9, zt, 1.5, bold=False))
        elif name == "Bouton reset":
            pr.append(text("RESET", cx, cy - 3.3, zt, 1.5, bold=False))
        elif name.startswith("USB-C"):
            pr.append(text("USB-C", cx, cy - 4.1, zt, 1.5, bold=False))
    add("cover", "impression_blanche", *pr)
    # marquage des bornes sur les épaulements (face z = BD) : bas = basse tension, haut = secteur
    mk, red = [], []
    zs = BD - 0.01
    for name, _g, x, y, w, d, _h in H.MAIN_PARTS:
        if name.startswith("RJ45"):
            mk.append(text("LAN", AX + x + w / 2, 5.2, zs, 2.2))
        for key, titles, pins, size in MARKS:
            if not name.startswith(key):
                continue
            top = y > 1
            y_title, y_pin = (HH - 8.6, HH - 4.8) if top else (8.6, 4.8)
            dest = red if key == "Bornier secteur" else mk
            for dx, t in titles:
                dest.append(text(t, AX + x + (w / 2 if dx is None else dx), y_title, zs, 1.5, bold=top))
            pitch = w / len(pins)
            for i, t in enumerate(pins):
                dest.append(text(t, AX + x + pitch / 2 + pitch * i, y_pin, zs, size))
    add("cover", "impression_noire", *mk)
    add("cover", "impression_rouge", *red)
    # capuchon du bouton et conduits de lumière
    for name, _g, x, y, w, d, h in H.FRONT_PARTS:
        cx, cy = BX + x + w / 2, BY + y + d / 2
        if name == "Bouton appairage":
            add("cover", "bouton", cz(cx, cy, BZ + h, 2.45, D + 0.7 - BZ - h) + cz(cx, cy, BZ + h, 3.4, 1.0))
        elif name.startswith("Voyant"):
            add("cover", "conduit_lumiere", cz(cx, cy, BZ + 1.3, 1.45, D + 0.35 - BZ - 1.3))


def build_rail():
    L = 175.0
    x0 = W / 2 - L / 2
    rail = bx(x0, 27.5, 3.8, L, 5, 1.0) + bx(x0, 57.5, 3.8, L, 5, 1.0) + \
        bx(x0, 31.5, -2.7, L, 1.0, 7.5) + bx(x0, 57.5, -2.7, L, 1.0, 7.5) + bx(x0, 31.5, -2.7, L, 27, 1.0)
    for i in range(7):
        rail -= rr(x0 + 12.5 + 25 * i, 45, -3.5, 15, 6.2, 3.0, 3)
    add("rail", "acier", rail)


# ---------------------------------------------------------------- composants
def leads(g, x, y, w, d, n, pitch, length, z0, sides="y"):
    """Pattes en L simplifiées, corps x..x+w, y..y+d."""
    out = []
    lw = pitch * 0.42
    if "y" in sides:
        x1 = x + w / 2 - (n - 1) * pitch / 2
        for i in range(n):
            cx = x1 + i * pitch
            out.append(bx(cx - lw / 2, y - length, z0, lw, length + 0.2, 0.22))
            out.append(bx(cx - lw / 2, y + d - 0.2, z0, lw, length + 0.2, 0.22))
    if "x" in sides:
        y1 = y + d / 2 - (n - 1) * pitch / 2
        for i in range(n):
            cyy = y1 + i * pitch
            out.append(bx(x - length, cyy - lw / 2, z0, length + 0.2, lw, 0.22))
            out.append(bx(x + w - 0.2, cyy - lw / 2, z0, length + 0.2, lw, 0.22))
    add(g, "etain", *out)


def ic(g, x, y, w, d, h, n, pitch, length, z0, mark=None, sides="y", msize=1.3):
    add(g, "ci_noir", bx(x, y, z0 + 0.1, w, d, h - 0.1))
    leads(g, x, y, w, d, n, pitch, length, z0, sides)
    add(g, "marquage", cz(x + 0.8, y + 0.8, z0 + h, 0.3, 0.02))
    if mark:
        add(g, "marquage", text(mark, x + w / 2, y + d / 2, z0 + h, msize, bold=False, th=0.02))


def passive(g, x, y, z0, kind, rot):
    L, w, h = (1.6, 0.8, 0.5) if kind != "c0805" else (2.0, 1.25, 0.9)
    if rot:
        add(g, "mlcc" if kind.startswith("c") else "resistance", bx(x + 0, y + 0.3, z0, w, L - 0.6, h))
        add(g, "etain", bx(x, y, z0, w, 0.32, h), bx(x, y + L - 0.32, z0, w, 0.32, h))
        return (x, y, w, L)
    add(g, "mlcc" if kind.startswith("c") else "resistance", bx(x + 0.3, y, z0, L - 0.6, w, h))
    add(g, "etain", bx(x, y, z0, 0.32, w, h), bx(x + L - 0.32, y, z0, 0.32, w, h))
    return (x, y, L, w)


def scatter(g, ox, oy, z0, bw, bh, occupied, n, seed, ymax=None):
    rnd = random.Random(seed)
    occ = list(occupied)
    placed = 0
    for _ in range(4000):
        if placed >= n:
            break
        kind = rnd.choice(["c0603", "c0603", "r0603", "r0603", "c0805"])
        rot = rnd.random() < 0.5
        L, w = (2.0, 1.25) if kind == "c0805" else (1.6, 0.8)
        pw, pd = (w, L) if rot else (L, w)
        x = rnd.uniform(1.2, bw - pw - 1.2)
        y = rnd.uniform(1.2, (ymax or bh) - pd - 1.2)
        if any(x < ox2 + ow + 0.7 and x + pw + 0.7 > ox2 and y < oy2 + od + 0.7 and y + pd + 0.7 > oy2
               for ox2, oy2, ow, od in occ):
            continue
        passive(g, ox + x, oy + y, z0, kind, rot)
        occ.append((x, y, pw, pd))
        placed += 1


def terminal(g, x, y, n, z0, flip=False, pitch=3.5, mat="bornier_vert"):
    """Embase coudée + fiche débrochable, fils par le bas (−Y), vis vers l'avant (+Z).
    flip = True : bornier du bord haut de la carte, fils par le haut (+Y)."""
    w = n * pitch
    pivot = Axis((x + w / 2, y + 4.0, 0), (0, 0, 1))

    def put(m, *solids):
        add(g, m, *[s.rotate(pivot, 180) for s in solids] if flip else solids)

    head = bx(x, y, z0, w, 8.0, 8.4) - bx(x + 0.7, y - 0.1, z0 + 0.9, w - 1.4, 6.5, 6.6)
    put(mat, head)
    plug = bx(x + 0.9, y - 10.0, z0 + 1.1, w - 1.8, 15.5, 6.2) + bx(x + 0.15, y - 10.0, z0 + 0.4, w - 0.3, 9.6, 7.6)
    screws, cages = [], []
    k = pitch / 3.5
    for i in range(n):
        cx = x + pitch / 2 + pitch * i
        plug -= cz(cx, y - 5.6, z0 + 8.0 - 1.3, 1.5 * k, 2)
        plug -= bx(cx - 1.15 * k, y - 10.1, z0 + 1.5, 2.3 * k, 4.0, 2.7)
        if i:
            plug -= bx(cx - pitch / 2 - 0.12, y - 10.1, z0 + 7.5, 0.24, 9.8, 0.6)
        s = cz(cx, y - 5.6, z0 + 5.2, 1.32 * k, 1.6) - bx(cx - 1.5 * k, y - 5.6 - 0.22, z0 + 6.35, 3.0 * k, 0.44, 0.6)
        screws.append(s)
        cages.append(bx(cx - 1.05 * k, y - 9.3, z0 + 1.6, 2.1 * k, 2.5, 2.5) -
                     bx(cx - 0.8 * k, y - 9.4, z0 + 1.85, 1.6 * k, 2.2, 2.0))
    put(mat, plug)
    put("acier", *screws)
    put("etain", *cages)
    return (x, y, w, 8.0)


def rj45(g, x, y, z0):
    w, d, h = 16.0, 21.0, 13.5
    shell = bx(x, y + 1.2, z0, w, d - 1.2, h)
    face = bx(x + 0.15, y, z0 + 0.15, w - 0.3, 2.5, h - 0.3)
    cav = bx(x + 2.15, y - 0.1, z0 + 2.6, 11.7, 13.5, 7.4) + bx(x + 5.0, y - 0.1, z0 + 1.2, 6.0, 9.0, 1.6)
    add(g, "etain", shell - cav)
    add(g, "plastique_noir", face - cav, bx(x + 2.3, y + 9, z0 + 2.7, 11.4, 4.3, 7.2))
    add(g, "or", *[bx(x + 4.43 + 1.02 * i - 0.2, y + 2.5, z0 + 9.2, 0.4, 7.0, 0.3) for i in range(8)])
    add(g, "led_verte", bx(x + 0.9, y - 0.15, z0 + 10.6, 2.6, 1.0, 1.7))
    add(g, "led_jaune", bx(x + w - 3.5, y - 0.15, z0 + 10.6, 2.6, 1.0, 1.7))


def radio_module(g, x, y, w, d, z0, shield, ant, mark, pads):
    sx, sy, sw, sd, sh = shield
    add(g, "pcb_noir", bx(x, y, z0, w, d, 0.8))
    add(g, "blindage", rr(x + sx + sw / 2, y + sy + sd / 2, z0 + 0.8, sw, sd, 0.6, sh))
    add(g, "gravure", text(mark, x + sx + sw / 2, y + sy + sd / 2, z0 + 0.8 + sh, 1.25, bold=False, th=0.015))
    # antenne imprimée en méandre
    ay = y + d - ant + 0.9
    seg = []
    step = (w - 3.0) / 6
    for i in range(6):
        xx = x + 1.5 + i * step
        seg.append(bx(xx, ay + (0 if i % 2 else ant - 2.2), z0 + 0.8, step + 0.5, 0.5, 0.03))
        seg.append(bx(xx, ay, z0 + 0.8, 0.5, ant - 1.7, 0.03))
    add(g, "or", *seg)
    pd = []
    for i in range(pads):
        yy = y + 1.0 + i * 1.27
        pd += [bx(x - 0.02, yy, z0 - 0.02, 0.7, 0.75, 0.84), bx(x + w - 0.68, yy, z0 - 0.02, 0.7, 0.75, 0.84)]
    add(g, "or", *pd)


def cx_(x, cy, czz, r, h):
    """Cylindre d'axe X, de x à x + h."""
    return Pos(x, cy, czz) * Rot(0, 90, 0) * Cylinder(r, h, align=CZ)


def build_board_a():
    g = "carteA"
    pcb = rr(AX + PW / 2, AY + PH / 2, H.MAIN["z"], PW, PH, 1.5, H.PCB_T)
    for sx, sy in SCREWS_A:
        pcb -= cz(sx, sy, H.MAIN["z"] - 1, 1.25, 4)
        head = cz(sx, sy, AZ, 2.0, 1.2) - bx(sx - 1.3, sy - 0.2, AZ + 0.7, 2.6, 0.4, 1) - \
            bx(sx - 0.2, sy - 1.3, AZ + 0.7, 0.4, 2.6, 1)
        add(g, "acier", head)
    # fente d'isolement fraisée sous l'optocoupleur, entre la zone 230 V et la basse tension
    mz = H.MAINS_ZONE
    slot_x = mz["x"] - mz["gap"] / 2 - 0.7
    pcb -= rr(AX + slot_x + 0.7, AY + mz["y"] + 12.5, H.MAIN["z"] - 1, 1.4, 21, 0.69, 4)
    add(g, "pcb_vert", pcb)
    occ = [(sx - AX - 2.6, sy - AY - 2.6, 5.2, 5.2) for sx, sy in SCREWS_A]
    occ.append((mz["x"] - mz["gap"], mz["y"] - mz["gap"], PW, PH))          # rien près de la zone 230 V
    for sx, sy in STANDOFFS:
        add(g, "nylon", Pos(sx, sy, AZ) * extrude(RegularPolygon(2.0, 6), H.FRONT["z"] - AZ))
        occ.append((sx - AX - 2.4, sy - AY - 2.4, 4.8, 4.8))
    for n, _grp, x, y, w, d, h in H.MAIN_PARTS:
        occ.append((x - 1.5, y - 1.5, w + 3, d + 3))
        gx, gy = AX + x, AY + y
        if n.startswith("RJ45"):
            rj45(g, gx, gy, AZ)
        elif n.startswith("Bornier secteur"):
            terminal(g, gx, gy, 2, AZ, flip=True, pitch=5.08, mat="bornier_gris")
        elif n.startswith("Bornier"):
            terminal(g, gx, gy, round(w / 3.5), AZ, flip=y > 1)
        elif n == "W5500":
            ic(g, gx, gy, w, d, h, 12, 0.5, 1.0, AZ, "W5500", sides="xy", msize=1.2)
        elif n == "ADM2587E":
            ic(g, gx, gy + 1.4, w, 7.5, h, 10, 1.27, 1.4, AZ, "ADM2587E", msize=1.5)
        elif n.startswith("ISOW1044"):
            ic(g, gx, gy + 1.4, w, 7.5, h, 10, 1.27, 1.4, AZ, "ISOW1044", msize=1.5)
        elif n == "MAX3232E":
            ic(g, gx, gy, w, d, h, 8, 1.27, 1.05, AZ, "MAX3232E", msize=1.1)
        elif n == "LM5164":
            ic(g, gx, gy, w, d, h, 4, 1.27, 1.05, AZ, "LM5164", msize=0.85)
        elif n.startswith("PCF85063"):
            ic(g, gx, gy, w, d, h, 4, 1.27, 1.05, AZ, "PCF85063", msize=0.75)
        elif n.startswith(("INA228", "ADS1115")):
            ic(g, gx, gy, w, d, h, 5, 0.5, 0.95, AZ, None, sides="x")
        elif n.startswith("Q1"):
            add(g, "ci_noir", bx(gx, gy + 0.9, AZ + 0.05, w, d - 1.8, h))
            add(g, "etain", bx(gx + 0.3, gy + d - 1.1, AZ, w - 0.6, 1.1, 0.25),
                *[bx(gx + 0.45 + 1.27 * i, gy, AZ, 0.5, 1.1, 0.25) for i in range(4)])
        elif n.startswith("TVS"):
            add(g, "ci_noir", bx(gx + 0.5, gy, AZ + 0.05, w - 1.0, d, h))
            add(g, "etain", bx(gx, gy + 0.7, AZ, 0.6, d - 1.4, 1.2), bx(gx + w - 0.6, gy + 0.7, AZ, 0.6, d - 1.4, 1.2))
            add(g, "marquage", bx(gx + w - 1.5, gy + 0.2, AZ + h + 0.05, 0.4, d - 0.4, 0.02))
        elif n.startswith("Inductance"):
            add(g, "ferrite", rr(gx + 6.25, gy + 6.25, AZ + 0.1, 12.5, 12.5, 1.8, 5.9))
            add(g, "marquage", text("470", gx + 6.25, gy + 6.25, AZ + 6.0, 3.0, th=0.02))
            add(g, "etain", bx(gx - 0.3, gy + 4.2, AZ, 0.8, 4.1, 1.6), bx(gx + 12.0, gy + 4.2, AZ, 0.8, 4.1, 1.6))
        elif n.startswith("Condensateurs"):
            add(g, "alu", cz(gx + 3.3, gy + 3.1, AZ + 0.6, 3.15, 5.2))
            add(g, "plastique_noir", bx(gx, gy - 0.2, AZ, 6.6, 6.6, 0.6),
                (cz(gx + 3.3, gy + 3.1, AZ + 5.8, 3.15, 0.02) & bx(gx, gy - 1, AZ + 5, 2.2, 8, 2)))
            add(g, "mlcc", bx(gx + 7.3, gy + 0.0, AZ, 2.5, 2.0, 2.0), bx(gx + 7.3, gy + 3.6, AZ, 2.5, 2.0, 2.0))
            add(g, "etain", *[bx(gx + 7.3, gy + yy, AZ, 2.5, 0.5, 2.0) for yy in (-0.5, 2.0, 3.1, 5.6)])
        elif n == "TPS62162":
            add(g, "ci_noir", bx(gx, gy + 1, AZ, 2, 2, 0.75))
            add(g, "ferrite", rr(gx + 4.3, gy + 2, AZ, 3.0, 3.0, 0.5, 1.2))
        elif n.startswith("Pile"):
            c = (gx + 6.5, gy + 6.5)
            add(g, "etain", bx(gx + 0.5, gy + 0.5, AZ, 12, 12, 0.25) - cz(*c, AZ - 1, 4.0, 3),
                bx(gx + 4.5, gy - 0.3, AZ + 3.0, 4, 13.6, 0.3), bx(gx + 4.5, gy - 0.3, AZ, 4, 0.3, 3.3),
                bx(gx + 4.5, gy + 13.0, AZ, 4, 0.3, 3.3))
            add(g, "pile", cz(*c, AZ + 0.45, 6.2, 2.4))
            add(g, "gravure", text("CR1220", c[0] + 3.9, c[1], AZ + 2.85, 1.1, bold=False, th=0.015).rotate(
                Axis((c[0] + 3.9, c[1], 0), (0, 0, 1)), 90))
        elif n == "Buzzer":
            c = (gx + 4.5, gy + 4.5)
            add(g, "plastique_noir", cz(*c, AZ, 4.5, 5.0) - cz(*c, AZ + 4.0, 1.0, 2))
        elif n.startswith("Connecteur FFC"):
            add(g, "connecteur_beige", bx(gx, gy + 0.6, AZ, w, 3.4, 2.5) - bx(gx + 0.9, gy + 1.9, AZ + 0.8, w - 1.8, 0.8, 3))
            add(g, "plastique_noir", bx(gx + 0.3, gy + 3.2, AZ + 1.2, w - 0.6, 1.2, 1.5))
        elif n == "Varistance":
            add(g, "varistance", cy_(gx + w / 2, gy + 0.4, AZ + 2.4 + 3.8, 3.8, d - 0.8))
            add(g, "etain", cz(gx + w / 2 - 2.5, gy + d / 2, AZ, 0.35, 3.5), cz(gx + w / 2 + 2.5, gy + d / 2, AZ, 0.35, 3.5))
        elif n == "Résistance fusible":
            add(g, "resistance_fusible", cx_(gx + 1.5, gy + d / 2, AZ + 1.75, 1.6, w - 3.0))
            add(g, "etain", cx_(gx, gy + d / 2, AZ + 1.75, 0.35, w))
        elif n.startswith("Résistances 3"):
            for i in range(3):
                yy = gy + i * 4.0
                add(g, "resistance", bx(gx + 0.45, yy, AZ, w - 0.9, 1.6, 0.55))
                add(g, "etain", bx(gx, yy, AZ, 0.45, 1.6, 0.55), bx(gx + w - 0.45, yy, AZ, 0.45, 1.6, 0.55))
        elif n.startswith("Optocoupleur"):
            add(g, "ci_noir", bx(gx + 1.75, gy, AZ + 0.2, 6.5, d, h - 0.2))
            add(g, "etain", *[bx(gx + xx, gy + yy, AZ, 1.9, 0.7, 0.25) for xx in (0, w - 1.9) for yy in (0.7, d - 1.4)])
            add(g, "marquage", text("814", gx + w / 2, gy + d / 2, AZ + h, 1.3, bold=False, th=0.02))
    # sérigraphie : nom de la carte et limite de la zone 230 V
    add(g, "serigraphie", text("TES-HOME HUB", AX + 15, AY + 73, AZ, 1.7, th=0.02),
        text("DIN 4M  rev 0.3  carte A", AX + 15, AY + 70.3, AZ, 1.15, bold=False, th=0.02),
        bx(AX + mz["x"] - 1.6, AY + mz["y"] - 1.6, AZ, 0.3, PH - mz["y"] + 0.9, 0.02),
        bx(AX + mz["x"] - 1.6, AY + mz["y"] - 1.6, AZ, PW - mz["x"] + 1.0, 0.3, 0.02),
        text("ZONE 230 V~", AX + 47.2, AY + 73.6, AZ, 1.3, th=0.02))
    occ.append((4.5, 68, 21, 7))
    if PASSIFS:
        scatter(g, AX, AY, AZ, PW, PH, occ, 46, seed=7)


def build_board_b():
    g = "carteB"
    pcb = rr(BX + QW / 2, BY + QH / 2, H.FRONT["z"], QW, QH, 1.5, H.PCB_T)
    occ = []
    for sx, sy in STANDOFFS:
        pcb -= cz(sx, sy, H.FRONT["z"] - 1, 1.1, 4)
        add(g, "acier", cz(sx, sy, BZ, 1.7, 1.0) - bx(sx - 1.1, sy - 0.18, BZ + 0.6, 2.2, 0.36, 1) -
            bx(sx - 0.18, sy - 1.1, BZ + 0.6, 0.36, 2.2, 1))
        occ.append((sx - BX - 2.3, sy - BY - 2.3, 4.6, 4.6))
    add(g, "pcb_vert", pcb)
    for n, _g, x, y, w, d, h in H.FRONT_PARTS:
        gx, gy = BX + x, BY + y
        if not n.startswith("Connecteur"):
            occ.append((x - 1.5, y - 1.5, w + 3, d + 3))
        if n.startswith("ESP32-S3"):
            radio_module(g, gx, gy, w, d, BZ, (1.1, 0.9, 15.8, 17.6, 2.3), 6.2, "ESP32-S3-WROOM-1", 14)
        elif n.startswith("ESP32-H2"):
            radio_module(g, gx, gy, w, d, BZ, (1.0, 0.8, 11.2, 10.2, 1.6), 5.0, "ESP32-H2", 8)
        elif n.startswith("Voyant"):
            add(g, "led_boitier", bx(gx, gy, BZ, 3, 3, 0.9) - cz(gx + 1.5, gy + 1.5, BZ + 0.5, 1.1, 1))
            add(g, "conduit_lumiere", cz(gx + 1.5, gy + 1.5, BZ + 0.5, 1.1, 0.4))
        elif n == "Bouton appairage":
            add(g, "plastique_noir", bx(gx, gy, BZ, 6, 6, 3.3), cz(gx + 3, gy + 3, BZ + 3.5, 1.7, h - 3.5))
            add(g, "etain", bx(gx + 0.2, gy + 0.2, BZ + 3.3, 5.6, 5.6, 0.2) - cz(gx + 3, gy + 3, BZ + 3, 2.0, 1),
                *[bx(gx + dx, gy + dy, BZ, 0.7, 1.0, 0.3) for dx in (-0.5, 5.8) for dy in (0.6, 4.4)])
        elif n == "Bouton reset":
            add(g, "etain", bx(gx, gy, BZ, 4, 3, 1.8))
            add(g, "plastique_noir", cz(gx + 2, gy + 1.5, BZ + 1.8, 0.7, h - 1.8))
        elif n.startswith("USB-C"):
            c = (gx + w / 2, gy + d / 2)
            sh = rr(*c, BZ, 8.94, 3.26, 1.6, h) - rr(*c, BZ + h - 7.0, 8.34, 2.66, 1.3, 8)
            add(g, "inox", sh)
            add(g, "plastique_noir", bx(c[0] - 3.35, c[1] - 0.35, BZ, 6.7, 0.7, h - 1.2))
            add(g, "or", *[bx(c[0] - 2.75 + 0.5 * i - 0.12, c[1] + 0.35, BZ + h - 6, 0.24, 0.04, 4.5) for i in range(12)])
        elif n.startswith("Connecteur FFC"):
            zb = H.FRONT["z"]
            add(g, "connecteur_beige", bx(gx, gy + 0.6, zb - 2.5, w, 3.4, 2.5) - bx(gx + 0.9, gy + 1.9, zb - 3.3, w - 1.8, 0.8, 3))
            add(g, "plastique_noir", bx(gx + 0.3, gy + 3.2, zb - 2.7, w - 0.6, 1.2, 1.5))
    add(g, "serigraphie", text("DIN 4M  rev 0.3  carte B", BX + 32.5, BY + 19.5, BZ, 1.15, bold=False, th=0.02))
    occ.append((23.5, 18, 18, 3))
    if PASSIFS:
        scatter(g, BX, BY, BZ, QW, QH, occ, 22, seed=11, ymax=33)


def build_ffc(group, dz):
    """Nappe FFC entre les connecteurs. dz = décalage de la carte B (vue éclatée)."""
    pa = next(p for p in H.MAIN_PARTS if p[0].startswith("Connecteur FFC"))
    pb = next(p for p in H.FRONT_PARTS if p[0].startswith("Connecteur FFC"))
    ya, za = AY + pa[3] + 2.3, AZ + 1.0
    yb, zb = BY + pb[3] + 2.3, H.FRONT["z"] - 1.0 + dz
    bulge = 2.0 + dz * 0.22
    mid = (za + zb) / 2
    sp = Spline((ya, za), (ya + 0.3, za + 4), (max(ya, yb) + bulge, mid), (yb + 0.3, zb - 4), (yb, zb),
                tangents=((0, 1), (0, 1)))
    sk = trace(sp, 0.22)
    x0, wc = AX + pa[2] + 2.0, pa[4] - 4.0
    add(group, "nappe", Pos(x0, 0, 0) * extrude(Plane.YZ * sk, wc))
    add(group, "nappe_bleu", bx(x0, ya - 0.2, za, wc, 0.4, 3.2), bx(x0, yb - 0.2, zb - 3.2, wc, 0.4, 3.2))


def main(out):
    global PASSIFS
    PASSIFS = "--sans-passifs" not in sys.argv
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        if f.endswith(".stl"):
            os.remove(os.path.join(out, f))
    build_case()
    build_rail()
    build_board_a()
    build_board_b()
    build_ffc("nappe0", 0.0)
    build_ffc("nappe1", ECLATE_B)
    for (g, m), solids in sorted(PARTS.items()):
        export_stl(Compound(children=list(solids)), os.path.join(out, f"{g}__{m}.stl"),
                   tolerance=0.02, angular_tolerance=0.15)
    print(len(PARTS), "fichiers STL dans", out)


if __name__ == "__main__":
    main(next((a for a in sys.argv[1:] if not a.startswith("--")), "/tmp/rendu_din"))
