import json
import os
import re
import subprocess

import pytest

from check_env import find_tools
from netlist import export_netlist

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCH = os.path.join(ROOT, "hardware", "kicad", "paraIntercom.kicad_sch")
PINS_H = os.path.join(ROOT, "firmware", "components", "pi_board", "include",
                      "pi_board", "pins.h")

# ESP32-S3-WROOM-1 symbol pins that are not named IO<n>.
ESP_ALIASES = {"USB_D-": 19, "USB_D+": 20, "TXD0": 43, "RXD0": 44}

# (ref, pin name or number, net); "*" = any pin of a two-pin part.
REQUIRED = [
    ("J1", "1", "VBUS"), ("J1", "2", "USB_DN"), ("J1", "3", "USB_DP"), ("J1", "4", "GND"),
    ("U6", "I/O1", "USB_DP"), ("U6", "I/O2", "USB_DN"), ("U6", "VBUS", "VBUS"),
    ("U6", "GND", "GND"),
    ("D1", "A", "VBUS"), ("D1", "K", "VSYS"),
    ("Q1", "G", "VBUS"), ("Q1", "D", "VBAT"), ("Q1", "S", "VSYS"),
    ("R1", "*", "VBUS"), ("R1", "*", "GND"),
    ("U2", "TEMP", "GND"), ("U2", "PROG", "PROG"), ("U2", "GND", "GND"),
    ("U2", "VCC", "VBUS"), ("U2", "BAT", "VBAT"), ("U2", "STDBY", "STDBY_N"),
    ("U2", "CHRG", "CHG_N"), ("U2", "CE", "VBUS"), ("U2", "EP", "GND"),
    ("R2", "*", "PROG"), ("R2", "*", "GND"),
    ("R3", "*", "CHG_N"), ("R3", "*", "3V3"), ("R4", "*", "STDBY_N"), ("R4", "*", "3V3"),
    ("C1", "*", "VBUS"), ("C2", "*", "VBAT"),
    ("BT1", "+", "VBAT"), ("BT1", "-", "BAT_N"),
    ("U3", "VCC", "DW_VCC"), ("U3", "GND", "BAT_N"), ("U3", "CS", "DW_CS"),
    ("U3", "OD", "DW_OD"), ("U3", "OC", "DW_OC"),
    ("R5", "*", "VBAT"), ("R5", "*", "DW_VCC"), ("C3", "*", "DW_VCC"), ("C3", "*", "BAT_N"),
    ("R6", "*", "DW_CS"), ("R6", "*", "GND"),
    ("U4", "S1", "BAT_N"), ("U4", "G1", "DW_OD"), ("U4", "G2", "DW_OC"),
    ("U4", "S2", "GND"), ("U4", "D", "FET_D"),
    ("U5", "VIN", "VSYS"), ("U5", "CE", "VSYS"), ("U5", "VOUT", "3V3"), ("U5", "GND", "GND"),
    ("C4", "*", "VSYS"), ("C5", "*", "VSYS"), ("C6", "*", "3V3"),
    ("R7", "*", "VBAT"), ("R7", "*", "VBAT_SENSE"), ("R8", "*", "VBAT_SENSE"),
    ("R8", "*", "GND"), ("C10", "*", "VBAT_SENSE"),
    ("R9", "*", "VBUS"), ("R9", "*", "VBUS_SENSE"), ("R10", "*", "VBUS_SENSE"),
    ("R10", "*", "GND"),
    ("TP1", "1", "VBUS"), ("TP2", "1", "VBAT"), ("TP3", "1", "VSYS"), ("TP4", "1", "3V3"),
    ("TP5", "1", "GND"),
    ("U1", "3V3", "3V3"), ("U1", "GND", "GND"), ("U1", "EN", "EN"), ("U1", "IO0", "BOOT"),
    ("C8", "*", "3V3"), ("C9", "*", "3V3"),
    ("R11", "*", "EN"), ("R11", "*", "3V3"), ("C11", "*", "EN"), ("C11", "*", "GND"),
    ("R12", "*", "BOOT"), ("R12", "*", "3V3"),
    ("SW2", "*", "BOOT"), ("SW2", "*", "GND"), ("SW3", "*", "EN"), ("SW3", "*", "GND"),
    ("J6", "1", "3V3"), ("J6", "2", "DBG_TX"), ("J6", "3", "DBG_RX"), ("J6", "4", "GND"),
    ("U7", "VDD", "VSYS"), ("U7", "GND", "GND"), ("U7", "EP", "GND"),
    ("U7", "BCLK", "AMP_BCLK"), ("U7", "LRCLK", "AMP_LRCLK"), ("U7", "SDATA", "AMP_DIN"),
    ("U7", "CTRL", "AMP_CTRL"), ("U7", "VOP", "SPK_P"), ("U7", "VON", "SPK_N"),
    ("C12", "*", "VSYS"), ("C13", "*", "VSYS"),
    ("J5", "1", "SPK_P"), ("J5", "2", "SPK_N"),
    ("Q2", "S", "3V3"), ("Q2", "D", "MIC_VDD"), ("Q2", "G", "MIC_PWR_N"),
    ("C14", "*", "MIC_VDD"),
    ("J4", "1", "MIC_VDD"), ("J4", "2", "GND"), ("J4", "3", "MIC_SCK"), ("J4", "4", "MIC_WS"),
    ("J4", "5", "MIC_SD"), ("J4", "6", "GND"),
    ("Q3", "S", "3V3"), ("Q3", "D", "OLED_VDD"), ("Q3", "G", "OLED_PWR_N"),
    ("C15", "*", "OLED_VDD"),
    ("R16", "*", "OLED_VDD"), ("R16", "*", "I2C_SCL"), ("R17", "*", "OLED_VDD"),
    ("R17", "*", "I2C_SDA"),
    ("J2", "1", "GND"), ("J2", "2", "OLED_VDD"), ("J2", "3", "I2C_SCL"), ("J2", "4", "I2C_SDA"),
    ("J3", "1", "ENC_A"), ("J3", "2", "GND"), ("J3", "3", "ENC_B"), ("J3", "4", "ENC_SW"),
    ("J3", "5", "GND"),
    ("R18", "*", "ENC_A"), ("R19", "*", "ENC_B"), ("R20", "*", "ENC_SW"),
    ("C16", "*", "ENC_A"), ("C17", "*", "ENC_B"), ("C18", "*", "ENC_SW"),
    ("SW1", "1", "TALK_KEY"), ("SW1", "2", "GND"),
    ("R21", "*", "TALK_KEY"), ("R21", "*", "3V3"), ("C19", "*", "TALK_KEY"),
    ("C19", "*", "GND"),
]


