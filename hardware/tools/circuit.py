"""The paraIntercom circuit: every part, its fields, and every net.

This file is the single source of truth for the schematic (gen_schematic.py),
the PCB (Task 4), the BOM (Task 6) and firmware pins.h. It encodes the
"Circuit" tables of docs/superpowers/plans/2026-12-20-paraintercom.md.

NETS maps a net name to [(ref, pin)], where pin is a pin number or a pin
name; a name shared by several pins (e.g. U4 "D" on 1 and 8) means all of them.
"""
from dataclasses import dataclass

R0805 = "Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder"
C0805 = "Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder"
SOIC8_EP = "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm_ThermalVias"
SOT23 = "Package_TO_SOT_SMD:SOT-23_Handsoldering"
SOT23_5 = "Package_TO_SOT_SMD:SOT-23-5_HandSoldering"
SOT23_6 = "Package_TO_SOT_SMD:SOT-23-6_Handsoldering"


@dataclass
class Part:
    ref: str
    lib_id: str
    value: str
    footprint: str
    side: str                      # "F" or "B" (single source of truth for the PCB)
    fields: dict
    region: str = "Power"          # schematic region: Power, MCU, Audio, UI
    in_bom: bool = True            # False for footprint-only items (test pads)


# value -> (MPN, LCSC); UNI-ROYAL 1 % 0805 thick-film resistors
_RES = {
    "100": ("0805W8F1000T5E", "C17408"),
    "1k": ("0805W8F1001T5E", "C17513"),
    "2k": ("0805W8F2001T5E", "C17604"),
    "4.7k": ("0805W8F4701T5E", "C17673"),
    "10k": ("0805W8F1002T5E", "C17414"),
    "100k": ("0805W8F1003T5E", "C149504"),
    "150k": ("0805W8F1503T5E", "C17470"),
    "1M": ("0805W8F1004T5E", "C17514"),
}
# value -> (MPN, manufacturer, LCSC, rating)
_CAP = {
    "10n": ("CL21B103KBANNNC", "Samsung Electro-Mechanics", "C1710", "50 V X7R"),
    "100n": ("CC0805KRX7R9BB104", "YAGEO", "C49678", "50 V X7R"),
    "1u": ("CL21B105KBFNNNE", "Samsung Electro-Mechanics", "C28323", "50 V X7R"),
    "10u": ("CL21A106KAYNNNE", "Samsung Electro-Mechanics", "C15850", "25 V X5R"),
    "22u": ("CL21A226MAQNNNE", "Samsung Electro-Mechanics", "C45783", "25 V X5R"),
}

PARTS = []
NETS = {}


def _add(ref, lib_id, value, footprint, mpn, manufacturer, lcsc, description,
         side="F", region="Power", in_bom=True, **extra):
    fields = {"MPN": mpn, "Manufacturer": manufacturer, "LCSC": lcsc,
              "Description": description}
    fields.update(extra)
    PARTS.append(Part(ref, lib_id, value, footprint, side, fields, region, in_bom))


def _r(ref, value, region, note=""):
    mpn, lcsc = _RES[value]
    desc = "Resistor %s 1%% 0805" % value + (" — " + note if note else "")
    _add(ref, "Device:R", value, R0805, mpn, "UNI-ROYAL", lcsc, desc, region=region)


def _c(ref, value, region, note=""):
    mpn, maker, lcsc, rating = _CAP[value]
    desc = "Capacitor %sF %s 0805" % (value, rating) + (" — " + note if note else "")
    _add(ref, "Device:C", value, C0805, mpn, maker, lcsc, desc, region=region)


def _pfet(ref, region, note):
    _add(ref, "Transistor_FET:AO3401A", "AO3401A", SOT23, "AO3401A",
         "Alpha & Omega Semicon", "C15127", "P-MOSFET 30 V 4 A SOT-23 — " + note,
         region=region)


def connect(net, *pins):
    NETS.setdefault(net, []).extend(pins)


# ---------------------------------------------------------------- Power
_add("J1", "Connector_Generic:Conn_01x04", "USB (XH-4)",
     "Connector_JST:JST_XH_S4B-XH-A_1x04_P2.50mm_Horizontal",
     "S4B-XH-A(LF)(SN)", "JST", "C157925",
     "JST XH 4-pin right-angle header — cable to the USB-C breakout", side="B")
_add("U6", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", SOT23_6,
     "USBLC6-2SC6", "STMicroelectronics", "C7519", "USB 2.0 ESD protection")
_add("D1", "Diode:SS14", "SS14", "Diode_SMD:D_SMA_Handsoldering",
     "SS14", "MDD (Microdiode Electronics)", "C2480",
     "Schottky 40 V 1 A SMA — USB to VSYS")
