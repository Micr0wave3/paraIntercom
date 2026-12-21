"""Fabrication outputs and board geometry for the case.

    python hardware/tools/export_fab.py

Re-runs itself under KiCad's Python (pcbnew reads the courtyards), then writes
  hardware/fab/paraIntercom-gerbers.zip   Gerbers (Cu, mask, silk, paste,
                                           edge) + Excellon drill file
  hardware/fab/paraIntercom-schematic.pdf
  hardware/fab/render-top.png, render-bottom.png
  hardware/fab/paraIntercom.step          board with 3D models
  hardware/mech/board.json                outline, holes, every part's
                                           position, courtyard box and height
Run after gen_pcb.py and route.py.
"""
import json
import os
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from check_env import find_tools  # noqa: E402

KICAD_DIR = os.path.join(ROOT, "hardware", "kicad")
PCB = os.path.join(KICAD_DIR, "paraIntercom.kicad_pcb")
SCH = os.path.join(KICAD_DIR, "paraIntercom.kicad_sch")
FAB = os.path.join(ROOT, "hardware", "fab")
BOARD_JSON = os.path.join(ROOT, "hardware", "mech", "board.json")

GERBER_LAYERS = ("F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,"
                 "F.Paste,B.Paste,Edge.Cuts")
PCB_THICKNESS = 1.6
CASE_OFFSET = [3, 62]          # case(x, y) = PCB(x + 3, y + 62)
Z_TOP = 10.0                   # F.Cu surface depth in the case


def cli(*args):
    result = subprocess.run([find_tools()["kicad_cli"]] + list(args),
                            capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit("kicad-cli %s failed:\n%s%s" % (" ".join(args[:3]), result.stdout, result.stderr))


def export_gerbers():
    with tempfile.TemporaryDirectory() as tmp:
        cli("pcb", "export", "gerbers", "--layers", GERBER_LAYERS, "-o", tmp + os.sep, PCB)
        cli("pcb", "export", "drill", "--format", "excellon", "-o", tmp + os.sep, PCB)
        out = os.path.join(FAB, "paraIntercom-gerbers.zip")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for name in sorted(os.listdir(tmp)):
                z.write(os.path.join(tmp, name), name)


def export_docs():
    cli("sch", "export", "pdf", "-o", os.path.join(FAB, "paraIntercom-schematic.pdf"), SCH)
    for side in ("top", "bottom"):
        cli("pcb", "render", "--side", side, "--width", "1400", "--height", "1500",
            "--quality", "basic", "-o", os.path.join(FAB, "render-%s.png" % side), PCB)
    cli("pcb", "export", "step", "--force", "--subst-models", "--no-dnp",
        "-o", os.path.join(FAB, "paraIntercom.step"), PCB)


def r2(v):
    return round(v, 3)


def courtyard_box(fp, layer):
    """Bounding box (mm) of the courtyard drawing's centre lines on `layer`
    (pcbnew's cached courtyard polygon is inflated by the line width)."""
    import pcbnew

    pts = []
    for item in fp.GraphicalItems():
        if item.GetLayer() != layer or not isinstance(item, pcbnew.PCB_SHAPE):
            continue
        shape = item.GetShape()
        if shape == pcbnew.SHAPE_T_CIRCLE:
            c, r = item.GetCenter(), item.GetRadius()
            pts += [(c.x - r, c.y - r), (c.x + r, c.y + r)]
        elif shape == pcbnew.SHAPE_T_POLY:
            for corner in item.GetCorners():
                pts.append((corner.x, corner.y))
        else:                                  # segment, rectangle, arc
            for p in (item.GetStart(), item.GetEnd()):
                pts.append((p.x, p.y))
            if shape == pcbnew.SHAPE_T_RECTANGLE:
                for corner in item.GetCorners():
                    pts.append((corner.x, corner.y))
    xs, ys = [pcbnew.ToMM(p[0]) for p in pts], [pcbnew.ToMM(p[1]) for p in pts]
    return [r2(min(xs)), r2(min(ys)), r2(max(xs)), r2(max(ys))]


def board_geometry():
    import pcbnew

    import placement

    board = pcbnew.LoadBoard(PCB)
    mm = pcbnew.ToMM
    holes, parts = [], []
    for fp in board.GetFootprints():
        pos = fp.GetPosition()
        if fp.GetFPID().GetLibNickname() == "MountingHole":
            pad = next(p for p in fp.Pads() if p.HasHole() and p.GetDrillSize().x > pcbnew.FromMM(1))
            holes.append([r2(mm(pos.x)), r2(mm(pos.y)), r2(mm(pad.GetDrillSize().x))])
            continue
        ref = fp.GetReference()
        side = "B" if fp.GetLayer() == pcbnew.B_Cu else "F"
        parts.append({
            "ref": ref, "side": side, "x": r2(mm(pos.x)), "y": r2(mm(pos.y)),
            "rot": r2(fp.GetOrientationDegrees() % 360),
            "bbox": courtyard_box(fp, pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd),
            "height": placement.HEIGHT[ref],
        })
    cx, cy, r = placement.SPEAKER_CUTOUT
    data = {
        "pcb": {"w": placement.BOARD_W, "h": placement.BOARD_H, "t": PCB_THICKNESS,
                "case_offset": CASE_OFFSET, "z_top": Z_TOP,
                "chamfer": [list(p) for p in placement.CHAMFER],
                "cutout": {"x": cx, "y": cy, "d": 2 * r}},
        "holes": sorted(holes),
        "parts": sorted(parts, key=lambda p: p["ref"]),
        "keepouts": [list(k) for k in placement.KEEPOUTS],
    }
    os.makedirs(os.path.dirname(BOARD_JSON), exist_ok=True)
    with open(BOARD_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=1)
        f.write("\n")


def main():
    try:
        import pcbnew  # noqa: F401
    except ImportError:
        python = find_tools()["kicad_python"]
        sys.exit(subprocess.call([python, os.path.abspath(__file__)] + sys.argv[1:]))
    os.makedirs(FAB, exist_ok=True)
    board_geometry()
    export_gerbers()
    export_docs()
    print("wrote hardware/fab and", os.path.relpath(BOARD_JSON, ROOT))


if __name__ == "__main__":
    main()
