"""Termine les liaisons que Freerouting laisse ouvertes : petit routeur en grille (A*), deux couches, vias.

Freerouting 1.8 laisse parfois 3 ou 4 liaisons non faites sur la carte A rév. 0.4 (broches de U6, U10, U12),
même avec plus de passes ou une autre stratégie. Ce module les trace après l'import du routage :

  - les liaisons manquantes sont lues dans le rapport DRC de KiCad (« Missing connection between items ») ;
  - chaque couche extérieure (dessus, dessous) est rastérisée au pas de 0,025 mm : tout cuivre d'un autre réseau,
    élargi de l'isolement de sa classe + la demi-largeur de la piste, est interdit, de même que les zones
    d'interdiction (isolements RS485, CAN, 230 V) et une bande de 0,35 mm le long du bord ;
  - A* entre le cuivre de départ et celui d'arrivée, en 8 directions, avec changement de couche par un via
    là où le via tient sur les deux couches ;
  - le chemin est simplifié en segments, ajouté à la carte, puis le DRC refait le contrôle complet.

Rien ici ne contourne le DRC : les pistes ajoutées sont contrôlées comme les autres.
"""
import heapq
import math
import re

import numpy as np
import pcbnew
from PIL import Image, ImageDraw, ImageFilter

PAS = 0.025           # mm par case
VIA_D, VIA_P = 0.6, 0.3
COUT_VIA = 80         # en cases
FENETRE = 10.0        # mm autour des deux extrémités : la recherche reste dans ce rectangle


def manquantes(rapport):
    """Paires de points (mm, repère KiCad) des liaisons manquantes, lues dans un rapport DRC."""
    paires, cur = [], None
    for line in open(rapport, encoding="utf-8"):
        if line.startswith("["):
            cur = [] if line.startswith("[unconnected_items]") else None
            if cur is not None:
                paires.append(cur)
            continue
        if cur is not None:
            m = re.match(r"\s+@\(([-\d.]+) mm, ([-\d.]+) mm\): (.*)", line)
            if m and len(cur) < 2:
                cur.append((float(m.group(1)), float(m.group(2)), m.group(3)))
    return [p for p in paires if len(p) == 2]


