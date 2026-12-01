"""SULTAN logo + board colours for the heart sensor PCB.

Logo (bottom strip of the front side):
  * a heart in exposed gold copper (ENIG) with a heartbeat (ECG) line cut through it,
  * the ECG line continues left/right in white silkscreen,
  * "SULTAN" in Arial Black, exposed gold copper,
  * a small white subtitle underneath.
Board look: matte black solder mask, white silkscreen, ENIG (gold) finish.
"""
import math
import pcbnew

MM = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))


def _heart(cx, cy, width):
    pts = []
    for k in range(240):
        t = 2 * math.pi * k / 240
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((x, y))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    s = width / (max(xs) - min(xs))
    my = (max(ys) + min(ys)) / 2
    ps = pcbnew.SHAPE_POLY_SET()
    ps.NewOutline()
    for x, y in pts:
        ps.Append(MM(cx + x * s), MM(cy + (y - my) * s))
    return ps


def _stroke(board, pts, width):
    """Polygon of a thick polyline (round ends)."""
    out = pcbnew.SHAPE_POLY_SET()
    for a, b in zip(pts, pts[1:]):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetStart(V(*a)); seg.SetEnd(V(*b)); seg.SetWidth(MM(width)); seg.SetLayer(pcbnew.F_Cu)
        seg.TransformShapeToPolygon(out, pcbnew.F_Cu, 0, MM(0.005), pcbnew.ERROR_INSIDE)
    out.Simplify()
    return out


def _poly_shapes(board, ps, layers):
    ps.Fracture()
    for i in range(ps.OutlineCount()):
        one = pcbnew.SHAPE_POLY_SET()
        one.AddOutline(ps.Outline(i))
        for L in layers:
            sh = pcbnew.PCB_SHAPE(board)
            sh.SetShape(pcbnew.SHAPE_T_POLY)
            sh.SetPolyShape(one)
            sh.SetFilled(True)
            sh.SetWidth(0)
            sh.SetLayer(L)
            board.Add(sh)


def add_logo(board, y0):
    cy = y0 + 4.9                     # vertical centre of the strip
    hx = 107.6                        # heart centre x
    gold = (pcbnew.F_Cu, pcbnew.F_Mask)

    # --- heart with ECG knock-out ---------------------------------------
    heart = _heart(hx, cy, 9.0)
    ecg = [(-5.4, 0.6), (-2.9, 0.6), (-2.1, -0.6), (-1.2, 2.4), (0.0, -3.1),
           (1.1, 1.6), (1.8, 0.6), (6.6, 0.6)]
    ecg = [(hx + x, cy + y) for x, y in ecg]
    cut = _stroke(board, ecg, 0.7)
    heart.BooleanSubtract(cut)
    _poly_shapes(board, heart, gold)

    # ECG continues outside the heart in white silkscreen
    full = _heart(hx, cy, 9.0)
    def outside(p):
        return not full.Contains(pcbnew.VECTOR2I(MM(p[0]), MM(p[1])))
    for xa, xb in ((ecg[0][0], hx), (hx, ecg[-1][0])):
        y = ecg[0][1]
        # walk inwards until we hit the heart (+ small gap)
        step = 0.05 if xa < hx else -0.05
        start = xa if xa < hx else xb
        x = start
        while outside((x + step * 0, y)) and abs(x - hx) > 0.5:
            x += step if xa < hx else step
        end = x - (0.45 if xa < hx else -0.45)
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(start, y)); s.SetEnd(V(end, y)); s.SetWidth(MM(0.3)); s.SetLayer(pcbnew.F_SilkS)
        board.Add(s)
    # small pulse dots at the line ends
    for x in (ecg[0][0] - 0.6, ecg[-1][0] + 0.6):
        c = pcbnew.PCB_SHAPE(board); c.SetShape(pcbnew.SHAPE_T_CIRCLE)
        c.SetCenter(V(x, ecg[0][1])); c.SetEnd(V(x + 0.3, ecg[0][1]))
        c.SetFilled(True); c.SetWidth(0); c.SetLayer(pcbnew.F_SilkS); board.Add(c)

    # --- SULTAN wordmark (gold) ------------------------------------------
    for L in gold:
        t = pcbnew.PCB_TEXT(board)
        t.SetText("SULTAN")
        t.SetUnresolvedFontName("Arial Black")
        t.ResolveFont(None)
        t.SetTextSize(V(5.2, 5.2))
        t.SetPosition(V(132.2, cy - 0.7))
        t.SetLayer(L)
        board.Add(t)

    # subtitle (white)
    t = pcbnew.PCB_TEXT(board)
    t.SetText("HEART  PULSE  SENSOR   v1.0")
    t.SetTextSize(V(0.85, 0.85)); t.SetTextThickness(MM(0.15))
    t.SetPosition(V(132.2, cy + 3.3)); t.SetLayer(pcbnew.F_SilkS)
    board.Add(t)

    # thin white divider between circuit area and logo strip
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(V(103.0, y0 - 0.2)); s.SetEnd(V(147.0, y0 - 0.2)); s.SetWidth(MM(0.15)); s.SetLayer(pcbnew.F_SilkS)
    board.Add(s)

    # keep the GND pour on F.Cu out of the logo strip
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetLayer(pcbnew.F_Cu)
    for name in ("SetDoNotAllowZoneFills", "SetDoNotAllowCopperPour"):
        if hasattr(z, name):
            getattr(z, name)(True)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ol = z.Outline(); ol.NewOutline()
    for px, py in ((100, y0), (150, y0), (150, 136.5), (100, 136.5)):
        ol.Append(MM(px), MM(py))
    board.Add(z)


STACKUP = """	(setup
		(stackup
			(layer "F.SilkS" (type "Top Silk Screen") (color "White"))
			(layer "F.Paste" (type "Top Solder Paste"))
			(layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))
			(layer "F.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 1" (type "core") (color "FR4 natural") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
			(layer "B.Cu" (type "copper") (thickness 0.035))
			(layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01))
			(layer "B.Paste" (type "Bottom Solder Paste"))
			(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
			(copper_finish "ENIG")
			(dielectric_constraints no)
		)"""


def patch_stackup(path):
    t = open(path, encoding="utf-8").read()
    if "(stackup" not in t:
        t = t.replace("\t(setup", STACKUP, 1)
        open(path, "w", encoding="utf-8", newline="\n").write(t)
