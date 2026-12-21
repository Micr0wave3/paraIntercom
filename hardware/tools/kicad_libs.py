"""Load KiCad library symbols (stock libraries and the project library).

load_symbol("Lib:Name") returns the symbol node with any `extends` resolved:
the parent's graphic/pin units are copied (renamed to the child) and the
child's properties override the parent's. symbol_pins(symbol) lists pins.
"""
import copy
import os

import sexpr

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_LIB_DIR = os.path.join(HERE, "..", "kicad", "lib")
PROJECT_NICKNAME = "paraIntercom"

_lib_cache = {}


def _kicad_symbol_dir():
    kicad_bin = os.environ.get("KICAD_BIN", r"C:\Program Files\KiCad\10.0\bin")
    return os.path.normpath(os.path.join(kicad_bin, "..", "share", "kicad", "symbols"))


def _lib_path(lib):
    if lib == PROJECT_NICKNAME:
        return os.path.normpath(os.path.join(PROJECT_LIB_DIR, lib + ".kicad_sym"))
    return os.path.join(_kicad_symbol_dir(), lib + ".kicad_sym")


def _library(lib):
    if lib not in _lib_cache:
        with open(_lib_path(lib), encoding="utf-8") as f:
            tree = sexpr.parse(f.read())
        _lib_cache[lib] = {str(s[1]): s for s in sexpr.find_all(tree, "symbol")}
    return _lib_cache[lib]


def _rename_units(node, old, new):
    for child in node:
        if isinstance(child, list) and child and child[0] == "symbol":
            unit_name = str(child[1])
            if unit_name.startswith(old + "_"):
                child[1] = sexpr.QStr(new + unit_name[len(old):])


def load_symbol(lib_id):
    lib, name = lib_id.split(":", 1)
    symbols = _library(lib)
    if name not in symbols:
        raise KeyError("symbol %s not found in %s" % (name, _lib_path(lib)))
    sym = copy.deepcopy(symbols[name])
    extends = sexpr.find(sym, "extends")
    if not extends:
        return sym
    parent = load_symbol("%s:%s" % (lib, extends[1]))
    parent_name = str(parent[1])
    child_props = {str(p[1]): p for p in sexpr.find_all(sym, "property")}
    merged = [sym[0], sym[1]]
    for item in parent[2:]:
        if isinstance(item, list) and item and item[0] == "property":
            key = str(item[1])
            merged.append(child_props.pop(key, item))
        elif isinstance(item, list) and item and item[0] == "symbol":
            unit = copy.deepcopy(item)
            _rename_units([unit], parent_name, name)
            merged.append(unit)
        else:
            merged.append(copy.deepcopy(item))
    # child-only properties go after the inherited ones
    insert_at = max(i for i, x in enumerate(merged)
                    if isinstance(x, list) and x and x[0] == "property") + 1
    for prop in child_props.values():
        merged.insert(insert_at, prop)
        insert_at += 1
    return merged


def symbol_pins(sym):
    """[{number, name, type, x, y, angle, length, hidden}] for unit 1 / body style 1.

    x, y are the pin's connection point in symbol coordinates (Y up);
    angle points from the connection point toward the symbol body.
    """
    pins = []
    for unit in sexpr.find_all(sym, "symbol"):
        parts = str(unit[1]).rsplit("_", 2)
        unit_no, style = int(parts[-2]), int(parts[-1])
        if unit_no not in (0, 1) or style not in (0, 1):
            continue
        for pin in sexpr.find_all(unit, "pin"):
            at = sexpr.find(pin, "at")
            hide = sexpr.find(pin, "hide")
            pins.append({
                "number": str(sexpr.find(pin, "number")[1]),
                "name": str(sexpr.find(pin, "name")[1]),
                "type": str(pin[1]),
                "x": float(at[1]),
                "y": float(at[2]),
                "angle": int(float(at[3])) if len(at) > 3 else 0,
                "length": float(sexpr.find(pin, "length")[1]),
                "hidden": bool(hide and (len(hide) < 2 or hide[1] == "yes")) or "hide" in pin,
            })
    return pins


def symbol_bbox(sym):
    """(xmin, ymin, xmax, ymax) in symbol coordinates (Y up) of pins and body graphics."""
    xs, ys = [], []
    for unit in sexpr.find_all(sym, "symbol"):
        for item in unit[2:]:
            if not isinstance(item, list) or not item:
                continue
            if item[0] == "rectangle":
                for key in ("start", "end"):
                    p = sexpr.find(item, key)
                    xs.append(float(p[1]))
                    ys.append(float(p[2]))
            elif item[0] in ("polyline", "bezier"):
                for xy in sexpr.find_all(sexpr.find(item, "pts"), "xy"):
                    xs.append(float(xy[1]))
                    ys.append(float(xy[2]))
            elif item[0] == "circle":
                c = sexpr.find(item, "center")
                r = float(sexpr.find(item, "radius")[1])
                xs += [float(c[1]) - r, float(c[1]) + r]
                ys += [float(c[2]) - r, float(c[2]) + r]
    for pin in symbol_pins(sym):
        xs.append(pin["x"])
        ys.append(pin["y"])
    if not xs:
        return (-1.27, -1.27, 1.27, 1.27)
    return (min(xs), min(ys), max(xs), max(ys))
