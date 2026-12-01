"""3D-printable two-part case for the heart pulse sensor PCB (CadQuery).

Coordinates match KiCad's STEP export of the board: X = KiCad X, Y = -KiCad Y,
board bottom at Z = 0, so the PCB model drops straight into the case.

  * base  - tray with a ledge the board rests on (3 mm room for solder joints)
            and "Designed by SULTAN" engraved underneath
  * lid   - snaps over the base; its skirt clamps the board edge
            - two 3.3 mm holes: solder D1/Q1 on long legs so their tops sit
              flush in the finger dip (the wall between them blocks stray light)
            - slot for the 3-pin header (Dupont jumpers plug in from the top)
            - window that shows the gold SULTAN logo
Run:  python gen_case.py  -> case_base.step/.stl, case_lid.step/.stl, case_assembly.step
"""
import os
import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------- board (from the KiCad design) ----------------
BX0, BX1 = 100.0, 150.0          # board X range
BY0, BY1 = -136.0, -100.0        # board Y range (STEP Y = -KiCad Y)
BT = 1.6                         # board thickness
BCX, BCY = (BX0 + BX1) / 2, (BY0 + BY1) / 2
BW, BH = BX1 - BX0, BY1 - BY0

D1 = (104.77, -104.0)            # IR LED body centre
Q1 = (110.77, -104.0)            # phototransistor body centre
J1 = (146.0, -109.54)            # header centre (3 pins, 2.54 mm)
LOGO = (101.6, -134.9, 148.4, -126.6)   # window over the logo strip (x0, y0, x1, y1)

# ---------------- case parameters ----------------
CLR = 0.4          # gap board <-> wall
WALL = 2.0
FLOOR = 2.0
UNDER = 3.0        # space under the board for leads
LEDGE = 1.2        # ledge width the board sits on
BASE_TOP = 6.0     # base wall height above board bottom
TALL = 13.2        # tallest part above board top (measured, + margin)
TOP = 2.0          # lid top thickness
SKIRT_T = 1.2      # lid skirt thickness
FIT = 0.25         # skirt to wall clearance
R_OUT = 3.0        # outer corner radius

IW, IH = BW + 2 * CLR, BH + 2 * CLR                 # inner cavity
OW, OH = IW + 2 * WALL, IH + 2 * WALL               # outer footprint
Z_FLOOR = -UNDER - FLOOR
LID_UNDER = BT + TALL                               # underside of lid top
LID_TOP = LID_UNDER + TOP


def rbox(w, h, z0, z1, r):
    return (cq.Workplane("XY").workplane(offset=z0).center(BCX, BCY)
            .rect(w, h).extrude(z1 - z0).edges("|Z").fillet(r))


def build_base():
    base = rbox(OW, OH, Z_FLOOR, BASE_TOP, R_OUT)
    # cavity above the ledge (board pocket + wall)
    base = base.cut(rbox(IW, IH, 0.0, BASE_TOP + 1, R_OUT - WALL + 0.2))
    # deeper cavity under the board, inside the ledge
    base = base.cut(rbox(IW - 2 * LEDGE, IH - 2 * LEDGE, -UNDER, 0.01, 1.0))
    # engraving underneath (mirrored so it reads correctly from below)
    txt = (cq.Workplane("XY").workplane(offset=Z_FLOOR).center(BCX, BCY)
           .text("Designed by SULTAN", 4.2, 0.6, kind="bold", halign="center", valign="center")
           .mirror("YZ", basePointVector=(BCX, 0, 0)))
    base = base.cut(txt)
    sub = (cq.Workplane("XY").workplane(offset=Z_FLOOR).center(BCX, BCY - 6.5)
           .text("HEART PULSE SENSOR v1.0", 2.4, 0.5, halign="center", valign="center")
           .mirror("YZ", basePointVector=(BCX, 0, 0)))
    return base.cut(sub)


