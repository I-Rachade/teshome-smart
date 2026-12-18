#!/bin/sh
# Rendus PNG du boîtier (OpenSCAD + Xvfb). Usage : sh hardware/scripts/rendus.sh
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
TMP=$(mktemp -d)
python3 -I - "$ROOT" "$TMP" <<'PY'
import sys
root, tmp = sys.argv[1], sys.argv[2]
sys.path.insert(0, root + "/hardware/scripts")
import boitier as b
from build123d import export_stl, Pos
g = b.part_groups()
export_stl(b.make_pcb(), tmp + "/pcb.stl")
for k, v in g.items():
    export_stl(v, f"{tmp}/{k}.stl")
lid = b.make_lid()
export_stl(lid, tmp + "/lid.stl")
export_stl(Pos(0, 0, 45) * lid, tmp + "/lid_up.stl")
export_stl(Pos(0, 0, 22) * b.make_pcb(), tmp + "/pcb_up.stl")
for k, v in g.items():
    export_stl(Pos(0, 0, 22) * v, f"{tmp}/{k}_up.stl")
PY
B="$ROOT/hardware/boitier"
parts() { # $1 = suffixe
  cat <<S
color([0.10,0.42,0.24]) import("$TMP/pcb$1.stl");
color([0.55,0.57,0.60]) import("$TMP/connecteurs$1.stl");
color([0.82,0.83,0.85]) import("$TMP/modules$1.stl");
color([0.15,0.15,0.17]) import("$TMP/circuits$1.stl");
S
}
{ echo 'color([0.95,0.95,0.92]) import("'"$B"'/boitier-base.stl");'; parts ""; } > "$TMP/ouvert.scad"
{ echo 'color([0.95,0.95,0.92]) import("'"$B"'/boitier-base.stl");'; echo 'color([0.26,0.28,0.31]) import("'"$TMP"'/lid.stl");'; } > "$TMP/ferme.scad"
{ echo 'color([0.95,0.95,0.92]) import("'"$B"'/boitier-base.stl");'; echo 'color([0.26,0.28,0.31,0.9]) import("'"$TMP"'/lid_up.stl");'; parts "_up"; } > "$TMP/eclate.scad"
R() { xvfb-run -a -s "-screen 0 1600x1200x24" openscad -o "$B/$1.png" --imgsize=1400,1000 --viewall --autocenter \
      --camera=0,0,0,$2,0,$3,0 --colorscheme=Tomorrow "$TMP/$4.scad" >/dev/null 2>&1; }
R rendu-ouvert 55 25 ouvert
R rendu-ferme 55 25 ferme
R rendu-eclate 70 30 eclate
R rendu-arriere 55 205 ferme
rm -rf "$TMP"
ls "$B"/*.png
