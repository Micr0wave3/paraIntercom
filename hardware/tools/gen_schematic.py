"""Generate the paraIntercom schematic from circuit.py.

Writes hardware/kicad/paraIntercom.kicad_sch (A2, four titled regions; every
connected pin gets a short wire stub ending in a local label named after its
net; unused pins get no-connect flags), hardware/kicad/paraIntercom.kicad_pro
(net classes) and firmware/components/pi_board/include/pi_board/pins.h.
The output is deterministic (UUIDs derive from names) and is re-saved by
`kicad-cli sch upgrade --force` so it is in KiCad's canonical form.

Run: python hardware/tools/gen_schematic.py
"""
import copy
import json
import math
import os
import subprocess
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import circuit  # noqa: E402
import kicad_libs  # noqa: E402
import sexpr  # noqa: E402
from check_env import find_tools  # noqa: E402
from sexpr import QStr as q  # noqa: E402

SCH_PATH = os.path.join(ROOT, "hardware", "kicad", "paraIntercom.kicad_sch")
PRO_PATH = os.path.join(ROOT, "hardware", "kicad", "paraIntercom.kicad_pro")
PINS_H_PATH = os.path.join(ROOT, "firmware", "components", "pi_board", "include",
                           "pi_board", "pins.h")
PROJECT = "paraIntercom"

GRID = 2.54
STUB = 2.54
CHAR_W = 1.2          # approx. width of one 1.27 mm label character
TEXT_H = 1.6
GAP = 3.81            # space between neighbouring parts

# x0, y0, x1, y1 in mm on an A2 sheet (594 x 420); the title block sits
# bottom-right below the UI region.
REGIONS = {
    "Power": (12.7, 12.7, 337.82, 218.44),
    "MCU": (342.9, 12.7, 581.66, 218.44),
    "Audio": (12.7, 223.52, 292.1, 407.67),
    "UI": (297.18, 223.52, 581.66, 370.84),
}
POWER_NETS = ("VBUS", "VSYS", "VBAT", "BAT_N", "GND", "3V3", "SPK_P", "SPK_N")


def uid(key):
    return q(str(uuid.uuid5(uuid.NAMESPACE_URL, "paraIntercom/" + key)))


def num(v):
    v = round(v, 4)
    if v == int(v):
        return str(int(v))
    return ("%.4f" % v).rstrip("0").rstrip(".")


def snap_up(v):
    return math.ceil(round(v / GRID, 6)) * GRID


def font(size=1.27, bold=False):
    node = ["font", ["size", num(size), num(size)]]
    if bold:
        node.append(["bold", "yes"])
    return node


