"""Netlist access for schematic tests, via `kicad-cli sch export netlist`.

export_netlist(sch_path) returns a dict {(ref, pin_number): net_name}. Net
names have KiCad's root-sheet "/" prefix removed. The returned object also
carries `.functions` {(ref, pin_number): pin name} and `.components`
{ref: {"value", "footprint", "fields": {...}, "dnp", "in_bom"}}.
pin_function(ref, pin_number) answers from the most recent export.
"""
import os
import subprocess
import tempfile

import sexpr
from check_env import find_tools


class Netlist(dict):
    def __init__(self):
        super().__init__()
        self.functions = {}
        self.components = {}

    def nets(self):
        """{net_name: [(ref, pin_number), ...]}"""
        out = {}
        for key, net in self.items():
            out.setdefault(net, []).append(key)
        return out


_last = None


def _text(node, head, default=""):
    found = sexpr.find(node, head)
    return str(found[1]) if found and len(found) > 1 else default


def export_netlist(sch_path):
    global _last
    cli = find_tools()["kicad_cli"]
    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, "out.net")
        result = subprocess.run(
            [cli, "sch", "export", "netlist", "--format", "kicadsexpr",
             "-o", out_path, sch_path],
            capture_output=True, text=True)
        if result.returncode != 0 or not os.path.exists(out_path):
            raise RuntimeError("netlist export failed:\n" + result.stdout + result.stderr)
        with open(out_path, encoding="utf-8") as f:
            tree = sexpr.parse(f.read())

    netlist = Netlist()
    for comp in sexpr.find_all(sexpr.find(tree, "components"), "comp"):
        ref = _text(comp, "ref")
        fields = {}
        fields_node = sexpr.find(comp, "fields")
        if fields_node:
            for field in sexpr.find_all(fields_node, "field"):
                name = _text(field, "name")
                value = field[2] if len(field) > 2 and isinstance(field[2], str) else ""
                fields[name] = str(value)
        props = {_text(p, "name"): _text(p, "value") for p in sexpr.find_all(comp, "property")}
        netlist.components[ref] = {
            "value": _text(comp, "value"),
            "footprint": _text(comp, "footprint"),
            "description": _text(comp, "description"),
            "fields": fields,
            "dnp": "dnp" in props,
            "in_bom": "exclude_from_bom" not in props,
        }
    for net in sexpr.find_all(sexpr.find(tree, "nets"), "net"):
        name = _text(net, "name")
        if name.startswith("/"):
            name = name[1:]
        for node in sexpr.find_all(net, "node"):
            key = (_text(node, "ref"), _text(node, "pin"))
            netlist[key] = name
            function = _text(node, "pinfunction")
            # KiCad 10 reports pin names as "<name>_<number>"; keep the name.
            suffix = "_" + key[1]
            if function.endswith(suffix):
                function = function[:-len(suffix)]
            netlist.functions[key] = function
    _last = netlist
    return netlist


def pin_function(ref, pin_number):
    if _last is None:
        raise RuntimeError("call export_netlist() first")
    return _last.functions.get((ref, str(pin_number)), "")