_pfet("Q1", "Power", "load sharing, on when USB is absent")
_r("R1", "100k", "Power", "Q1 gate pull-down")
_add("U2", "paraIntercom:TP4056", "TP4056", SOIC8_EP,
     "TP4056-42-ESOP8", "TOPPOWER (Nanjing Extension Microelectronics)", "C16581",
     "Li-ion linear charger 4.2 V, ESOP-8")
_r("R2", "2k", "Power", "charge current ≈ 600 mA")
_r("R3", "100k", "Power", "CHG_N pull-up")
_r("R4", "100k", "Power", "STDBY_N pull-up")
_c("C1", "10u", "Power", "charger input")
_c("C2", "10u", "Power", "charger output")
_add("BT1", "Device:Battery_Cell", "18650",
     "Battery:BatteryHolder_Keystone_1042_1x18650",
     "1042P", "Keystone Electronics", "",
     "18650 SMT battery holder (cell not included)", side="B",
     Supplier="DigiKey", Supplier_PN="36-1042P-ND")
_add("U3", "Battery_Management:DW01A", "DW01A", SOT23_6,
     "DW01A", "PUOLOP", "C351410", "Li-ion protection IC (over/under-voltage, over-current)")
_r("R5", "100", "Power", "DW01A supply filter")
_c("C3", "100n", "Power", "DW01A supply filter")
_r("R6", "1k", "Power", "DW01A current sense")
_add("U4", "paraIntercom:FS8205A", "8205A", "Package_SO:TSSOP-8_4.4x3mm_P0.65mm",
     "8205A", "HXY MOSFET", "C5148694",
     "Dual N-MOSFET 20 V 6 A TSSOP-8, FS8205A-compatible (verify pinout)")
_add("U5", "Regulator_Linear:XC6220B331MR", "XC6220B331MR-G", SOT23_5,
     "XC6220B331MR-G", "Torex Semiconductor", "C86534", "LDO 3.3 V 1 A, low quiescent current")
_c("C4", "22u", "Power", "LDO input")
_c("C5", "100n", "Power", "LDO input")
_c("C6", "10u", "Power", "LDO output")
_r("R7", "1M", "Power", "battery sense divider")
_r("R8", "1M", "Power", "battery sense divider")
_c("C10", "100n", "Power", "battery sense filter")
_r("R9", "100k", "Power", "USB sense divider")
_r("R10", "150k", "Power", "USB sense divider")
for i, net in enumerate(("VBUS", "VBAT", "VSYS", "3V3", "GND"), start=1):
    _add("TP%d" % i, "Connector:TestPoint", net, "TestPoint:TestPoint_Pad_D1.5mm",
         "TestPoint_Pad_D1.5mm", "PCB copper", "", "Test pad " + net, in_bom=False)

connect("VBUS", ("J1", "1"), ("U6", "VBUS"), ("D1", "A"), ("Q1", "G"), ("R1", "1"),
        ("U2", "VCC"), ("U2", "CE"), ("C1", "1"), ("R9", "1"), ("TP1", "1"))
connect("USB_DN", ("J1", "2"), ("U6", "I/O2"))
connect("USB_DP", ("J1", "3"), ("U6", "I/O1"))
connect("VSYS", ("D1", "K"), ("Q1", "S"), ("U5", "VIN"), ("U5", "CE"), ("C4", "1"),
        ("C5", "1"), ("TP3", "1"))
connect("VBAT", ("Q1", "D"), ("U2", "BAT"), ("C2", "1"), ("BT1", "+"), ("R5", "1"),
        ("R7", "1"), ("TP2", "1"))
connect("PROG", ("U2", "PROG"), ("R2", "1"))
connect("CHG_N", ("U2", "CHRG"), ("R3", "1"))
connect("STDBY_N", ("U2", "STDBY"), ("R4", "1"))
connect("BAT_N", ("BT1", "-"), ("U3", "GND"), ("C3", "2"), ("U4", "S1"))
connect("DW_VCC", ("R5", "2"), ("U3", "VCC"), ("C3", "1"))
connect("DW_CS", ("U3", "CS"), ("R6", "1"))
connect("DW_OD", ("U3", "OD"), ("U4", "G1"))
connect("DW_OC", ("U3", "OC"), ("U4", "G2"))
connect("FET_D", ("U4", "D"))
connect("3V3", ("U5", "VOUT"), ("C6", "1"), ("R3", "2"), ("R4", "2"), ("TP4", "1"))
connect("VBAT_SENSE", ("R7", "2"), ("R8", "1"), ("C10", "1"))
connect("VBUS_SENSE", ("R9", "2"), ("R10", "1"))
connect("GND", ("J1", "4"), ("U6", "GND"), ("R1", "2"), ("U2", "TEMP"), ("U2", "GND"),
        ("U2", "EP"), ("R2", "2"), ("C1", "2"), ("C2", "2"), ("R6", "2"), ("U4", "S2"),
        ("U5", "GND"), ("C4", "2"), ("C5", "2"), ("C6", "2"), ("R8", "2"), ("C10", "2"),
        ("R10", "2"), ("TP5", "1"))