# ------------------------------------------------------------ geometry
def outward(angle):
    """Unit vector (schematic coords, Y down) pointing away from the body."""
    return {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[angle % 360]


def label_pose(direction):
    """(label angle, justify) for a label at a stub end going `direction`."""
    return {(1, 0): (0, "left"), (-1, 0): (180, "right"),
            (0, -1): (90, "left"), (0, 1): (270, "right")}[direction]


class Placed:
    """A symbol (part or power flag) with its resolved pin -> net map."""

    def __init__(self, ref, lib_id, value, pin_nets, part=None):
        self.ref = ref
        self.lib_id = lib_id
        self.value = value
        self.part = part
        self.symbol = kicad_libs.load_symbol(lib_id)
        self.pins = kicad_libs.symbol_pins(self.symbol)
        self.pin_nets = pin_nets          # pin number -> net
        self.x = self.y = 0.0
        self.rel_box = self._relative_box()

    def connection_points(self):
        """[(sx, sy, angle, net or None, [pin numbers])] grouped by location."""
        groups = {}
        for p in self.pins:
            key = (p["x"], p["y"])
            groups.setdefault(key, []).append(p)
        out = []
        for (px, py), pins in groups.items():
            nets = {self.pin_nets.get(p["number"]) for p in pins}
            nets.discard(None)
            if len(nets) > 1:
                raise ValueError("%s: stacked pins on different nets %s" % (self.ref, nets))
            net = nets.pop() if nets else None
            out.append((px, -py, pins[0]["angle"], net, [p["number"] for p in pins]))
        return out

    def _relative_box(self):
        xmin, ymin, xmax, ymax = kicad_libs.symbol_bbox(self.symbol)
        box = [xmin, -ymax, xmax, -ymin]

        def grow(x, y):
            box[0], box[1] = min(box[0], x), min(box[1], y)
            box[2], box[3] = max(box[2], x), max(box[3], y)

        for px, py, angle, net, _ in self.connection_points():
            if net is None:
                continue
            dx, dy = outward(angle)
            length = STUB + CHAR_W * len(net) + 0.5
            ex, ey = px + dx * length, py + dy * length
            grow(ex, ey)
            if dx:
                grow(ex, py - TEXT_H)
            else:
                grow(px - TEXT_H, ey)
        for prop in sexpr.find_all(self.symbol, "property"):
            name = str(prop[1])
            if name not in ("Reference", "Value") or _hidden(prop):
                continue
            text = self.ref if name == "Reference" else self.value
            at = sexpr.find(prop, "at")
            tx, ty, ang = float(at[1]), -float(at[2]), int(float(at[3])) if len(at) > 3 else 0
            half = CHAR_W * len(text) / 2
            if ang % 180 == 0:
                grow(tx - half, ty - TEXT_H / 2)
                grow(tx + half, ty + TEXT_H / 2)
            else:
                grow(tx - TEXT_H / 2, ty - half)
                grow(tx + TEXT_H / 2, ty + half)
        return tuple(box)

    @property
    def width(self):
        return self.rel_box[2] - self.rel_box[0]

    @property
    def height(self):
        return self.rel_box[3] - self.rel_box[1]


def _hidden(prop):
    hide = sexpr.find(prop, "hide")
    if hide is not None:
        return len(hide) < 2 or hide[1] == "yes"
    effects = sexpr.find(prop, "effects")
    return bool(effects and (sexpr.find(effects, "hide") is not None or "hide" in effects))


def resolve_pins(parts, nets):
    """{ref: {pin number: net}} from NETS entries given by pin number or name."""
    by_ref = {p.ref: kicad_libs.symbol_pins(kicad_libs.load_symbol(p.lib_id)) for p in parts}
    result = {p.ref: {} for p in parts}
    for net, members in nets.items():
        for ref, pin in members:
            pins = by_ref[ref]
            hits = [p for p in pins if p["number"] == pin] or [p for p in pins if p["name"] == pin]
            if not hits:
                raise KeyError("%s has no pin %r (net %s)" % (ref, pin, net))
            for p in hits:
                old = result[ref].get(p["number"])
                if old and old != net:
                    raise ValueError("%s pin %s on both %s and %s" % (ref, p["number"], old, net))
                result[ref][p["number"]] = net
    return result


def layout(items):
    """Shelf-pack each region's items left to right, top to bottom."""
    by_region = {}
    for region, item in items:
        by_region.setdefault(region, []).append(item)
    for region, members in by_region.items():
        x0, y0, x1, y1 = REGIONS[region]
        cursor_x, row_top, row_h = x0 + GAP, y0 + 10.16, 0.0
        for item in members:
            if cursor_x + item.width > x1 - GAP and cursor_x > x0 + GAP:
                cursor_x, row_top, row_h = x0 + GAP, row_top + row_h + GAP, 0.0
            item.x = snap_up(cursor_x - item.rel_box[0])
            item.y = snap_up(row_top - item.rel_box[1])
            right = item.x + item.rel_box[2]
            bottom = item.y + item.rel_box[3]
            if bottom > y1:
                raise ValueError("region %s overflows at %s" % (region, item.ref))
            cursor_x = right + GAP
            row_h = max(row_h, bottom - row_top)


# ------------------------------------------------------------- writers
def lib_symbols_node(placed):
    node = ["lib_symbols"]
    seen = set()
    for item in placed:
        if item.lib_id in seen:
            continue
        seen.add(item.lib_id)
        sym = copy.deepcopy(item.symbol)
        sym[1] = q(item.lib_id)
        node.append(sym)
    return node


def instance_node(item, root_uuid):
    part = item.part
    in_bom = "yes" if (part is None or part.in_bom) else "no"
    dnp = "yes" if (part and part.fields.get("DNP")) else "no"
    node = ["symbol", ["lib_id", q(item.lib_id)], ["at", num(item.x), num(item.y), "0"],
            ["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", in_bom],
            ["on_board", "yes"], ["dnp", dnp], ["uuid", uid("sym/" + item.ref)]]
    values = {"Reference": item.ref, "Value": item.value}
    if part:
        values["Footprint"] = part.footprint
        values["Description"] = part.fields.get("Description", "")
    for prop in sexpr.find_all(item.symbol, "property"):
        name = str(prop[1])
        if name.startswith("ki_"):     # library-only (keywords, footprint filters)
            continue
        new = copy.deepcopy(prop)
        if name in values:
            new[2] = q(values.pop(name))
        at = sexpr.find(new, "at")
        at[1] = num(item.x + float(at[1]))
        at[2] = num(item.y - float(at[2]))
        if name not in ("Reference", "Value"):
            _set_hidden(new)
        node.append(new)
    if part:
        for name, value in part.fields.items():
            if name == "Description":
                continue
            node.append(["property", q(name), q(str(value)),
                         ["at", num(item.x), num(item.y), "0"], ["hide", "yes"],
                         ["effects", font()]])
    for number in sorted({p["number"] for p in item.pins}, key=_pin_sort):
        node.append(["pin", q(number), ["uuid", uid("pin/%s/%s" % (item.ref, number))]])
    node.append(["instances", ["project", q(PROJECT),
                               ["path", q("/" + root_uuid),
                                ["reference", q(item.ref)], ["unit", "1"]]]])
    return node


def _pin_sort(number):
    return (0, int(number)) if number.isdigit() else (1, number)


def _set_hidden(prop):
    for child in prop:
        if isinstance(child, list) and child and child[0] == "hide":
            child[1:] = ["yes"]
            return
    idx = next(i for i, c in enumerate(prop) if isinstance(c, list) and c[0] == "at")
    prop.insert(idx + 1, ["hide", "yes"])


def connection_nodes(item):
    nodes = []
    for px, py, angle, net, numbers in item.connection_points():
        sx, sy = item.x + px, item.y + py
        key = "%s/%s" % (item.ref, numbers[0])
        if net is None:
            nodes.append(["no_connect", ["at", num(sx), num(sy)], ["uuid", uid("nc/" + key)]])
            continue
        dx, dy = outward(angle)
        ex, ey = sx + dx * STUB, sy + dy * STUB
        nodes.append(["wire", ["pts", ["xy", num(sx), num(sy)], ["xy", num(ex), num(ey)]],
                      ["stroke", ["width", "0"], ["type", "default"]],
                      ["uuid", uid("wire/" + key)]])
        lab_angle, justify = label_pose((dx, dy))
        nodes.append(["label", q(net), ["at", num(ex), num(ey), str(lab_angle)],
                      ["effects", font(), ["justify", justify, "bottom"]],
                      ["uuid", uid("label/" + key)]])
    return nodes


def region_nodes():
    nodes = []
    for name, (x0, y0, x1, y1) in REGIONS.items():
        nodes.append(["rectangle", ["start", num(x0), num(y0)], ["end", num(x1), num(y1)],
                      ["stroke", ["width", "0.254"], ["type", "dash"]],
                      ["fill", ["type", "none"]], ["uuid", uid("region/" + name)]])
        nodes.append(["text", q(name), ["exclude_from_sim", "no"],
                      ["at", num(x0 + 2.54), num(y0 + 6.35), "0"],
                      ["effects", font(3.81, bold=True), ["justify", "left", "bottom"]],
                      ["uuid", uid("title/" + name)]])
    return nodes


def build_schematic():
    pin_nets = resolve_pins(circuit.PARTS, circuit.NETS)
    items = []
    for part in circuit.PARTS:
        items.append((part.region, Placed(part.ref, part.lib_id, part.value,
                                          pin_nets[part.ref], part)))
    for i, net in enumerate(circuit.POWER_FLAGS, start=1):
        items.append(("Power", Placed("#FLG%02d" % i, "power:PWR_FLAG", "PWR_FLAG",
                                      {"1": net})))
    layout(items)
    placed = [item for _, item in items]
    root_uuid = str(uid("root"))

    tree = ["kicad_sch", ["version", "20250610"], ["generator", q("eeschema")],
            ["generator_version", q("9.99")], ["uuid", q(root_uuid)], ["paper", q("A2")],
            ["title_block", ["title", q("paraIntercom")], ["date", q("2026-12-20")],
             ["rev", q("1.0")], ["company", q("paraIntercom")],
             ["comment", "1", q("Generated by hardware/tools/gen_schematic.py from circuit.py"
                                " — edit circuit.py, not this file")]],
            lib_symbols_node(placed)]
    tree += region_nodes()
    for item in placed:
        tree += connection_nodes(item)
    for item in placed:
        tree.append(instance_node(item, root_uuid))
    tree.append(["sheet_instances", ["path", q("/"), ["page", q("1")]]])
    tree.append(["embedded_fonts", "no"])
    return tree, root_uuid


def write_project(root_uuid):
    base = {
        "bus_width": 12, "clearance": 0.2, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
        "diff_pair_width": 0.2, "line_style": 0, "microvia_diameter": 0.3,
        "microvia_drill": 0.1, "pcb_color": "rgba(0, 0, 0, 0.000)",
        "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.2,
        "via_diameter": 0.6, "via_drill": 0.3, "wire_width": 6,
    }
    classes = [dict(base, name="Default", priority=2147483647),
               dict(base, name="Power", priority=0, track_width=0.6)]
    project = {
        "meta": {"filename": "paraIntercom.kicad_pro", "version": 3},
        "net_settings": {
            "classes": classes,
            "meta": {"version": 4},
            "net_colors": None,
            "netclass_assignments": None,
            "netclass_patterns": [{"netclass": "Power", "pattern": "/" + n} for n in POWER_NETS],
        },
        "sheets": [[root_uuid, "Root"]],
        "text_variables": {},
    }
    # Keep what KiCad added (board design rules saved by gen_pcb.py, etc.).
    if os.path.exists(PRO_PATH):
        with open(PRO_PATH, encoding="utf-8") as f:
            existing = json.load(f)
        existing.update(project)
        project = existing
    with open(PRO_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(project, f, indent=2)
        f.write("\n")


def write_pins_h():
    lines = ["/* ESP32-S3 GPIO assignment for the paraIntercom board.",
             " * Generated by hardware/tools/gen_schematic.py from circuit.GPIO;",
             " * tests/hardware/test_schematic.py checks it against the schematic. */",
             "#pragma once", "", '#include "driver/gpio.h"', ""]
    for net, gpio in sorted(circuit.GPIO.items(), key=lambda kv: kv[1]):
        lines.append("#define PIN_%-12s GPIO_NUM_%d" % (net, gpio))
    os.makedirs(os.path.dirname(PINS_H_PATH), exist_ok=True)
    with open(PINS_H_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main():
    tree, root_uuid = build_schematic()
    with open(SCH_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(sexpr.dumps(tree) + "\n")
    subprocess.run([find_tools()["kicad_cli"], "sch", "upgrade", "--force", SCH_PATH],
                   check=True, capture_output=True, text=True)
    write_project(root_uuid)
    write_pins_h()
    print("wrote", os.path.relpath(SCH_PATH, ROOT), os.path.relpath(PRO_PATH, ROOT),
          os.path.relpath(PINS_H_PATH, ROOT))


if __name__ == "__main__":
    main()
