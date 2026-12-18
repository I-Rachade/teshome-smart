"""
Fichiers de fabrication JLCPCB depuis la carte routée : Gerber + perçages (ZIP), BOM et positions (CPL).

Usage : /usr/bin/python3 hardware/scripts/fabrication.py
Sorties dans hardware/kicad/fabrication/
"""
import csv
import os
import subprocess
import zipfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD = os.path.normpath(os.path.join(HERE, "..", "kicad"))
PCB = os.path.join(KICAD, "teshome-hub.kicad_pcb")
OUT = os.path.join(KICAD, "fabrication")
D = 70.0  # profondeur de la carte (coordonnées JLCPCB : origine en bas à gauche)

# Références LCSC relevées sur lcsc.com (décembre 2026). Les autres composants (résistances, condensateurs
# courants) sont associés par l'outil BOM de JLCPCB à partir de la valeur et du boîtier.
LCSC = {
    "ESP32-S3-WROOM-1-N8R2": "C2913204",
    "ESP32-H2-MINI-1-N4": "C18203134",
    "W5500": "C32843",
    "ADM2587EBRWZ": "C12081",
    "LM5164DDAR": "C477928",
    "TPS62162DSGR": "C40256",
    "MAX3232EIDR": "C193666",
    "PCF85063AT/1": "C2669637",
    "USBLC6-2SC6": "C7519",
    "SM712-02HTG": "C172881",
    "HR911105A": "C12074",
    "54602-908LF": "C2847314",
    "TYPE-C-31-M-12": "C165948",
    "SRR1260-470M": "C1329363",
    "150141M173100": "C5342281",
    "CMT-8504-100-SMT": "C3811795",
    "SI7489DP-T1-E3": "C141576",
}
MPN_FIELD = "MPN"


def main():
    os.makedirs(OUT, exist_ok=True)
    board = pcbnew.LoadBoard(PCB)
    # Nomenclature : on reprend la référence fabricant posée par carte.py dans le champ « MPN » si présent,
    # sinon dans la table de carte.py.
    import sys
    sys.path.insert(0, HERE)
    import carte  # noqa: E402
    mpn = {ref: v[5] for ref, v in carte.ACTIVE.items()}
    for ref, base, _val, _fp, _pins in carte.passives():
        mpn[ref] = carte.MPN.get(base, "")

    groups = {}
    rows = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith("H"):
            continue
        name = fp.GetFPID().GetLibItemName().wx_str()
        key = (fp.GetValue(), name, mpn.get(ref, ""))
        groups.setdefault(key, []).append(ref)
        p = fp.GetPosition()
        rows.append([ref, f"{pcbnew.ToMM(p.x):.3f}mm", f"{D - pcbnew.ToMM(p.y):.3f}mm", "Top",
                     f"{fp.GetOrientationDegrees() % 360:.0f}"])

    with open(os.path.join(OUT, "bom-jlcpcb.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "Manufacturer Part", "LCSC Part #"])
        for (value, footprint, m), refs in sorted(groups.items(), key=lambda kv: sorted(kv[1])[0]):
            w.writerow([value, ",".join(sorted(refs)), footprint, m, LCSC.get(m, "")])
    with open(os.path.join(OUT, "cpl-jlcpcb.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(sorted(rows))

    gdir = os.path.join(OUT, "gerber")
    os.makedirs(gdir, exist_ok=True)
    for old in os.listdir(gdir):
        os.remove(os.path.join(gdir, old))
    subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "--layers",
                    "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.SilkS,F.Mask,B.Mask,B.SilkS,Edge.Cuts",
                    "--subtract-soldermask", "--no-x2", "-o", gdir + "/", PCB], check=True, capture_output=True)
    subprocess.run(["kicad-cli", "pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th",
                    "-o", gdir + "/", PCB], check=True, capture_output=True)
    zpath = os.path.join(OUT, "teshome-hub-rev0.1-gerber.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(os.listdir(gdir)):
            z.write(os.path.join(gdir, n), n)
    print(f"{len(rows)} composants, {len(groups)} lignes de BOM, {zpath}")


if __name__ == "__main__":
    main()
