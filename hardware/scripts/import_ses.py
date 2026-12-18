"""
Importe dans la carte KiCad les pistes et vias d'une session Specctra (.ses) produite par Freerouting.

Usage : /usr/bin/python3 hardware/scripts/import_ses.py carte.kicad_pcb routage.ses
Le fichier .kicad_pcb est réécrit avec les pistes ; les zones de cuivre sont à remplir dans KiCad (touche B).
"""
import re
import sys

import pcbnew


def parse(text):
    tokens = re.findall(r'\(|\)|"[^"]*"|[^\s()]+', text)
    stack = [[]]
    for t in tokens:
        if t == "(":
            stack.append([])
        elif t == ")":
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(t.strip('"'))
    return stack[0][0]


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def main(pcb_path, ses_path):
    board = pcbnew.LoadBoard(pcb_path)
    ses = parse(open(ses_path, encoding="utf-8").read())
    routes = find(ses, "routes")[0]
    res = find(routes, "resolution")[0]
    per_mm = float(res[2]) * (1000.0 if res[1] == "um" else 1.0)   # unités SES par mm

    def pt(x, y):
        return pcbnew.VECTOR2I(pcbnew.FromMM(float(x) / per_mm), pcbnew.FromMM(-float(y) / per_mm))

    layers = {board.GetLayerName(i): i for i in range(pcbnew.PCB_LAYER_ID_COUNT)}
    for t in list(board.GetTracks()):
        board.Remove(t)

    n_tracks = n_vias = 0
    missing = set()
    for netnode in find(find(routes, "network_out")[0], "net"):
        name = netnode[1]
        net = board.FindNet(name)
        if net is None:
            missing.add(name)
            continue
        for wire in find(netnode, "wire"):
            path = find(wire, "path")[0]
            layer, width, coords = path[1], float(path[2]), path[3:]
            pts = [pt(coords[i], coords[i + 1]) for i in range(0, len(coords) - 1, 2)]
            for a, b in zip(pts, pts[1:]):
                tr = pcbnew.PCB_TRACK(board)
                tr.SetStart(a)
                tr.SetEnd(b)
                tr.SetWidth(pcbnew.FromMM(width / per_mm))
                tr.SetLayer(layers[layer])
                tr.SetNet(net)
                board.Add(tr)
                n_tracks += 1
        for via in find(netnode, "via"):
            m = re.search(r"_(\d+):(\d+)_um", via[1])
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pt(via[2], via[3]))
            v.SetWidth(pcbnew.FromMM(int(m.group(1)) / 1000))
            v.SetDrill(pcbnew.FromMM(int(m.group(2)) / 1000))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(net)
            board.Add(v)
            n_vias += 1
    pcbnew.SaveBoard(pcb_path, board)
    print(f"{n_tracks} segments, {n_vias} vias importés")
    if missing:
        print("Réseaux inconnus dans la carte :", ", ".join(sorted(missing)))
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
