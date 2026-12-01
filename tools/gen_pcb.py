"""Build heart_sensor.kicad_pcb: place footprints, assign nets from the schematic
netlist, auto-route on a 2-layer grid, add GND pours, silkscreen and outline.
Run with KiCad's bundled Python (needs the pcbnew module)."""
import heapq, json, math, os, re, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from design import PARTS, BOARD, LOGO_Y0
from logo import add_logo, patch_stackup

PROJ = os.path.abspath(os.path.join(HERE, ".."))
FPDIR = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
MM = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))

TW, CL, VIA_D, VIA_DRILL = 0.4, 0.2, 0.8, 0.4
PITCH = 0.25
EDGE_CL = 0.5


def read_netlist():
    t = open(os.path.join(PROJ, "out", "heart_sensor.net"), encoding="utf-8").read()
    t = t[t.index("(nets"):]
    nets = {}
    for m in re.finditer(r'\(net\s+\(code "?\d+"?\)\s+\(name "([^"]+)"\)(.*?)\n\t\t\)', t, re.S):
        nets[m.group(1)] = re.findall(r'\(ref "(\w+)"\)\s+\(pin "(\w+)"\)', m.group(2))
    return nets


def main():
    nets = read_netlist()
    uu = json.load(open(os.path.join(HERE, "uuids.json")))
    pcb_path = os.path.join(PROJ, "heart_sensor.kicad_pcb")
    if os.path.exists(pcb_path):
        os.remove(pcb_path)
    board = pcbnew.NewBoard(pcb_path)
    bx, by, bw, bh = BOARD

    # ---------- footprints ----------
    fps = {}
    for ref, (lib_id, val, fpid, _n, _s, (x, y, rot), desc) in PARTS.items():
        lib, name = fpid.split(":")
        fp = pcbnew.FootprintLoad(os.path.join(FPDIR, lib + ".pretty"), name)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(ref)
        fp.SetValue(val)
        fp.SetPosition(V(x, y))
        if rot:
            fp.SetOrientationDegrees(rot)
        fp.SetPath(pcbnew.KIID_PATH("/" + uu["parts"][ref]))
        fp.SetSheetname("/")
        fp.SetSheetfile("heart_sensor.kicad_sch")
        board.Add(fp)
        fps[ref] = fp
        fp.Value().SetVisible(False)
        for f in fp.GetFields():
            if f.GetName() == 'Description':
                f.SetText(desc)
            elif f.GetName() == 'Datasheet':
                f.SetText('~')
        fp.Reference().SetTextSize(V(0.8, 0.8))
        fp.Reference().SetTextThickness(MM(0.12))

    netobj = {}
    for name, nodes in nets.items():
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netobj[name] = ni
        for ref, pin in nodes:
            for pad in fps[ref].Pads():
                if pad.GetNumber() == pin:
                    pad.SetNet(ni)

    # ---------- outline ----------
    r = 2.0
    def line(x1, y1, x2, y2):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); board.Add(s)
    def arc(cx, cy, sx, sy, ang):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(V(cx, cy)); s.SetStart(V(sx, sy)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T), True)
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); board.Add(s)
    x0, y0, x1, y1 = bx, by, bx + bw, by + bh
    line(x0 + r, y0, x1 - r, y0); line(x1, y0 + r, x1, y1 - r); line(x1 - r, y1, x0 + r, y1); line(x0, y1 - r, x0, y0 + r)
    arc(x1 - r, y0 + r, x1 - r, y0, 90); arc(x1 - r, y1 - r, x1, y1 - r, 90)
    arc(x0 + r, y1 - r, x0 + r, y1, 90); arc(x0 + r, y0 + r, x0, y0 + r, 90)

    # ---------- router grid ----------
    NX, NY = int(bw / PITCH) + 1, int(bh / PITCH) + 1
    FREE, BLK = -1, -2
    netid = {n: i for i, n in enumerate(nets)}
    tg = [[FREE] * (NX * NY) for _ in range(2)]   # track-centre grid per layer
    vg = [FREE] * (NX * NY)                          # via-centre grid (both layers)

    def cxy(ix, iy):
        return bx + ix * PITCH, by + iy * PITCH

    def mark(grid, shape, nid, infl):
        kind = shape[0]
        if kind == "rect":
            _, cx, cy, hw, hh = shape
            ext = (cx - hw - infl, cy - hh - infl, cx + hw + infl, cy + hh + infl)
        elif kind == "circ":
            _, cx, cy, rr = shape
            ext = (cx - rr - infl, cy - rr - infl, cx + rr + infl, cy + rr + infl)
        else:
            _, ax, ay, ex, ey, hw = shape
            ext = (min(ax, ex) - hw - infl, min(ay, ey) - hw - infl, max(ax, ex) + hw + infl, max(ay, ey) + hw + infl)
        i0, j0 = max(0, int((ext[0] - bx) / PITCH)), max(0, int((ext[1] - by) / PITCH))
        i1, j1 = min(NX - 1, int((ext[2] - bx) / PITCH) + 1), min(NY - 1, int((ext[3] - by) / PITCH) + 1)
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                px, py = cxy(i, j)
                if kind == "rect":
                    d = math.hypot(max(abs(px - cx) - hw, 0), max(abs(py - cy) - hh, 0))
                elif kind == "circ":
                    d = max(math.hypot(px - cx, py - cy) - rr, 0)
                else:
                    vx, vy = ex - ax, ey - ay
                    L = vx * vx + vy * vy
                    t = 0 if L == 0 else max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / L))
                    d = max(math.hypot(px - ax - t * vx, py - ay - t * vy) - hw, 0)
                if d < infl - 1e-6:
                    k = j * NX + i
                    o = grid[k]
                    if o == FREE:
                        grid[k] = nid
                    elif o != nid:
                        grid[k] = BLK

    pads = []  # (net, shape, ref, num)
    for ref, fp in fps.items():
        for pad in fp.Pads():
            p = pad.GetPosition(); sz = pad.GetSize(pcbnew.F_Cu)
            cx, cy, w, h = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y)
            shp = ("circ", cx, cy, w / 2) if pad.GetShape(pcbnew.F_Cu) == pcbnew.PAD_SHAPE_CIRCLE else ("rect", cx, cy, w / 2, h / 2)
            nn = pad.GetNetname()
            nid = netid.get(nn, BLK) if nn else BLK
            pads.append((nn, shp, ref, pad.GetNumber()))
            for L in (0, 1):
                mark(tg[L], shp, nid, TW / 2 + CL)
            mark(vg, shp, nid, VIA_D / 2 + CL)
    # board edge keep-out
    for j in range(NY):
        for i in range(NX):
            px, py = cxy(i, j)
            d = min(px - x0, x1 - px, py - y0, y1 - py)
            k = j * NX + i
            if py > LOGO_Y0 - 0.6:
                d = -1  # keep routing out of the logo strip
            if d < EDGE_CL + TW / 2 + 0.05:
                tg[0][k] = tg[1][k] = BLK
            if d < EDGE_CL + VIA_D / 2 + 0.05:
                vg[k] = BLK

    def inside(shp, px, py):
        if shp[0] == "circ":
            return math.hypot(px - shp[1], py - shp[2]) <= shp[3] - 0.05
        return abs(px - shp[1]) <= shp[3] - 0.05 and abs(py - shp[2]) <= shp[4] - 0.05

    def pad_cells(shp):
        out = []
        for j in range(NY):
            for i in range(NX):
                if inside(shp, *cxy(i, j)):
                    out += [(0, i, j), (1, i, j)]
        return out

    DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]

    def route(nid, sources, targets):
        tset = set(targets)
        dist, prev, pq = {}, {}, []
        for s in sources:
            st = s + (8,)
            dist[st] = 0
            heapq.heappush(pq, (0, st))
        while pq:
            d, st = heapq.heappop(pq)
            if dist.get(st, 1e18) < d:
                continue
            L, i, j, dr = st
            if (L, i, j) in tset:
                path = [st]
                while path[-1] in prev:
                    path.append(prev[path[-1]])
                return [(p[0], p[1], p[2]) for p in reversed(path)]
            k = j * NX + i
            for nd, (di, dj) in enumerate(DIRS):
                ni_, nj = i + di, j + dj
                if not (0 <= ni_ < NX and 0 <= nj < NY):
                    continue
                o = tg[L][nj * NX + ni_]
                if o != FREE and o != nid:
                    continue
                if di and dj:  # no corner cutting
                    o1, o2 = tg[L][j * NX + ni_], tg[L][nj * NX + i]
                    if (o1 != FREE and o1 != nid) or (o2 != FREE and o2 != nid):
                        continue
                c = 1.414 if di and dj else 1.0
                if dr != 8 and dr != nd:
                    turn = min((nd - dr) % 8, (dr - nd) % 8)
                    c += {1: 0.6, 2: 3.0, 3: 50, 4: 50}[turn]
                if L == 1:
                    c *= 1.15  # mild preference for top layer
                ns = (L, ni_, nj, nd)
                nd_ = d + c
                if nd_ < dist.get(ns, 1e18):
                    dist[ns] = nd_; prev[ns] = st; heapq.heappush(pq, (nd_, ns))
            # via
            ov = vg[k]
            if ov == FREE or ov == nid:
                o2 = tg[1 - L][k]
                if o2 == FREE or o2 == nid:
                    ns = (1 - L, i, j, 8)
                    nd_ = d + 25
                    if nd_ < dist.get(ns, 1e18):
                        dist[ns] = nd_; prev[ns] = st; heapq.heappush(pq, (nd_, ns))
        return None

    layers = [pcbnew.F_Cu, pcbnew.B_Cu]
    results = {}

    def commit(nid, netname, path, start_pad, end_shape):
        pts = [cxy(i, j) for (_l, i, j) in path]
        segs, vias = [], []
        # pad-centre stubs
        if start_pad:
            segs.append((path[0][0], (start_pad[1], start_pad[2]), pts[0]))
        if end_shape:
            segs.append((path[-1][0], pts[-1], (end_shape[1], end_shape[2])))
        run = [0]
        for n in range(1, len(path)):
            if path[n][0] != path[n - 1][0]:
                vias.append(pts[n])
                run = [n]
                continue
            run.append(n)
        # build straight runs
        cur = 0
        while cur < len(path) - 1:
            if path[cur + 1][0] != path[cur][0]:
                cur += 1
                continue
            L = path[cur][0]
            dx, dy = path[cur + 1][1] - path[cur][1], path[cur + 1][2] - path[cur][2]
            e = cur + 1
            while e + 1 < len(path) and path[e + 1][0] == L and \
                    (path[e + 1][1] - path[e][1], path[e + 1][2] - path[e][2]) == (dx, dy):
                e += 1
            segs.append((L, pts[cur], pts[e]))
            cur = e
        for L, a, b in segs:
            if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
                continue
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(V(*a)); t.SetEnd(V(*b)); t.SetWidth(MM(TW)); t.SetLayer(layers[L]); t.SetNet(netobj[netname])
            board.Add(t)
            mark(tg[L], ("seg", a[0], a[1], b[0], b[1], TW / 2), nid, TW / 2 + CL)
            mark(vg, ("seg", a[0], a[1], b[0], b[1], TW / 2), nid, VIA_D / 2 + CL)
        for (x, y) in vias:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(V(x, y)); v.SetDrill(MM(VIA_DRILL)); v.SetWidth(MM(VIA_D))
            v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(netobj[netname])
            board.Add(v)
            for L in (0, 1):
                mark(tg[L], ("circ", x, y, VIA_D / 2), nid, TW / 2 + CL)
            mark(vg, ("circ", x, y, VIA_D / 2), nid, VIA_D / 2 + CL)

    order = sorted(nets, key=lambda n: (n == "GND", n == "VCC", len(nets[n])))
    failed = []
    for name in order:
        nid = netid[name]
        npads = [p for p in pads if p[0] == name]
        if len(npads) < 2:
            continue
        # Prim order
        done = [npads[0]]; rest = npads[1:]
        tree = set(pad_cells(npads[0][1]))
        while rest:
            best = min(((math.hypot(a[1][1] - b[1][1], a[1][2] - b[1][2]), b) for a in done for b in rest), key=lambda t: t[0])[1]
            rest.remove(best)
            src = pad_cells(best[1])
            path = route(nid, src, tree)
            if not path:
                failed.append(f"{name}: {best[2]}.{best[3]}")
                done.append(best)
                continue
            end = path[-1]
            end_shape = None
            for p in done:
                if inside(p[1], *cxy(end[1], end[2])):
                    end_shape = p[1]
            commit(nid, name, path, best[1], end_shape)
            tree |= set(src) | set(path)
            for (L, i, j) in path:
                tree.add((1 - L, i, j)) if (1 - L, i, j) in tree else None
            done.append(best)
        print(f"routed {name}")

    add_logo(board, LOGO_Y0)

    # ---------- GND pours on both layers ----------
    for L in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(L); z.SetNet(netobj["GND"])
        z.SetLocalClearance(MM(0.3)); z.SetMinThickness(MM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.4)); z.SetThermalReliefSpokeWidth(MM(0.5))
        ol = z.Outline(); ol.NewOutline()
        ins, ch = 0.6, 2.0
        for (px, py) in ((x0 + ins + ch, y0 + ins), (x1 - ins - ch, y0 + ins), (x1 - ins, y0 + ins + ch), (x1 - ins, y1 - ins - ch),
                         (x1 - ins - ch, y1 - ins), (x0 + ins + ch, y1 - ins), (x0 + ins, y1 - ins - ch), (x0 + ins, y0 + ins + ch)):
            ol.Append(MM(px), MM(py))
        board.Add(z)
    for pad in fps["J1"].Pads():
        if pad.GetNumber() == "3":
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())

    # ---------- silkscreen ----------
    def text(s, x, y, size=1.0, layer=pcbnew.F_SilkS, bold=False):
        t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(V(x, y)); t.SetLayer(layer)
        t.SetTextSize(V(size, size)); t.SetTextThickness(MM(size * (0.2 if bold else 0.15)))
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        board.Add(t)
    fps["R1"].Reference().SetPosition(V(106.81, 111.0))
    fps["D1"].Reference().SetPosition(V(104.77, 108.0))
    fps["Q1"].Reference().SetPosition(V(110.77, 108.0))
    fps["C2"].Reference().SetPosition(V(137.6, 108.0))
    for lab, yy in (("+", 0), ("S", 2.54), ("-", 5.08)):
        text(lab, 148.4, 107.0 + yy, 0.9)
    text("Heart pulse sensor v1.0", 121.5, 113.4, 0.8, pcbnew.B_SilkS)
    text("Designed by SULTAN", 125.0, 129.6, 1.6, pcbnew.B_SilkS, bold=True)
    text("IR PPG  |  VCC 3.3-5V  |  SIG -> A0  |  2026", 125.0, 132.6, 0.9, pcbnew.B_SilkS)
    fps["C4"].Reference().SetPosition(V(143.75, 104.0))
    # dashed frame around the finger area
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart(V(101.0, 101.3)); s.SetEnd(V(114.5, 106.8)); s.SetLayer(pcbnew.F_SilkS); s.SetWidth(MM(0.15))
    board.Add(s)

    pcbnew.SaveBoard(pcb_path, board)
    patch_stackup(pcb_path)
    print("FAILED:", failed if failed else "none")


if __name__ == "__main__":
    main()