class Grille:
    def __init__(self, board):
        self.board = board
        bb = board.GetBoardEdgesBoundingBox()
        self.x0, self.y0 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop())
        self.w = int(round(pcbnew.ToMM(bb.GetWidth()) / PAS)) + 1
        self.h = int(round(pcbnew.ToMM(bb.GetHeight()) / PAS)) + 1
        self.couches = [pcbnew.F_Cu, pcbnew.B_Cu]
        ds = board.GetDesignSettings()
        self.ds = ds

    def ij(self, x, y):
        return int(round((x - self.x0) / PAS)), int(round((y - self.y0) / PAS))

    def xy(self, i, j):
        return float(self.x0 + int(i) * PAS), float(self.y0 + int(j) * PAS)

    def _poly(self, draw, ps):
        for k in range(ps.OutlineCount()):
            o = ps.Outline(k)
            pts = [((pcbnew.ToMM(o.CPoint(n).x) - self.x0) / PAS, (pcbnew.ToMM(o.CPoint(n).y) - self.y0) / PAS)
                   for n in range(o.PointCount())]
            if len(pts) >= 3:
                draw.polygon(pts, fill=1)

    def _isolement(self, item):
        try:
            return max(0.2, pcbnew.ToMM(item.GetOwnClearance(item.GetLayer())))
        except Exception:
            return 0.2

    def masque(self, net, marge):
        """Une image par couche : 1 = interdit pour un point situé à `marge` + isolement du cuivre étranger."""
        out = []
        for layer in self.couches:
            im = Image.new("1", (self.w, self.h), 0)
            dr = ImageDraw.Draw(im)
            items = list(self.board.GetPads()) + list(self.board.GetTracks())
            for it in items:
                if it.GetNetCode() == net and net != 0:
                    continue
                if not it.IsOnLayer(layer):
                    continue
                ps = pcbnew.SHAPE_POLY_SET()
                cl = self._isolement(it)
                self.dessiner(dr, it, layer, cl + marge + 0.02)
                if it.GetClass() == "PAD" and it.HasHole():            # trou : isolement au perçage aussi
                    ps2 = pcbnew.SHAPE_POLY_SET()
                    it.TransformHoleToPolygon(ps2, pcbnew.FromMM(0.25 + marge), pcbnew.FromMM(0.005))
                    self._poly(dr, ps2)
            for z in self.board.Zones():
                if z.GetIsRuleArea() and z.GetDoNotAllowTracks() and z.IsOnLayer(layer):
                    ps2 = pcbnew.SHAPE_POLY_SET(z.Outline())
                    ps2.Inflate(pcbnew.FromMM(marge), 16)
                    self._poly(dr, ps2)
            for d in self.board.GetDrawings():                          # bord de carte et fente : boîte élargie
                if d.GetLayer() == pcbnew.Edge_Cuts:
                    bb = d.GetBoundingBox()
                    e = 0.35 + marge
                    dr.rectangle([(pcbnew.ToMM(bb.GetLeft()) - e - self.x0) / PAS, (pcbnew.ToMM(bb.GetTop()) - e - self.y0) / PAS,
                                  (pcbnew.ToMM(bb.GetRight()) + e - self.x0) / PAS,
                                  (pcbnew.ToMM(bb.GetBottom()) + e - self.y0) / PAS], fill=1)
            a = np.array(im, dtype=bool)
            out.append(a)
        return out

    def cuivre(self, item, layer, retrait=0.0):
        """Cuivre de l'objet ; avec `retrait`, seulement les points où une piste de demi-largeur `retrait`
        reste entièrement dans ce cuivre (sinon le bord de la piste déborde vers le plot voisin)."""
        im = Image.new("1", (self.w, self.h), 0)
        if not item.IsOnLayer(layer):
            return np.array(im, dtype=bool)
        self.dessiner(ImageDraw.Draw(im), item, layer, -0.02)
        n = int(math.ceil(retrait / PAS))
        if n > 0:
            ero = im.convert("L").filter(ImageFilter.MinFilter(2 * n + 1)).point(lambda v: 255 if v else 0).convert("1")
            if np.array(ero, dtype=bool).any():
                im = ero
            else:                                   # plot plus étroit que la piste : son centre seulement
                im = Image.new("1", (self.w, self.h), 0)
                p = item.GetPosition()
                i, j = self.ij(pcbnew.ToMM(p.x), pcbnew.ToMM(p.y))
                im.putpixel((i, j), 1)
        return np.array(im, dtype=bool)

    def dessiner(self, dr, it, layer, e):
        """Cuivre de l'objet sur la couche, élargi de e mm (les pistes et vias sont dessinés directement :
        TransformShapeToPolygon des pistes demande une énumération que KiCad 7 n'exporte pas en Python)."""
        M = pcbnew.ToMM
        if it.GetClass() == "PAD":
            ps = pcbnew.SHAPE_POLY_SET()
            it.TransformShapeToPolygon(ps, layer, pcbnew.FromMM(max(e, 0)), pcbnew.FromMM(0.005))
            self._poly(dr, ps)
            return
        r = M(it.GetWidth()) / 2 + e
        if it.GetClass() == "PCB_VIA":
            cx, cy = (M(it.GetPosition().x) - self.x0) / PAS, (M(it.GetPosition().y) - self.y0) / PAS
            dr.ellipse([cx - r / PAS, cy - r / PAS, cx + r / PAS, cy + r / PAS], fill=1)
            return
        a = ((M(it.GetStart().x) - self.x0) / PAS, (M(it.GetStart().y) - self.y0) / PAS)
        b = ((M(it.GetEnd().x) - self.x0) / PAS, (M(it.GetEnd().y) - self.y0) / PAS)
        dr.line([a, b], fill=1, width=max(1, int(round(2 * r / PAS))))
        for cx, cy in (a, b):
            dr.ellipse([cx - r / PAS, cy - r / PAS, cx + r / PAS, cy + r / PAS], fill=1)