# ------------------------------------------------------------------ MCU
_add("U1", "RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N8", "RF_Module:ESP32-S3-WROOM-1",
     "ESP32-S3-WROOM-1-N8", "Espressif Systems", "C2913198",
     "ESP32-S3 Wi-Fi module, 8 MB flash, PCB antenna", region="MCU")
_c("C8", "22u", "MCU", "module bulk")
_c("C9", "100n", "MCU", "module decoupling")
_r("R11", "10k", "MCU", "EN pull-up")
_c("C11", "1u", "MCU", "EN reset delay")
_r("R12", "10k", "MCU", "BOOT pull-up")
for ref, value in (("SW2", "BOOT"), ("SW3", "RESET")):
    _add(ref, "Switch:SW_Push", value, "Button_Switch_THT:SW_PUSH_6mm",
         "SKHHARA010", "ALPSALPINE", "C139758", "Tactile switch 6 × 6 mm THT — " + value,
         side="B", region="MCU")
_add("J6", "Connector_Generic:Conn_01x04", "DEBUG UART",
     "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
     "KH-2.54PH180-1X4P-L11.5", "Kinghelm", "C2905435",
     "Debug UART header (not fitted)", side="B", region="MCU", DNP="yes")

# GPIO table: net -> ESP32-S3 GPIO number (single source for pins.h).
GPIO = {
    "BOOT": 0, "VBAT_SENSE": 1, "VBUS_SENSE": 2, "AMP_BCLK": 4, "AMP_LRCLK": 5,
    "AMP_DIN": 6, "AMP_CTRL": 7, "I2C_SDA": 8, "I2C_SCL": 9, "OLED_PWR_N": 10,
    "ENC_A": 11, "ENC_B": 12, "ENC_SW": 13, "TALK_KEY": 14, "MIC_SCK": 15,
    "MIC_WS": 16, "MIC_SD": 17, "MIC_PWR_N": 18, "USB_DN": 19, "USB_DP": 20,
    "CHG_N": 21, "DBG_TX": 43, "DBG_RX": 44, "STDBY_N": 47,
}
_ESP_PIN_NAMES = {19: "USB_D-", 20: "USB_D+", 43: "TXD0", 44: "RXD0"}


def esp_pin_name(gpio):
    return _ESP_PIN_NAMES.get(gpio, "IO%d" % gpio)


for _net, _gpio in GPIO.items():
    connect(_net, ("U1", esp_pin_name(_gpio)))
connect("3V3", ("U1", "3V3"), ("C8", "1"), ("C9", "1"), ("R11", "1"), ("R12", "1"),
        ("J6", "1"))
connect("GND", ("U1", "GND"), ("C8", "2"), ("C9", "2"), ("C11", "2"), ("SW2", "2"),
        ("SW3", "2"), ("J6", "4"))
connect("EN", ("U1", "EN"), ("R11", "2"), ("C11", "1"), ("SW3", "1"))
connect("BOOT", ("R12", "2"), ("SW2", "1"))
connect("DBG_TX", ("J6", "2"))
connect("DBG_RX", ("J6", "3"))

# ---------------------------------------------------------------- Audio
_add("U7", "paraIntercom:NS4168", "NS4168", SOIC8_EP,
     "NS4168", "Nsiway", "C910588", "I2S class-D mono amplifier 2.5 W, ESOP-8",
     region="Audio")
_r("R13", "100k", "Audio", "amp off by default")
_c("C12", "10u", "Audio", "amp supply")
_c("C13", "100n", "Audio", "amp supply")
_add("J5", "Connector_Generic:Conn_01x02", "SPEAKER",
     "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal",
     "S2B-PH-K-S(LF)(SN)", "JST", "C173752", "JST PH 2-pin right-angle — speaker",
     region="Audio")
_pfet("Q2", "Audio", "microphone power gate")
_r("R14", "100k", "Audio", "mic off by default")
_c("C14", "1u", "Audio", "mic supply")
_add("J4", "Connector_Generic:Conn_01x06", "MIC",
     "Connector_JST:JST_PH_S6B-PH-K_1x06_P2.00mm_Horizontal",
     "S6B-PH-K-S(LF)(SN)", "JST", "C157920",
     "JST PH 6-pin right-angle — I2S microphone breakout", region="Audio")

