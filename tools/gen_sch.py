"""Generate heart_sensor.kicad_sch from design.py (pure Python, no KiCad API needed)."""
import copy, json, math, os, re, sys, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from design import PARTS, U1_UNITS

OUT = os.path.join(HERE, "..")
SYMDIR = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"


class Sym(str):
    pass


def tokenize(t):
    for m in re.finditer(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+', t):
        s = m.group(0)
        if s[0] == '"':
            yield s[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        elif s in "()":
            yield Sym(s)
        else:
            yield Sym(s)


def parse(text):
    stack, cur = [], []
    for tok in tokenize(text):
        if isinstance(tok, Sym) and tok == "(":
            stack.append(cur)
            cur = []
        elif isinstance(tok, Sym) and tok == ")":
            done = cur
            cur = stack.pop()
            cur.append(done)
        else:
            cur.append(tok)
    return cur[0]


def dump(n, ind=1):
    if not isinstance(n, list):
        if isinstance(n, Sym):
            return str(n)
        return '"' + n.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if any(isinstance(c, list) for c in n):
        out = "(" + " ".join(dump(c) for c in n if not isinstance(c, list))
        for c in n:
            if isinstance(c, list):
                out += "\n" + "\t" * ind + dump(c, ind + 1)
        return out + "\n" + "\t" * (ind - 1) + ")"
    return "(" + " ".join(dump(c) for c in n) + ")"


_libs = {}


def lib(name):
    if name not in _libs:
        with open(os.path.join(SYMDIR, name + ".kicad_sym"), encoding="utf-8") as f:
            _libs[name] = parse(f.read())
    return _libs[name]


def find_sym(libname, name):
    for c in lib(libname):
        if isinstance(c, list) and c[0] == "symbol" and c[1] == name:
            return c
    raise KeyError(name)


def flat_sym(libname, name):
    node = copy.deepcopy(find_sym(libname, name))
    ext = [c for c in node if isinstance(c, list) and c[0] == "extends"]
    if not ext:
        return node
    parent = ext[0][1]
    base = flat_sym(libname, parent)
    base[1] = name
    props = [c for c in node if isinstance(c, list) and c[0] == "property"]
    out, inserted = [], False
    for c in base:
        if isinstance(c, list) and c[0] == "property":
            if not inserted:
                out.extend(props)
                inserted = True
            continue
        if isinstance(c, list) and c[0] == "symbol":
            c[1] = name + c[1][len(parent):]
        out.append(c)
    return out


def pins_of(symnode):
    """{unit: [(number, x, y, angle)]} in library coords (y up). unit 0 = common."""
    res = {}
    for sub in symnode:
        if isinstance(sub, list) and sub[0] == "symbol":
            unit = int(sub[1].rsplit("_", 2)[-2])
            for p in sub:
                if isinstance(p, list) and p[0] == "pin":
                    at = [c for c in p if isinstance(c, list) and c[0] == "at"][0]
                    num = [c for c in p if isinstance(c, list) and c[0] == "number"][0][1]
                    res.setdefault(unit, []).append((num, float(at[1]), float(at[2]), float(at[3])))
    return res


def U():
    return str(uuid.uuid4())


def R(v):
    return round(v, 4)


def main():
    root = U()
    libsyms = {}
    body = []

    def libsym(lib_id):
        if lib_id not in libsyms:
            ln, sn = lib_id.split(":")
            s = flat_sym(ln, sn)
            s[1] = lib_id
            libsyms[lib_id] = s
        return libsyms[lib_id]

    def prop(name, val, x, y, hide=False, justify=None, ang=0):
        eff = '(effects (font (size 1.27 1.27))' + (f' (justify {justify})' if justify else '') + (' (hide yes)' if hide else '') + ')'
        return f'\t\t(property "{name}" "{val}" (at {R(x)} {R(y)} {ang}) {eff})\n'

    placed = {}  # ref -> [(lib_id, x, y, rot, unit)]

    def place(lib_id, ref, value, fp, x, y, rot=0, unit=1, desc="", text="r", virtual=False):
        s = libsym(lib_id)
        u = U()
        if text == "a":
            rp, vp, j = (x, y - 3.3), (x, y + 3.3), None
        elif text == "aa":
            rp, vp, j = (x, y - 6.35), (x, y - 3.81), None
        elif text == "q":
            rp, vp, j = (x + 6.35, y - 1.27), (x + 6.35, y + 1.27), "left"
        elif text == "o":
            rp, vp, j = (x - 2.54, y - 6.35), (x - 2.54, y + 6.35), "left"
        elif text == "pv":   # VCC power symbol: value above
            rp, vp, j = (x, y), (x, y - 3.81), None
        elif text == "pg":   # GND power symbol: value below
            rp, vp, j = (x, y), (x, y + 3.81), None
        elif text == "pf":   # PWR_FLAG
            rp, vp, j = (x, y), (x, y - 4.45), None
        else:
            rp, vp, j = (x + 3.81, y - 1.27), (x + 3.81, y + 1.27), "left"
        txt = f'\t(symbol (lib_id "{lib_id}") (at {R(x)} {R(y)} {rot}) (unit {unit})\n'
        yn = "no" if virtual else "yes"
        txt += f'\t\t(exclude_from_sim no) (in_bom {yn}) (on_board {yn}) (dnp no)\n'
        txt += f'\t\t(uuid "{u}")\n'
        fa = 90 if rot in (90, 270) else 0
        txt += prop("Reference", ref, *rp, hide=virtual, justify=j, ang=fa)
        txt += prop("Value", value, *vp, justify=j, ang=fa)
        txt += prop("Footprint", fp, x, y, hide=True)
        txt += prop("Datasheet", "~", x, y, hide=True)
        txt += prop("Description", desc, x, y, hide=True)
        for un, pl in pins_of(s).items():
            for (num, *_r) in pl:
                txt += f'\t\t(pin "{num}" (uuid "{U()}"))\n'
        txt += f'\t\t(instances (project "heart_sensor" (path "/{root}" (reference "{ref}") (unit {unit}))))\n\t)\n'
        body.append(txt)
        placed.setdefault(ref, []).append((lib_id, x, y, rot, unit))
        return u

    pwr_n = [0]

    def power(kind, x, y):
        pwr_n[0] += 1
        place(f"power:{kind}", f"#PWR0{pwr_n[0]:02d}", kind, "", x, y, virtual=True,
              text="pv" if kind == "VCC" else "pg")

    def wire(x1, y1, x2, y2):
        body.append(f'\t(wire (pts (xy {R(x1)} {R(y1)}) (xy {R(x2)} {R(y2)})) (stroke (width 0) (type default)) (uuid "{U()}"))\n')

    labelpts = set()

    def label(name, x, y, d):
        ang, just = {(-1, 0): (180, "right bottom"), (1, 0): (0, "left bottom"),
                     (0, -1): (90, "left bottom"), (0, 1): (270, "right bottom")}[d]
        body.append(f'\t(label "{name}" (at {R(x)} {R(y)} {ang}) (effects (font (size 1.27 1.27)) (justify {just})) (uuid "{U()}"))\n')
        labelpts.add((round(x, 2), round(y, 2)))

    def xf(x, y, rot, px, py):
        c, s_ = round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))
        qx, qy = px * c - py * s_, px * s_ + py * c
        return (round(x + qx, 2), round(y - qy, 2))

    def allpins():
        for ref, lst in placed.items():
            for lib_id, x, y, rot, unit in lst:
                ap = pins_of(libsym(lib_id))
                for n, px, py, a in ap.get(unit, []) + ap.get(0, []):
                    yield ref, n, xf(x, y, rot, px, py)

    def P(ref, num):
        for r, n, p in allpins():
            if r == ref and n == num:
                return p
        raise KeyError(ref + "." + num)

    # ---------------- placement ----------------
    LAYOUT = {  # ref: (x, y, rot, text)
        "D1": (30.48, 86.36, 0, "aa"), "R1": (38.1, 73.66, 0, "r"), "Q1": (50.8, 76.2, 0, "q"),
        "R2": (53.34, 101.6, 0, "r"), "C1": (63.5, 88.9, 90, "a"), "R3": (73.66, 74.93, 0, "r"),
        "R4": (73.66, 104.14, 0, "r"), "C6": (86.36, 104.14, 0, "r"),
        "R6": (106.68, 101.6, 90, "a"), "C3": (106.68, 111.76, 90, "a"), "R5": (106.68, 121.92, 90, "a"),
        "C2": (116.84, 125.73, 0, "r"), "R7": (134.62, 91.44, 90, "a"), "J1": (157.48, 91.44, 0, "r"),
        "C4": (191.77, 91.44, 0, "r"), "C5": (204.47, 91.44, 0, "r"),
    }
    U1L = {1: (111.76, 91.44), 2: (111.76, 63.5), 3: (175.26, 91.44)}
    VR, GR = 50.8, 134.62   # VCC rail y, GND rail y

    uuids = {}
    for ref, (x, y, rot, t) in LAYOUT.items():
        lib_id, val, fp, nets, _p, _pcb, desc = PARTS[ref]
        uuids[ref] = place(lib_id, ref, val, fp, x, y, rot=rot, desc=desc, text=t)
    for unit, (x, y) in U1L.items():
        lib_id, val, fp, nets, _p, _pcb, desc = PARTS["U1"]
        uid = place(lib_id, "U1", val, fp, x, y, unit=unit, desc=desc, text="o" if unit < 3 else "r")
        uuids.setdefault("U1", uid)

    # ---------------- wiring ----------------
    segs = []

    def W(*pts):
        for a, b in zip(pts, pts[1:]):
            segs.append((tuple(round(v, 2) for v in a), tuple(round(v, 2) for v in b)))

    def toV(p): W(p, (p[0], VR))
    def toG(p): W(p, (p[0], GR))

    W((20.32, VR), (204.47, VR)); W((20.32, GR), (204.47, GR))
    # IR LED branch
    k = P("D1", "1"); W(k, (24.13, k[1])); toG((24.13, k[1]))
    a = P("D1", "2"); r1b = P("R1", "2"); W(a, (r1b[0], a[1]), r1b); toV(P("R1", "1"))
    # phototransistor
    toV(P("Q1", "1")); e = P("Q1", "2"); W(e, P("R2", "1")); toG(P("R2", "2"))
    raw = (e[0], 88.9); W(raw, P("C1", "1"))
    # bias network
    bias = (73.66, 88.9); W(P("C1", "2"), bias)
    toV(P("R3", "1")); W(P("R3", "2"), bias, P("R4", "1")); toG(P("R4", "2"))
    W((P("C6", "1")[0], 88.9), P("C6", "1")); toG(P("C6", "2"))
    W(bias, P("U1", "3"))
    # gain / filter network
    m = P("U1", "2"); fx = 99.06
    W(m, (fx, m[1]), (fx, P("R5", "1")[1]), P("R5", "1"))
    W((fx, P("R6", "1")[1]), P("R6", "1")); W((fx, P("C3", "1")[1]), P("C3", "1"))
    W(P("R5", "2"), (P("C2", "1")[0], P("R5", "2")[1]), P("C2", "1")); toG(P("C2", "2"))
    o = P("U1", "1"); ox = 124.46
    W(o, (ox, o[1]), (ox, P("C3", "2")[1]), P("C3", "2")); W((ox, P("R6", "2")[1]), P("R6", "2"))
    W((ox, o[1]), P("R7", "1")); W(P("R7", "2"), P("J1", "2"))
    j1 = P("J1", "1"); W(j1, (147.32, j1[1])); toV((147.32, j1[1]))
    j3 = P("J1", "3"); W(j3, (144.78, j3[1])); toG((144.78, j3[1]))
    # unused half as follower
    o2 = P("U1", "7"); m2 = P("U1", "6")
    W(o2, (o2[0] + 2.54, o2[1]), (o2[0] + 2.54, m2[1] + 5.08), (m2[0] - 2.54, m2[1] + 5.08), (m2[0] - 2.54, m2[1]), m2)
    p2 = P("U1", "5"); W(p2, (p2[0] - 5.08, p2[1])); label("BIAS", p2[0] - 5.08, p2[1], (-1, 0))
    # power unit + decoupling
    toV(P("U1", "8")); toG(P("U1", "4"))
    for c in ("C4", "C5"):
        toV(P(c, "1")); toG(P(c, "2"))
    # net names shown on the wires
    label("BIAS", 88.9, 88.9, (1, 0))
    label("RAW", 55.88, 88.9, (1, 0))
    label("OUT", 127.0, 91.44, (1, 0))
    label("SIG", 142.24, 91.44, (1, 0))
    label("FB", 99.06, 96.52, (0, -1))
    # power symbols & flags
    power("VCC", 20.32, VR); power("GND", 20.32, GR)
    place("power:PWR_FLAG", "#FLG01", "PWR_FLAG", "", 27.94, VR, virtual=True, text="pf")
    place("power:PWR_FLAG", "#FLG02", "PWR_FLAG", "", 27.94, GR, virtual=True, text="pf")

    # split wires at every connection point, then add junction dots
    pinpts = {p for _r, _n, p in allpins()}
    allpts = pinpts | labelpts
    for a_, b_ in segs:
        allpts.add(a_); allpts.add(b_)

    def on(p, a_, b_):
        if a_[0] == b_[0] == p[0]:
            return min(a_[1], b_[1]) < p[1] < max(a_[1], b_[1])
        if a_[1] == b_[1] == p[1]:
            return min(a_[0], b_[0]) < p[0] < max(a_[0], b_[0])
        return False

    final = set()
    for a_, b_ in set(segs):
        cut = sorted([p for p in allpts if on(p, a_, b_)] + [a_, b_],
                     key=lambda p: (p[0] - a_[0]) ** 2 + (p[1] - a_[1]) ** 2)
        final |= set(zip(cut, cut[1:]))
    deg = {}
    for a_, b_ in final:
        deg[a_] = deg.get(a_, 0) + 1; deg[b_] = deg.get(b_, 0) + 1
    for p in pinpts:
        if p in deg:
            deg[p] += 1
    for (x1, y1), (x2, y2) in sorted(final):
        wire(x1, y1, x2, y2)
    for p, d in sorted(deg.items()):
        if d >= 3:
            body.append(f'\t(junction (at {p[0]} {p[1]}) (diameter 0) (color 0 0 0 0) (uuid "{U()}"))\n')

    notes = [
        (20.32, 30.48, "HEART PULSE SENSOR  -  reflective infrared PPG with analog output", 2.0),
        (20.32, 36.83, "Supply 3.3-5 V.  SIG idles at VCC/2 and swings with each heartbeat (gain ~100, pass band ~0.3-7 Hz).", 1.27),
        (20.32, 40.64, "J1 to Arduino: 1 = VCC (5V or 3.3V), 2 = SIG (to A0), 3 = GND.  Rest a fingertip lightly on D1 + Q1.", 1.27),
        (20.32, 68.58, "IR LED", 1.5),
        (45.72, 68.58, "DETECTOR", 1.5),
        (66.04, 68.58, "BIAS = VCC/2", 1.5),
        (93.98, 81.28, "AMP x101 + LOW-PASS", 1.5),
        (93.98, 55.88, "UNUSED HALF (follower)", 1.5),
        (160.02, 68.58, "OP-AMP POWER + DECOUPLING", 1.5),
    ]
    for x, y, t, sz in notes:
        body.append(f'\t(text "{t}" (exclude_from_sim no) (at {x} {y} 0) (effects (font (size {sz} {sz})) (justify left bottom)) (uuid "{U()}"))\n')

    head = f'(kicad_sch\n\t(version 20250114)\n\t(generator "eeschema")\n\t(generator_version "9.0")\n\t(uuid "{root}")\n\t(paper "A4")\n'
    head += '\t(title_block (title "Heart Pulse Sensor") (date "2026-12-01") (rev "1.0") (comment 1 "Reflective IR PPG sensor with MCP6002 amplifier"))\n'
    head += "\t(lib_symbols\n"
    for s in libsyms.values():
        head += "\t\t" + dump(s, 3) + "\n"
    head += "\t)\n"
    tail = '\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)\n'
    with open(os.path.join(OUT, "heart_sensor.kicad_sch"), "w", encoding="utf-8", newline="\n") as f:
        f.write(head + "".join(body) + tail)
    with open(os.path.join(HERE, "uuids.json"), "w") as f:
        json.dump({"root": root, "parts": uuids}, f, indent=1)
    print("schematic written")


if __name__ == "__main__":
    main()
