"""The bill of materials: hardware/bom/bom.csv (and bom.md) built by
hardware/tools/make_bom.py from the schematic plus hardware/bom/offboard.csv."""
import csv
import os
import re

import pytest

from netlist import export_netlist

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCH = os.path.join(ROOT, "hardware", "kicad", "paraIntercom.kicad_sch")
BOM_CSV = os.path.join(ROOT, "hardware", "bom", "bom.csv")
BOM_MD = os.path.join(ROOT, "hardware", "bom", "bom.md")
COLUMNS = ["Group", "Refs", "Qty_per_unit", "Qty_6_units", "Value", "Description",
           "Manufacturer", "MPN", "Supplier", "Supplier_PN", "Footprint", "Notes"]


@pytest.fixture(scope="module")
def rows():
    with open(BOM_CSV, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == COLUMNS
        return list(reader)


@pytest.fixture(scope="module")
def components():
    return export_netlist(SCH).components


def refs_of(row):
    return [r for r in re.split(r"[,\s]+", row["Refs"]) if r]


def test_every_ref_once(rows, components):
    pcb_rows = [r for r in rows if r["Group"] == "PCB"]
    seen = {}
    for row in pcb_rows:
        for ref in refs_of(row):
            assert ref not in seen, ref + " listed twice"
            seen[ref] = row
    wanted = {ref for ref, c in components.items() if c["in_bom"] and not ref.startswith("#")}
    assert set(seen) == wanted
    for ref, row in seen.items():
        if components[ref]["dnp"]:
            assert "DNP" in row["Notes"], ref
            assert int(row["Qty_per_unit"]) == 0, ref
        else:
            assert int(row["Qty_per_unit"]) == len(refs_of(row)), ref


def test_quantities(rows):
    for row in rows:
        assert int(row["Qty_6_units"]) == 6 * int(row["Qty_per_unit"]), row["Value"]


def test_supplier_columns(rows, components):
    for row in rows:
        assert row["Supplier"].strip() and row["Supplier_PN"].strip(), row["Value"]
        if row["Group"] != "PCB":
            continue
        own_supplier = {components[r]["fields"].get("Supplier", "") for r in refs_of(row)}
        if own_supplier != {""}:                  # parts not stocked by LCSC (ruling R17)
            assert row["Supplier"] in own_supplier, row["Refs"]
        else:
            assert row["Supplier"] == "LCSC", row["Refs"]
            assert re.fullmatch(r"C\d+", row["Supplier_PN"]), row["Refs"]


def test_offboard_items(rows):
    names = [(r["Value"] + " " + r["Description"]).lower() for r in rows if r["Group"] == "Off-board"]
    for item in ("oled", "encoder", "microphone", "usb-c", "speaker", "mx switch", "keycap",
                 "18650", "ph cable", "xh cable", "heat-set insert", "m3 screw", "gasket foam"):
        assert any(item in n for n in names), item + " missing from the off-board list"


def test_markdown_has_tables_and_pcb_line(rows):
    with open(BOM_MD, encoding="utf-8") as f:
        text = f.read()
    assert "10 × PCB, 2 layers, 1.6 mm, HASL, any colour; black recommended" in text
    for row in rows:
        assert row["Value"] in text