connect("VSYS", ("U7", "VDD"), ("C12", "1"), ("C13", "1"))
connect("GND", ("U7", "GND"), ("U7", "EP"), ("R13", "2"), ("C12", "2"), ("C13", "2"),
        ("C14", "2"), ("J4", "2"), ("J4", "6"))
connect("AMP_BCLK", ("U7", "BCLK"))
connect("AMP_LRCLK", ("U7", "LRCLK"))
connect("AMP_DIN", ("U7", "SDATA"))
connect("AMP_CTRL", ("U7", "CTRL"), ("R13", "1"))
connect("SPK_P", ("U7", "VOP"), ("J5", "1"))
connect("SPK_N", ("U7", "VON"), ("J5", "2"))
connect("3V3", ("Q2", "S"), ("R14", "2"))
connect("MIC_VDD", ("Q2", "D"), ("C14", "1"), ("J4", "1"))
connect("MIC_PWR_N", ("Q2", "G"), ("R14", "1"))
connect("MIC_SCK", ("J4", "3"))
connect("MIC_WS", ("J4", "4"))
connect("MIC_SD", ("J4", "5"))

# ------------------------------------------------------------------- UI
_pfet("Q3", "UI", "OLED power gate")
_r("R15", "100k", "UI", "OLED off by default")
_c("C15", "1u", "UI", "OLED supply")
_r("R16", "4.7k", "UI", "I2C SCL pull-up to the gated rail")
_r("R17", "4.7k", "UI", "I2C SDA pull-up to the gated rail")
_add("J2", "Connector_Generic:Conn_01x04", "OLED",
     "Connector_JST:JST_PH_S4B-PH-K_1x04_P2.00mm_Horizontal",
     "S4B-PH-K-S(LF)(SN)", "JST", "C157926", "JST PH 4-pin right-angle — SSD1306 OLED",
     region="UI")
_add("J3", "Connector_Generic:Conn_01x05", "ENCODER",
     "Connector_JST:JST_PH_S5B-PH-K_1x05_P2.00mm_Horizontal",
     "S5B-PH-K-S(LF)(SN)", "JST", "C157923", "JST PH 5-pin right-angle — EC11 encoder",
     region="UI")
for i, sig in enumerate(("ENC_A", "ENC_B", "ENC_SW")):
    _r("R%d" % (18 + i), "10k", "UI", sig + " pull-up")
for i, sig in enumerate(("ENC_A", "ENC_B", "ENC_SW")):
    _c("C%d" % (16 + i), "10n", "UI", sig + " debounce")
_add("SW1", "Switch:SW_Push", "TALK", "paraIntercom:SW_MX_Hotswap_Kailh_1.00u",
     "CPG151101S11", "Kailh", "C5184526",
     "MX hot-swap socket (fit any MX-style switch) — push to talk", region="UI")
_r("R21", "10k", "UI", "talk key pull-up")
_c("C19", "10n", "UI", "talk key debounce")

connect("3V3", ("Q3", "S"), ("R15", "2"), ("R18", "2"), ("R19", "2"), ("R20", "2"),
        ("R21", "2"))
connect("OLED_VDD", ("Q3", "D"), ("C15", "1"), ("R16", "2"), ("R17", "2"), ("J2", "2"))
connect("OLED_PWR_N", ("Q3", "G"), ("R15", "1"))
connect("I2C_SCL", ("R16", "1"), ("J2", "3"))
connect("I2C_SDA", ("R17", "1"), ("J2", "4"))
connect("GND", ("C15", "2"), ("J2", "1"), ("J3", "2"), ("J3", "5"), ("C16", "2"),
        ("C17", "2"), ("C18", "2"), ("SW1", "2"), ("C19", "2"))
connect("ENC_A", ("J3", "1"), ("R18", "1"), ("C16", "1"))
connect("ENC_B", ("J3", "3"), ("R19", "1"), ("C17", "1"))
connect("ENC_SW", ("J3", "4"), ("R20", "1"), ("C18", "1"))
connect("TALK_KEY", ("SW1", "1"), ("R21", "1"), ("C19", "1"))

# BOM notes (not schematic fields): checks the owner should make before ordering
# or soldering. make_bom.py adds "DNP" for not-fitted parts itself.
BOM_NOTES = {
    "U4": "verify the pinout matches FS8205A (D 1,8; S1 2,3; G1 4; G2 5; S2 6,7) before soldering",
    "SW1": "LCSC showed no stock at the last check; any Kailh MX hot-swap socket fits",
    "BT1": "not stocked by LCSC; AliExpress Keystone-1042-compatible holders also fit",
    "J6": "debug UART header, only needed if native USB is unusable",
}

# Nets that get a PWR_FLAG (power_in pins with no power_out driver).
POWER_FLAGS = ("VBUS", "VBAT", "VSYS", "GND", "BAT_N", "DW_VCC")