def trouver(board, x, y, desc):
    """L'objet du rapport DRC : pastille, piste ou via du bon réseau sous le point."""
    m = re.search(r"\[([^\]]+)\]", desc)
    net = m.group(1) if m else None
    pos = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
    cands = [p for p in board.GetPads() if p.GetNetname() == net and p.HitTest(pos)]
    cands += [t for t in board.GetTracks() if t.GetNetname() == net and t.HitTest(pos, pcbnew.FromMM(0.05))]
    return (cands[0] if cands else None), net


PROTEGES = {"GND", "+3V3", "GND_ISO", "GND_CAN"}   # réseaux des plans : jamais dégagés
FIGES = set()                                       # réseaux déjà terminés ici : on ne les dégage plus


def degager(board, item, rayon=0.9):
    """Retire autour de `item` les pistes et vias des autres réseaux (seulement les tronçons proches) :
    ces réseaux redeviennent des liaisons manquantes, retracées au tour suivant, après celle qui était
    enfermée. Renvoie les réseaux touchés."""
    c = item.GetPosition()
    r = pcbnew.FromMM(rayon)
    net = item.GetNetCode()
    out = []
    for t in list(board.GetTracks()):
        if t.GetNetCode() in (net, 0) or t.GetNetname() in PROTEGES | FIGES:
            continue
        if t.GetClass() == "PCB_VIA":
            d = (t.GetPosition() - c).EuclideanNorm()
        else:
            d = pcbnew.SEG(t.GetStart(), t.GetEnd()).Distance(c)
        if d < r:
            out.append(t)
    nets = sorted({t.GetNetname() for t in out})
    for t in out:
        board.Remove(t)
    return nets


