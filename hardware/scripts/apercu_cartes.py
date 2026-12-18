"""
Aperçu précis des deux cartes du TES-HOME Hub rail DIN 4 modules : vue de dessus avec repères numérotés et légende.

Usage :
  python3 hardware/scripts/rendu_din_geometrie.py /tmp/rendu_din_net --sans-passifs
  BPY_LIB=/tmp/bpylib python3 hardware/scripts/rendu_din_blender.py /tmp/rendu_din_net /tmp/apercu carteA carteB
  python3 hardware/scripts/apercu_cartes.py /tmp/apercu hardware/hutschiene-4m

Les positions viennent de hutschiene4m.py : si le placement change, l'aperçu suit.
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hutschiene4m as H  # noqa: E402

FONT_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FONT_R = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
INK, GREY, RED, PAPER = (24, 28, 34), (96, 104, 114), (196, 30, 30), (250, 250, 251)

# début du nom dans hutschiene4m.py → (nom court, rôle)
ROLES_A = {
    "RJ45": ("Prise RJ45", "Réseau local par câble (Ethernet)."),
    "Bornier alim": ("Bornier batterie + / −", "10 à 60 V. Alimente la boîte et sert à mesurer la tension."),
    "Bornier bus": ("Bornier convertisseur", "RS485 (A, B) et RS232 (TX, RX, GND) vers le convertisseur."),
    "Bornier CAN": ("Bornier CAN", "H, L, GND vers un BMS ou un convertisseur en CAN."),
    "Bornier shunt": ("Bornier shunt", "S+ et S− : deux fils fins venant du shunt de la batterie."),
    "W5500": ("W5500", "Contrôleur Ethernet."),
    "Q1": ("Q1, transistor de protection", "Bloque le courant si + et − sont inversés."),
    "TVS": ("Diode TVS", "Écrête les surtensions sur l'entrée batterie."),
    "LM5164": ("LM5164", "Abaisse 10 à 60 V vers 5 V."),
    "Condensateurs": ("Condensateurs d'entrée", "Réserve et filtrage de l'alimentation."),
    "Inductance": ("Inductance L1", "Bobine du convertisseur 5 V."),
    "TPS62162": ("TPS62162", "Abaisse 5 V vers 3,3 V."),
    "ADS1115": ("ADS1115", "Mesure précise de la tension de la batterie."),
    "ADM2587E": ("ADM2587E", "RS485 isolé du reste de la carte."),
    "MAX3232E": ("MAX3232E", "RS232."),
    "ISOW1044": ("ISOW1044", "CAN isolé du reste de la carte."),
    "INA228": ("INA228", "Mesure le courant du shunt et compte les Ah."),
    "PCF85063": ("PCF85063", "Horloge."),
    "Pile": ("Pile CR1220", "Garde l'heure quand la boîte est éteinte."),
    "Buzzer": ("Buzzer", "Signal sonore."),
    "Connecteur FFC": ("Connecteur de nappe, 30 voies", "Liaison vers la carte B."),
    "Bornier secteur": ("Bornier secteur L / N", "230 V~ pris avant le convertisseur. Détection seulement."),
    "Varistance": ("Varistance 275 V~", "Absorbe les surtensions du secteur."),
    "Résistance fusible": ("Résistance fusible 10 Ω", "Coupe en cas de défaut."),
    "Résistances 3": ("3 résistances 68 kΩ", "Limitent le courant à environ 1 mA."),
    "Optocoupleur": ("Optocoupleur LTV-814S", "Barrière d'isolement. Donne « secteur présent »."),
}
ROLES_B = {
    "ESP32-S3": ("ESP32-S3-WROOM-1", "Processeur principal, WiFi et Bluetooth."),
    "ESP32-H2": ("ESP32-H2-MINI-1", "Radio Zigbee."),
    "Voyant RGB": ("Voyant ÉTAT", "Trois couleurs : état de la boîte."),
    "Voyant secteur": ("Voyant SECTEUR", "Vert : secteur présent. Rouge : coupure. Éteint : inconnu."),
    "Bouton appairage": ("Bouton APPAIRAGE", "Ajout d'un appareil, mise en service."),
    "Bouton reset": ("Bouton RESET", "Redémarrage, avec une pointe."),
    "USB-C": ("Prise USB-C", "Programmation et diagnostic."),
    "Connecteur FFC": ("Connecteur de nappe, 30 voies", "Sous la carte, vers la carte A."),
}


A_GAUCHE = ("Optocoupleur", "ESP32-H2")                                          # repère à gauche de préférence
CENTRE = ("Buzzer", "Pile", "Condensateurs", "Bouton appairage", "Varistance")   # repère posé sur la pièce


def font(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def role(roles, name):
    for k, v in roles.items():
        if name.startswith(k):
            return v
    raise KeyError(name)


def dashed(d, p0, p1, fill, width, dash=14, gap=9):
    (x0, y0), (x1, y1) = p0, p1
    length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    n = int(length // (dash + gap)) + 1
    for i in range(n):
        a = i * (dash + gap) / length
        b = min((i * (dash + gap) + dash) / length, 1)
        if a >= 1:
            break
        d.line([(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a), (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b)], fill=fill, width=width)


def dashed_rect(d, box, fill, width):
    x0, y0, x1, y1 = box
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        dashed(d, a, b, fill, width)


def dim_h(d, xa, xb, y, text, f):
    d.line([(xa, y), (xb, y)], fill=GREY, width=3)
    for x in (xa, xb):
        d.line([(x, y - 14), (x, y + 14)], fill=GREY, width=3)
    tw = d.textlength(text, font=f)
    d.rectangle([(xa + xb) / 2 - tw / 2 - 10, y - 22, (xa + xb) / 2 + tw / 2 + 10, y + 22], fill=PAPER)
    d.text(((xa + xb) / 2, y), text, font=f, fill=GREY, anchor="mm")


def dim_v(im, d, x, ya, yb, text, f):
    d.line([(x, ya), (x, yb)], fill=GREY, width=3)
    for y in (ya, yb):
        d.line([(x - 14, y), (x + 14, y)], fill=GREY, width=3)
    tw = int(d.textlength(text, font=f)) + 20
    lab = Image.new("RGB", (tw, 44), PAPER)
    ImageDraw.Draw(lab).text((tw / 2, 22), text, font=f, fill=GREY, anchor="mm")
    lab = lab.rotate(90, expand=True)
    im.paste(lab, (int(x - 22), int((ya + yb) / 2 - tw / 2)))


def overview(src, out, key, title, sub, parts, origin, size, roles, notes, hidden=(), zone=None, extra=()):
    meta = json.load(open(os.path.join(src, key + ".json")))
    ppm = meta["ppm"]
    k = ppm / 22.0                                        # tout est dessiné pour 22 px/mm
    render = Image.open(os.path.join(src, key + ".png")).convert("RGBA")
    rw, rh = render.size
    ml, mt, legend_w = int(170 * k), int(340 * k), int(1260 * k)
    rows = len(parts)
    body_h = max(rh + int(150 * k), int((rows * 92 + 60 + len(notes) * 50 + 80) * k))
    W, Ht = ml + rw + int(90 * k) + legend_w, mt + body_h + int(60 * k)
    im = Image.new("RGB", (W, Ht), PAPER)
    d = ImageDraw.Draw(im)
    f_title, f_sub = font(int(64 * k), True), font(int(34 * k))
    f_num, f_name, f_role, f_dim = font(int(30 * k), True), font(int(32 * k), True), font(int(28 * k)), font(int(30 * k))
    d.text((ml, int(60 * k)), title, font=f_title, fill=INK)
    d.text((ml, int(152 * k)), sub, font=f_sub, fill=GREY)

    # ombre légère puis rendu
    im.paste(render, (ml, mt), render)
    d = ImageDraw.Draw(im, "RGBA")

    def px(x, y):                                         # mm (repère du boîtier) → pixels
        return ml + (x - meta["x0"]) * ppm, mt + (meta["y1"] - y) * ppm

    ox, oy = origin
    bw, bh = size
    if zone:
        zx0, zy1 = px(ox + zone["x"], oy + zone["y"])
        zx1, zy0 = px(ox + bw, oy + bh)
        d.rectangle([zx0, zy0, zx1, zy1], fill=(220, 30, 30, 30))
        dashed_rect(d, (zx0, zy0, zx1, zy1), RED + (255,), max(3, int(5 * k)))
    for name, x, y, w, h in hidden:
        a, b = px(ox + x, oy + y + h), px(ox + x + w, oy + y)
        dashed_rect(d, (a[0], a[1], b[0], b[1]), (255, 255, 255, 230), max(2, int(4 * k)))
    for label, pts in extra:
        for sx, sy in pts:
            cx, cy = px(sx, sy)
            d.text((cx, cy - int(64 * k)), label, font=font(int(24 * k), True), fill=(255, 255, 255, 235), anchor="mm",
                   stroke_width=max(2, int(4 * k)), stroke_fill=(10, 40, 20, 255))

    # repères numérotés : au centre des grandes pièces, à côté des petites
    r = int(27 * k)
    rects = [(px(ox + x, oy + y + dd)[0], px(ox + x, oy + y + dd)[1], px(ox + x + w, oy + y)[0], px(ox + x + w, oy + y)[1])
             for _n, _g, x, y, w, dd, _h in parts]
    for _label, pts in extra:
        for sx, sy in pts:
            cx, cy = px(sx, sy)
            rects.append((cx - 2.2 * ppm, cy - 4.2 * ppm, cx + 2.2 * ppm, cy + 2.2 * ppm))
    placed = []

    def free(cx, cy, skip):
        if not (ml + r < cx < ml + rw - r and mt + r < cy < mt + rh - r):
            return False
        for j, (a, b, c, e) in enumerate(rects):
            if j != skip and a - r < cx < c + r and b - r < cy < e + r:
                return False
        return all((cx - qx) ** 2 + (cy - qy) ** 2 > (2.3 * r) ** 2 for qx, qy in placed)

    for i, (name, _g, x, y, w, dd, _h) in enumerate(parts):
        a, b, c, e = rects[i]
        cx, cy = (a + c) / 2, (b + e) / 2
        mx, my = cx, cy
        if min(w, dd) < 5.2 or name in {h[0] for h in hidden} or (_g in ("ci", "module") and not name.startswith(CENTRE)):
            g = r + int(16 * k)
            cands = [(c - cx + g, 0), (a - cx - g, 0), (0, b - cy - g), (0, e - cy + g),
                     (c - cx + g, b - cy - g), (a - cx - g, b - cy - g), (c - cx + g, e - cy + g),
                     (a - cx - g, e - cy + g)]
            if name.startswith(A_GAUCHE):
                cands.insert(0, cands.pop(1))
            for ddx, ddy in cands:
                if free(cx + ddx, cy + ddy, i):
                    mx, my = cx + ddx, cy + ddy
                    break
            if (mx, my) != (cx, cy):
                sx, sy = min(max(mx, a), c), min(max(my, b), e)      # départ du trait : bord de la pièce
                d.line([(sx, sy), (mx, my)], fill=(255, 255, 255, 255), width=max(2, int(4 * k)))
            elif min(w, dd) >= 8:                                      # pas de place autour : coin de la pièce
                mx, my = a + r + int(8 * k), b + r + int(8 * k)
        placed.append((mx, my))
        d.ellipse([mx - r, my - r, mx + r, my + r], fill=(255, 255, 255, 255), outline=INK + (255,), width=max(2, int(4 * k)))
        d.text((mx, my), str(i + 1), font=f_num, fill=INK + (255,), anchor="mm")

    d = ImageDraw.Draw(im)
    # cotes
    xa, ya = px(ox, oy + bh)
    xb, yb = px(ox + bw, oy)
    dim_h(d, xa, xb, mt - int(40 * k), f"{bw:g} mm".replace(".", ","), f_dim)
    dim_v(im, d, ml - int(70 * k), ya, yb, f"{bh:g} mm".replace(".", ","), f_dim)

    # légende
    lx, ly = ml + rw + int(90 * k), mt
    for i, (name, *_rest) in enumerate(parts):
        short, what = role(roles, name)
        hv = zone is not None and name.startswith(("Bornier secteur", "Varistance", "Résistance fusible", "Résistances 3",
                                                   "Optocoupleur"))
        cy = ly + int(34 * k)
        d.ellipse([lx, cy - r, lx + 2 * r, cy + r], fill=(255, 255, 255), outline=RED if hv else INK, width=max(2, int(4 * k)))
        d.text((lx + r, cy), str(i + 1), font=f_num, fill=RED if hv else INK, anchor="mm")
        d.text((lx + int(78 * k), ly + int(2 * k)), short, font=f_name, fill=INK)
        d.text((lx + int(78 * k), ly + int(44 * k)), what, font=f_role, fill=GREY)
        ly += int(92 * k)
    ly += int(30 * k)
    d.line([(lx, ly), (W - int(60 * k), ly)], fill=(205, 209, 214), width=2)
    ly += int(26 * k)
    for n in notes:
        d.text((lx, ly), n, font=f_role, fill=RED if n.startswith("⚠") or "230 V" in n and "Zone" in n else GREY)
        ly += int(46 * k)
    # échelle
    sx, sy = ml, mt + rh + int(70 * k)
    d.line([(sx, sy), (sx + 10 * ppm, sy)], fill=INK, width=max(3, int(5 * k)))
    for t in (0, 10 * ppm):
        d.line([(sx + t, sy - 12), (sx + t, sy + 12)], fill=INK, width=max(3, int(5 * k)))
    d.text((sx + 10 * ppm + int(20 * k), sy), "10 mm", font=f_dim, fill=INK, anchor="lm")
    path = os.path.join(out, f"apercu-{key}.png")
    im.save(path, optimize=True)
    print("aperçu :", path, im.size)


def main():
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    m, f = H.MAIN, H.FRONT
    overview(
        src, out, "carteA", "Carte A : alimentation et liaisons",
        "Au fond du boîtier 4 modules. Vue de dessus, schéma rév. 0.3. Le bas de l'image est le bas du boîtier.",
        H.MAIN_PARTS, (m["x"], m["y"]), (m["w"], m["h"]), ROLES_A,
        ["Zone 230 V~ (en rouge, repères 22 à 26) : rien d'autre à moins de 8 mm,",
         "fente fraisée sous l'optocoupleur. Jamais ouvrir le boîtier sous tension.",
         "V : vis de fixation dans le boîtier.  E : entretoise qui porte la carte B.",
         "Les petits composants (résistances, condensateurs, fusibles) ne sont pas",
         "dessinés ici. Le placement final sera fixé au routage."],
        zone=H.MAINS_ZONE,
        extra=(("V", H.SCREWS_A), ("E", H.STANDOFFS)))
    fx, fy = H.front_origin()
    ffc = [(n, x, y, w, dd) for n, _g, x, y, w, dd, _h in H.FRONT_PARTS if n.startswith("Connecteur")]
    overview(
        src, out, "carteB", "Carte B : processeur, radio et face avant",
        "Derrière la face avant, portée par trois entretoises. Vue de dessus, schéma rév. 0.3.",
        H.FRONT_PARTS, (fx, fy), (f["w"], f["h"]), ROLES_B,
        ["Le connecteur de nappe (pointillés) est soudé sous la carte.",
         "Les antennes des deux modules restent dégagées : pas de cuivre dessous."],
        hidden=ffc)


if __name__ == "__main__":
    main()
