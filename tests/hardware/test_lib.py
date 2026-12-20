import os
import subprocess

import sexpr
from tools.check_env import find_tools

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LIB = os.path.join(ROOT, "hardware", "kicad", "lib")
SYM = os.path.join(LIB, "paraIntercom.kicad_sym")
FP = os.path.join(LIB, "paraIntercom.pretty", "SW_MX_Hotswap_Kailh_1.00u.kicad_mod")


def read(path):
    with open(path, encoding="utf-8") as f:
        return sexpr.parse(f.read())


def pins(symbol_name):
    lib = read(SYM)
    sym = next(s for s in sexpr.find_all(lib, "symbol") if s[1] == symbol_name)
    out = {}
    for unit in sexpr.find_all(sym, "symbol"):
        for pin in sexpr.find_all(unit, "pin"):
            out[sexpr.find(pin, "number")[1]] = (sexpr.find(pin, "name")[1], pin[1])
    return sym, out


def names(p):
    return {n for n, _ in p.values()}


def test_sexpr_roundtrip():
    text = '(a "b c" (d 1.5 -2) (e "q\\"x" ()) f)'
    tree = sexpr.parse(text)
    assert tree == ["a", "b c", ["d", "1.5", "-2"], ["e", 'q"x', []], "f"]
    assert sexpr.parse(sexpr.dumps(tree)) == tree
    assert sexpr.find(tree, "d") == ["d", "1.5", "-2"]
    assert len(sexpr.find_all(tree, "e")) == 1


def test_symbols_have_named_pins():
    sym, p = pins("TP4056")
    assert names(p) == {"TEMP", "PROG", "GND", "VCC", "BAT", "STDBY", "CHRG", "CE", "EP"}
    assert p["9"][0] == "EP" and p["3"][0] == "GND" and p["4"][1] == "power_in"
    assert [sexpr.find(sym, "property")[1]] == ["Reference"]
    fp = [x for x in sexpr.find_all(sym, "property") if x[1] == "Footprint"][0][2]
    assert fp.startswith("Package_SO:SOIC-8-1EP")
    assert pins("NS4168")[0] and [x for x in sexpr.find_all(pins("NS4168")[0], "property") if x[1] == "Footprint"][0][2] == fp

    _, p = pins("FS8205A")
    assert {"D", "S1", "G1", "G2", "S2"} <= names(p)
    assert [p[str(i)][0] for i in range(1, 9)] == ["D", "S1", "S1", "G1", "G2", "S2", "S2", "D"]

    _, p = pins("NS4168")
    assert names(p) == {"CTRL", "LRCLK", "BCLK", "SDATA", "VDD", "GND", "VOP", "VON", "EP"}
    assert p["9"] == ("EP", "power_in")
    assert p["6"][0] == "VDD" and p["6"][1] == "power_in"
    assert p["7"][1] == "power_in" and p["8"][0] == "VOP" and p["5"][0] == "VON"


def pads():
    fp = read(FP)
    out = []
    for pad in sexpr.find_all(fp, "pad"):
        at = [float(v) for v in sexpr.find(pad, "at")[1:3]]
        size = [float(v) for v in sexpr.find(pad, "size")[1:3]]
        drill = sexpr.find(pad, "drill")
        layers = sexpr.find(pad, "layers")[1:]
        out.append((pad[1], pad[2], at, size, float(drill[1]) if drill else None, layers))
    return out


def test_hotswap_footprint():
    ps = pads()
    smd = [p for p in ps if p[1] == "smd"]
    assert len(smd) == 2
    for p in smd:
        assert p[5] == ["B.Cu"] or p[5][0] == "B.Cu"
        assert p[3] == [2.55, 2.5]
    assert sorted(p[2] for p in smd) == [[-7.085, -2.54], [5.842, -5.08]]
    npth = [(p[2], p[4]) for p in ps if p[1] == "np_thru_hole"]
    assert ([0.0, 0.0], 4.0) in npth
    assert ([-3.81, -2.54], 3.0) in npth
    assert ([2.54, -5.08], 3.0) in npth
    assert ([5.08, 0.0], 1.75) in npth and ([-5.08, 0.0], 1.75) in npth
    assert len(npth) == 5


def test_kicad_cli_reads_libs(tmp_path):
    cli = find_tools()["kicad_cli"]
    r = subprocess.run([cli, "sym", "export", "svg", SYM, "-o", str(tmp_path)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert len(list(tmp_path.glob("*.svg"))) == 3
    out2 = tmp_path / "fp"
    out2.mkdir()
    r = subprocess.run([cli, "fp", "export", "svg", os.path.dirname(FP), "-o", str(out2)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert len(list(out2.glob("*.svg"))) == 1
    assert "Error" not in r.stdout + r.stderr and "arning" not in r.stdout + r.stderr