def build_lid():
    lid = rbox(OW, OH, BASE_TOP, LID_TOP, R_OUT)
    lid = lid.cut(rbox(IW, IH, BASE_TOP - 0.01, LID_UNDER, R_OUT - WALL + 0.2))
    # skirt that slides inside the base walls and clamps the board edge
    so_w, so_h = IW - 2 * FIT, IH - 2 * FIT
    skirt = rbox(so_w, so_h, BT + 0.1, BASE_TOP + 0.01, 1.0)
    skirt = skirt.cut(rbox(so_w - 2 * SKIRT_T, so_h - 2 * SKIRT_T, BT, BASE_TOP + 1, 0.5))
    # clear the skirt where the base has finger notches (keeps it tidy)
    lid = lid.union(skirt)
    # small inner ribs so the lid edge has a crisp outer chamfer
    lid = lid.faces(">Z").edges().chamfer(0.6)

    # finger dip + sensor holes
    mid = ((D1[0] + Q1[0]) / 2, D1[1])
    dip = (cq.Workplane("XY").workplane(offset=LID_TOP - 1.0).center(*mid)
           .slot2D(15.0, 9.0).extrude(2))
    lid = lid.cut(dip)
    for p in (D1, Q1):
        lid = lid.cut(cq.Workplane("XY").workplane(offset=LID_UNDER - 1).center(*p)
                      .circle(1.65).extrude(TOP + 2))
    # header slot
    lid = lid.cut(cq.Workplane("XY").workplane(offset=LID_UNDER - 1).center(*J1)
                  .rect(3.8, 8.8).extrude(TOP + 2))
    # logo window (chamfered so it looks clean)
    x0, y0, x1, y1 = LOGO
    win = (cq.Workplane("XY").workplane(offset=LID_UNDER - 1).center((x0 + x1) / 2, (y0 + y1) / 2)
           .rect(x1 - x0, y1 - y0).extrude(TOP + 2).edges("|Z").fillet(1.5))
    lid = lid.cut(win)
    # labels on top
    lab = (cq.Workplane("XY").workplane(offset=LID_TOP - 0.4).center(J1[0] - 3.6, J1[1])
           .text("+ S -", 2.2, 1.0, kind="bold", halign="center", valign="center")
           .rotate((J1[0] - 3.6, J1[1], 0), (J1[0] - 3.6, J1[1], 1), -90))
    lid = lid.cut(lab)
    lab2 = (cq.Workplane("XY").workplane(offset=LID_TOP - 0.4).center(mid[0], mid[1] - 7.2)
            .text("PLACE FINGER", 2.0, 1.0, kind="bold", halign="center", valign="center"))
    return lid.cut(lab2)


def main():
    base, lid = build_base(), build_lid()
    for name, part in (("case_base", base), ("case_lid", lid)):
        cq.exporters.export(part, os.path.join(HERE, name + ".step"))
        cq.exporters.export(part, os.path.join(HERE, name + ".stl"), tolerance=0.02, angularTolerance=0.1)
    # print-ready lid: flipped so the flat top lies on the bed
    flipped = lid.rotate((BCX, BCY, 0), (BCX + 1, BCY, 0), 180)
    cq.exporters.export(flipped, os.path.join(HERE, "case_lid_print_orientation.stl"), tolerance=0.02, angularTolerance=0.1)
    asm = cq.Assembly()
    asm.add(base, name="base", color=cq.Color(0.12, 0.12, 0.13))
    asm.add(lid, name="lid", color=cq.Color(0.85, 0.65, 0.13, 0.6))
    pcb = os.path.join(HERE, "heart_sensor_pcb.step")
    if os.path.exists(pcb):
        asm.add(cq.importers.importStep(pcb), name="pcb")
    asm.save(os.path.join(HERE, "case_assembly.step"))
    bb = base.val().BoundingBox(); lb = lid.val().BoundingBox()
    print(f"case outside: {OW:.1f} x {OH:.1f} x {LID_TOP - Z_FLOOR:.1f} mm")
    print(f"base z {bb.zmin:.1f}..{bb.zmax:.1f}, lid z {lb.zmin:.1f}..{lb.zmax:.1f}")


if __name__ == "__main__":
    main()
