<!-- boardrepo-badge:v1 -->
[![View on BoardRepo](https://boardrepo.com/badge/github.svg?v=2)](https://boardrepo.com/b/0e3e624a-7a18-4deb-a984-e3484c7e3bea?ref=github-readme)
<!-- /boardrepo-badge:v1 -->

# Heart Pulse Sensor (KiCad 10)

![3D render](out/pcb_3d.png)

| Front | Back |
|---|---|
| ![front](out/pcb_top.png) | ![back](out/pcb_bottom.png) |

Designed by **Sultan**. Schematic: [PDF](out/heart_sensor_schematic.pdf)

A reflective infrared pulse sensor (PPG) with an analog output for Arduino, ESP32 or Raspberry Pi Pico.
The board is 50 x 36 mm, two layers, with through-hole parts only, so it's easy to hand-solder.
The bottom strip carries the **SULTAN** logo in exposed gold.

## Ordering (to get the black and gold look)
Upload `out/heart_sensor_gerbers.zip` and choose:
- **PCB color / solder mask:** Black (or Matte Black)
- **Silkscreen:** White
- **Surface finish:** ENIG (gold). With HASL the logo comes out silver.
- **Thickness:** 1.6 mm, **Layers:** 2

## How it works
1. **D1** (IR LED) shines into your fingertip. **Q1** (IR phototransistor) measures the light that reflects back.
2. Each heartbeat pushes more blood into the finger, which changes the reflected light by a tiny amount (about 1%).
3. **C1** removes the large constant part of the signal. **R3/R4** center it at VCC/2.
4. **U1A** (MCP6002) amplifies the pulse about 100 times and filters out noise above about 7 Hz.
5. **SIG** sits around VCC/2 and moves up and down with each beat. Read it with `analogRead()`.

## Files
| File | What it is |
|---|---|
| `heart_sensor.kicad_pro` | Open this in KiCad |
| `out/heart_sensor_schematic.pdf` | Printable schematic |
| `out/heart_sensor_gerbers.zip` | **Upload this to JLCPCB / PCBWay / OSHPark** to order boards |
| `out/heart_sensor_bom.csv` | Parts list |
| `out/pcb_top.png`, `out/pcb_3d.png` | Renders |
| `tools/` | Python scripts that generated the design (run with KiCad's bundled Python: `gen_sch.py`, then `gen_pcb.py`) |

## Parts list
| Ref | Part |
|---|---|
| U1 | MCP6002-I/P (DIP-8), plus an 8-pin DIP socket |
| D1 | 3 mm IR LED, 940 nm |
| Q1 | 3 mm IR phototransistor, 940 nm (for example LTR-3208E or PT333-3C) |
| R1 | 220 Ω |
| R2 | 10 kΩ |
| R3, R4, R6 | 470 kΩ |
| R5 | 4.7 kΩ |
| R7 | 1 kΩ |
| C1 | 2.2 µF ceramic, 5 mm pitch (non-polarized) |
| C2 | 100 µF electrolytic, 5 mm diameter |
| C5 | 10 µF electrolytic, 5 mm diameter |
| C3 | 47 nF ceramic |
| C4, C6 | 100 nF ceramic |
| J1 | 1x3 pin header, 2.54 mm |

## Assembly tips
- **D1:** the square pad is the cathode (short leg, flat side).
- **Q1:** the square pad is the collector (to VCC) and the round pad is the emitter.
  Pinouts vary between phototransistors, so **check your part's datasheet**.
- **C2 and C5** are polarized. The `+` mark on the silkscreen is the long leg.
- Mount D1 and Q1 so they stand at the same height. Put a small piece of black heat-shrink or foam
  between them so the LED light can't shine directly into Q1.
- Press a fingertip **lightly** on top of D1 and Q1 and keep it still. Pressing hard stops the blood flow.

## Arduino test
```cpp
void setup() { Serial.begin(115200); }
void loop()  { Serial.println(analogRead(A0)); delay(10); }
```
Open **Tools → Serial Plotter** to see the heartbeat waveform.
J1 pins: `+` = 5 V (or 3.3 V), `S` = A0, `-` = GND.

> Hobby and educational project only. It is not a medical device.

## 3D-printed case (`case/`)
![case](case/case_closed.png)

A two-part case, 54.8 x 40.8 x 21.8 mm: a black base and a lid.
- `case_base.stl` and `case_lid_print_orientation.stl` are ready to slice. Print both flat side down with **no supports**. PLA or PETG, 0.2 mm layers, 3 walls.
- `case_base.step` and `case_lid.step` are editable solids for Onshape or Fusion (**Import** them).
  `case_assembly.step` contains the case with the PCB inside.
- The board rests on a ledge with 3 mm of room for solder joints underneath. The lid's skirt clamps it in place, so no screws are needed.
- **D1 and Q1:** solder them on long legs, so their tops sit flush in the finger dip on the lid (about 15 mm above the board).
  The lid material between the two holes blocks stray light.
- A slot over J1 lets Dupont jumpers plug straight in. A window shows the gold SULTAN logo.
- The case was generated with CadQuery: `python case/gen_case.py`.
