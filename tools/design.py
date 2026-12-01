"""Heart pulse sensor - circuit definition shared by the schematic and PCB generators.

Circuit: reflective infrared photoplethysmography (PPG) sensor.
  * D1 (IR LED) shines into the fingertip, Q1 (IR phototransistor) picks up the
    reflected light, which changes slightly with every heartbeat.
  * C1 removes the large DC level; R3/R4 (+C6) bias the signal at VCC/2.
  * U1A amplifies the tiny AC pulse ~100x (1 + R6/R5) and low-pass filters it
    (R6||C3 ~ 7 Hz).  R5+C2 make the DC gain 1 so the output sits at VCC/2.
  * R7 protects the output; SIG goes to an Arduino/ESP32 analog input.
  * U1B is the unused half of the dual op-amp, wired as a follower (good practice).
Supply: 3.3 V - 5 V.
"""

FP = {
    "R": "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
    "Csmall": "Capacitor_THT:C_Disc_D3.0mm_W1.6mm_P2.50mm",
    "Cbig": "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm",
    "CP": "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm",
    "LED": "LED_THT:LED_D3.0mm",
    "PT": "LED_THT:LED_D3.0mm_IRBlack",
    "DIP8": "Package_DIP:DIP-8_W7.62mm_Socket",
    "HDR3": "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
}

# ref: (lib_id, value, footprint, {pin: net}, sch_pos(x,y), pcb_pos(x,y,rot), description)
PARTS = {
    "J1": ("Connector_Generic:Conn_01x03", "Conn_01x03", FP["HDR3"],
           {"1": "VCC", "2": "SIG", "3": "GND"}, (35.56, 60.96), (146.0, 107.0, 0), "To Arduino: VCC, SIG, GND"),
    "C4": ("Device:C", "100nF", FP["Csmall"], {"1": "VCC", "2": "GND"}, (55.88, 60.96), (142.3, 102.0, 0), "Decoupling"),
    "C5": ("Device:C_Polarized", "10uF", FP["CP"], {"1": "VCC", "2": "GND"}, (66.04, 60.96), (143.5, 121.0, 0), "Bulk supply cap"),
    "R1": ("Device:R", "220", FP["R"], {"1": "VCC", "2": "LED_A"}, (35.56, 99.06), (103.0, 111.0, 0), "IR LED current"),
    "D1": ("Device:LED", "IR LED", FP["LED"], {"1": "GND", "2": "LED_A"}, (50.8, 99.06), (103.5, 104.0, 0), "IR emitter"),
    "Q1": ("Device:Q_Photo_NPN", "IR photo-Q", FP["PT"], {"1": "VCC", "2": "RAW"}, (73.66, 96.52), (109.5, 104.0, 0), "IR detector"),
    "R2": ("Device:R", "10k", FP["R"], {"1": "RAW", "2": "GND"}, (88.9, 99.06), (103.0, 116.0, 0), "Phototransistor load"),
    "C1": ("Device:C", "2.2uF", FP["Cbig"], {"1": "RAW", "2": "BIAS"}, (101.6, 99.06), (103.0, 121.0, 0), "AC coupling (ceramic)"),
    "R3": ("Device:R", "470k", FP["R"], {"1": "VCC", "2": "BIAS"}, (114.3, 91.44), (115.0, 116.0, 0), "Bias divider"),
    "R4": ("Device:R", "470k", FP["R"], {"1": "BIAS", "2": "GND"}, (114.3, 106.68), (115.0, 121.0, 0), "Bias divider"),
    "C6": ("Device:C", "100nF", FP["Csmall"], {"1": "BIAS", "2": "GND"}, (124.46, 106.68), (126.0, 121.0, 0), "Bias filter"),
    "U1": ("Amplifier_Operational:MCP6002-xP", "MCP6002", FP["DIP8"],
           {"1": "OUT", "2": "FB", "3": "BIAS", "4": "GND", "5": "BIAS", "6": "BUF", "7": "BUF", "8": "VCC"},
           None, (121.0, 103.0, 0), "Dual rail-to-rail op-amp"),
    "R5": ("Device:R", "4.7k", FP["R"], {"1": "FB", "2": "RC"}, (147.32, 116.84), (132.0, 103.0, 0), "Gain set"),
    "C2": ("Device:C_Polarized", "100uF", FP["CP"], {"1": "RC", "2": "GND"}, (147.32, 129.54), (132.5, 108.0, 0), "DC gain = 1"),
    "R6": ("Device:R", "470k", FP["R"], {"1": "OUT", "2": "FB"}, (154.94, 78.74), (132.0, 113.5, 0), "Feedback (gain ~101)"),
    "C3": ("Device:C", "47nF", FP["Csmall"], {"1": "OUT", "2": "FB"}, (165.1, 78.74), (132.0, 118.0, 0), "Low-pass ~7 Hz"),
    "R7": ("Device:R", "1k", FP["R"], {"1": "OUT", "2": "SIG"}, (182.88, 96.52), (132.0, 122.5, 0), "Output protection"),
}

# Units of the op-amp in the schematic: unit -> position
U1_UNITS = {1: (154.94, 96.52), 2: (154.94, 147.32), 3: (190.5, 147.32)}

BOARD = (100.0, 100.0, 50.0, 36.0)  # bottom 10 mm = logo strip
LOGO_Y0 = 126.0  # x, y, w, h (mm)