def test_load_symbol_flattens_extends():
    import kicad_libs
    import sexpr
    sym = kicad_libs.load_symbol("Transistor_FET:AO3401A")
    assert sexpr.find(sym, "extends") is None
    units = [str(u[1]) for u in sexpr.find_all(sym, "symbol")]
    assert units and all(u.startswith("AO3401A_") for u in units)
    props = {str(p[1]): str(p[2]) for p in sexpr.find_all(sym, "property")}
    assert props["Value"] == "AO3401A"
    names = {p["name"]: p["number"] for p in kicad_libs.symbol_pins(sym)}
    assert names == {"G": "1", "S": "2", "D": "3"}


@pytest.fixture(scope="module")
def netlist():
    assert os.path.exists(SCH), "schematic not generated: " + SCH
    return export_netlist(SCH)


def _pins_of(netlist, ref):
    return [key for key in netlist if key[0] == ref]


def test_erc_clean(tmp_path):
    assert os.path.exists(SCH), "schematic not generated: " + SCH
    report = tmp_path / "erc.json"
    result = subprocess.run(
        [find_tools()["kicad_cli"], "sch", "erc", "--format", "json", "--severity-error",
         "--exit-code-violations", "-o", str(report), SCH],
        capture_output=True, text=True)
    violations = []
    if report.exists():
        data = json.loads(report.read_text(encoding="utf-8"))
        for sheet in data.get("sheets", []):
            violations += [v.get("description", "") for v in sheet.get("violations", [])]
    assert result.returncode == 0, "ERC errors: %s\n%s" % (violations, result.stdout)


def test_required_connections(netlist):
    assert len(REQUIRED) >= 40
    problems = []
    for ref, pin, net in REQUIRED:
        keys = _pins_of(netlist, ref)
        if not keys:
            problems.append("%s missing" % ref)
            continue
        if pin == "*":
            if not any(netlist[k] == net for k in keys):
                problems.append("%s: no pin on %s" % (ref, net))
            continue
        matching = [k for k in keys
                    if k[1] == pin or netlist.functions.get(k) == pin]
        if not matching:
            problems.append("%s.%s: no such pin" % (ref, pin))
        for k in matching:
            if netlist[k] != net:
                problems.append("%s.%s (pin %s) on %s, want %s"
                                % (ref, pin, k[1], netlist[k], net))
    assert not problems, "\n".join(problems)


def _esp_gpio(pin_name):
    if pin_name in ESP_ALIASES:
        return ESP_ALIASES[pin_name]
    m = re.fullmatch(r"IO(\d+)", pin_name)
    return int(m.group(1)) if m else None


def test_gpio_table_matches_pins_h(netlist):
    with open(PINS_H, encoding="utf-8") as f:
        defines = dict(
            (name, int(gpio)) for name, gpio in
            re.findall(r"#define\s+PIN_(\w+)\s+GPIO_NUM_(\d+)", f.read()))
    schematic = {}
    for key, net in netlist.items():
        if key[0] != "U1":
            continue
        gpio = _esp_gpio(netlist.functions.get(key, ""))
        if gpio is not None and not net.startswith("unconnected"):
            schematic[net] = gpio
    assert len(defines) >= 20
    assert defines == schematic


def test_every_part_has_fields(netlist):
    problems = []
    for ref, comp in sorted(netlist.components.items()):
        if ref.startswith("#"):
            continue
        fields = comp["fields"]
        for name in ("MPN", "Manufacturer"):
            if not fields.get(name):
                problems.append("%s: no %s" % (ref, name))
        if not comp["footprint"]:
            problems.append("%s: no footprint" % ref)
        if not (comp["description"] or fields.get("Description")):
            problems.append("%s: no description" % ref)
        exempt = comp["dnp"] or not comp["in_bom"] or fields.get("Supplier")
        if not fields.get("LCSC") and not exempt:
            problems.append("%s: no LCSC" % ref)
    assert not problems, "\n".join(problems)


def _resistor_between(netlist, net_a, net_b, value):
    for ref, comp in netlist.components.items():
        if not ref.startswith("R"):
            continue
        nets = sorted(netlist[k] for k in _pins_of(netlist, ref))
        if nets == sorted([net_a, net_b]) and comp["value"] == value:
            return ref
    return None


def test_gates_default_off(netlist):
    assert _resistor_between(netlist, "MIC_PWR_N", "3V3", "100k")
    assert _resistor_between(netlist, "OLED_PWR_N", "3V3", "100k")
    assert _resistor_between(netlist, "AMP_CTRL", "GND", "100k")