def router(board, a, b, net_name, largeur):
    g = Grille(board)
    net = board.FindNet(net_name).GetNetCode()
    pistes = g.masque(net, largeur / 2)
    vias = g.masque(net, VIA_D / 2)
    via_ok = ~(vias[0] | vias[1])
    dep = [g.cuivre(a, L, largeur / 2 + 0.01) for L in g.couches]
    arr = [g.cuivre(b, L, largeur / 2 + 0.01) for L in g.couches]
    libre = [~pistes[k] | dep[k] | arr[k] for k in range(2)]
    # les cases de départ et d'arrivée sont dans le cuivre même : on autorise un petit voisinage
    starts = [(k, i, j) for k in range(2) for j, i in zip(*np.nonzero(dep[k]))]
    goal = arr
    cible = arr_idx(arr)
    if not cible or not starts:
        return None
    gi = float(np.mean([s[1] for s in cible]))
    gj = float(np.mean([s[2] for s in cible]))

    xs = [s[1] for s in starts] + [s[1] for s in cible]
    ys = [s[2] for s in starts] + [s[2] for s in cible]
    f = int(FENETRE / PAS)
    imin, imax, jmin, jmax = max(0, min(xs) - f), min(g.w - 1, max(xs) + f), max(0, min(ys) - f), min(g.h - 1, max(ys) + f)

    def h(i, j):
        return math.hypot(i - gi, j - gj) * 0.9

    dist = {}
    prev = {}
    pq = []
    for s in starts:
        dist[s] = 0.0
        heapq.heappush(pq, (h(s[1], s[2]), 0.0, s))
    moves = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
             (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
    fin = None
    n = 0
    while pq:
        f, d, (k, i, j) = heapq.heappop(pq)
        if d > dist.get((k, i, j), 1e18):
            continue
        n += 1
        if n > 6_000_000:
            break
        if goal[k][j, i] and not dep[k][j, i]:
            fin = (k, i, j)
            break
        for di, dj, c in moves:
            ni, nj = i + di, j + dj
            if imin <= ni <= imax and jmin <= nj <= jmax and libre[k][nj, ni]:
                nd = d + c
                if nd < dist.get((k, ni, nj), 1e18):
                    dist[(k, ni, nj)] = nd
                    prev[(k, ni, nj)] = (k, i, j)
                    heapq.heappush(pq, (nd + h(ni, nj), nd, (k, ni, nj)))
        if via_ok[j, i] and libre[1 - k][j, i]:
            nd = d + COUT_VIA
            s2 = (1 - k, i, j)
            if nd < dist.get(s2, 1e18):
                dist[s2] = nd
                prev[s2] = (k, i, j)
                heapq.heappush(pq, (nd + h(i, j), nd, s2))
    if fin is None:
        return None
    chemin = [fin]
    while chemin[-1] in prev:
        chemin.append(prev[chemin[-1]])
    chemin.reverse()
    return g, chemin


def arr_idx(arr):
    out = []
    for k in range(2):
        js, is_ = np.nonzero(arr[k])
        out += [(k, i, j) for i, j in zip(is_, js)]
    return out


def poser(board, g, chemin, net_name, largeur):
    net = board.FindNet(net_name)
    # segments : coupe aux changements de direction et de couche
    pts = []
    for idx, s in enumerate(chemin):
        if idx == 0 or idx == len(chemin) - 1:
            pts.append(s)
            continue
        p, q = chemin[idx - 1], chemin[idx + 1]
        if p[0] != s[0] or q[0] != s[0] or (s[1] - p[1], s[2] - p[2]) != (q[1] - s[1], q[2] - s[2]):
            pts.append(s)
    n_t = n_v = 0
    for p, q in zip(pts, pts[1:]):
        if p[0] != q[0]:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(*(pcbnew.FromMM(c) for c in g.xy(p[1], p[2]))))
            v.SetWidth(pcbnew.FromMM(VIA_D))
            v.SetDrill(pcbnew.FromMM(VIA_P))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(net)
            board.Add(v)
            n_v += 1
            continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I(*(pcbnew.FromMM(c) for c in g.xy(p[1], p[2]))))
        t.SetEnd(pcbnew.VECTOR2I(*(pcbnew.FromMM(c) for c in g.xy(q[1], q[2]))))
        t.SetWidth(pcbnew.FromMM(largeur))
        t.SetLayer(g.couches[p[0]])
        t.SetNet(net)
        board.Add(t)
        n_t += 1
    return n_t, n_v


def essais(board, a, b, net, largeur):
    global FENETRE
    r, l = None, largeur
    for l, fen in ((largeur, 10.0), (0.15, 25.0)):        # en dernier recours : piste fine, recherche élargie
        FENETRE = fen
        r = router(board, a, b, net, l)
        if r is not None:
            break
    FENETRE = 10.0
    return r, l


def completer(board, rapport, largeur=0.2, degagement=True):
    """Trace les liaisons manquantes du rapport DRC. Renvoie la liste (réseau, résultat).
    Une liaison enfermée (aucun chemin) : on dégage les pistes voisines de ses deux bouts et on réessaie ;
    les réseaux dégagés sont retracés au tour suivant (nouveau rapport DRC)."""
    res = []
    for (x1, y1, d1), (x2, y2, d2) in manquantes(rapport):
        a, net = trouver(board, x1, y1, d1)
        b, _ = trouver(board, x2, y2, d2)
        if a is None or b is None:
            res.append((net, "objet introuvable (zone ?)"))
            continue
        r, l = essais(board, a, b, net, largeur)
        for rayon in (0.9, 1.6, 2.4):        # dégager autour des deux bouts, de plus en plus large
            if r is not None or not degagement:
                break
            res.append((net, "dégagé", rayon, degager(board, a, rayon) + degager(board, b, rayon)))
            r, l = essais(board, a, b, net, largeur)
        if r is None:
            res.append((net, "pas de chemin"))
            continue
        FIGES.add(net)
        res.append((net, poser(board, *r, net, l)))
    return res
