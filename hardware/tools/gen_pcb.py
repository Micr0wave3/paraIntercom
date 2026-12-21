"""Build the unrouted paraIntercom PCB from the schematic netlist.

Run with KiCad's Python (it needs pcbnew):
    "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" hardware/tools/gen_pcb.py
then route it with hardware/tools/route.py.

Creates hardware/kicad/paraIntercom.kicad_pcb: outline with the chamfer and
speaker cutout, design rules, every footprint from the netlist placed per
placement.py and linked to its symbol (path, sheet, fields, DNP / BOM flags),
nets, M3 mounting holes, the antenna rule area, GND zones on both layers,
locked neck-down stubs where 0.6 mm power tracks can't reach fine-pitch pads,
and silkscreen.
"""
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import pcbnew  # noqa: E402

import circuit  # noqa: E402
import placement  # noqa: E402
import sexpr  # noqa: E402
from check_env import find_tools  # noqa: E402

KICAD_DIR = os.path.join(ROOT, "hardware", "kicad")
SCH = os.path.join(KICAD_DIR, "paraIntercom.kicad_sch")
PCB = os.path.join(KICAD_DIR, "paraIntercom.kicad_pcb")
PROJECT_FP_LIB = os.path.join(KICAD_DIR, "lib", "paraIntercom.pretty")
HOLE_FP = "MountingHole:MountingHole_3.2mm_M3_Pad_Via"

MM = pcbnew.FromMM


def V(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


# ------------------------------------------------------------- netlist
def read_netlist():
    """[(ref, value, footprint, path, sheetname, sheetfile, fields, dnp, in_bom)], {net: [(ref, pin)]}"""
    cli = find_tools()["kicad_cli"]
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "board.net")
        subprocess.run([cli, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out, SCH],
                       check=True, capture_output=True, text=True)
        with open(out, encoding="utf-8") as f:
            tree = sexpr.parse(f.read())

    def text(node, head):
        found = sexpr.find(node, head)
        return str(found[1]) if found and len(found) > 1 else ""

    comps = []
    for comp in sexpr.find_all(sexpr.find(tree, "components"), "comp"):
        props = {text(p, "name"): text(p, "value") for p in sexpr.find_all(comp, "property")}
        fields = {}
        node = sexpr.find(comp, "fields")
        for field in sexpr.find_all(node, "field") if node else []:
            fields[text(field, "name")] = str(field[2]) if len(field) > 2 else ""
        sheet = sexpr.find(comp, "sheetpath")
        path = text(sheet, "tstamps") + text(comp, "tstamps")
        comps.append(dict(ref=text(comp, "ref"), value=text(comp, "value"),
                          footprint=text(comp, "footprint"), path=path,
                          sheetname=props.get("Sheetname", ""), sheetfile=props.get("Sheetfile", ""),
                          fields=fields, dnp="dnp" in props, in_bom="exclude_from_bom" not in props))
    nets = {}
    for net in sexpr.find_all(sexpr.find(tree, "nets"), "net"):
        nets[text(net, "name")] = [(text(n, "ref"), text(n, "pin"))
                                   for n in sexpr.find_all(net, "node")]
    return comps, nets


# ---------------------------------------------------------- footprints
def load_footprint(fpid):
    lib, name = fpid.split(":", 1)
    if lib == "paraIntercom":
        path = PROJECT_FP_LIB
    else:
        kicad_bin = os.path.dirname(find_tools()["kicad_cli"])
        path = os.path.join(kicad_bin, "..", "share", "kicad", "footprints", lib + ".pretty")
    fp = pcbnew.FootprintLoad(os.path.normpath(path), name)
    if fp is None:
        raise RuntimeError("footprint not found: " + fpid)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def place(fp, x, y, rot, side):
    """B-side parts are mirrored left-right (x -> -x) and then rotated by
    `rot`, i.e. `rot` is the orientation as seen through the board from the
    front. KiCad stores flipped footprints mirrored top-bottom, and a
    top-bottom mirror followed by 180 degrees is the left-right mirror."""
    fp.SetPosition(V(x, y))
    if side == "B":
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        rot += 180
    fp.SetOrientationDegrees(rot)


MIN_DRILL, VIA_PAD = 0.3, 0.6


def enlarge_small_vias(fp):
    """Stock thermal-via footprints use 0.2 mm drills; standard 2-layer
    fabrication needs 0.3 mm. Enlarge those via pads to 0.3 / 0.6 mm."""
    for pad in fp.Pads():
        if pad.HasHole() and pcbnew.ToMM(pad.GetDrillSize().x) < MIN_DRILL - 1e-6:
            pad.SetDrillSize(pcbnew.VECTOR2I(MM(MIN_DRILL), MM(MIN_DRILL)))
            size = max(pcbnew.ToMM(pad.GetSize(pcbnew.F_Cu).x), VIA_PAD)
            pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(size), MM(size)))


KEEP_FIELDS = ("Reference", "Value", "Footprint", "Datasheet", "Description")


def set_fields(fp, c):
    """Copy the schematic's fields and attributes onto a footprint: extra
    fields the schematic no longer has are removed, all but Reference and
    Value hidden."""
    for name, value in c["fields"].items():
        if name != "Footprint":
            fp.SetField(name, value)
    for field in list(fp.GetFields()):
        name = field.GetName()
        if name not in KEEP_FIELDS and name not in c["fields"]:
            fp.Remove(field)
        elif name not in ("Reference", "Value"):
            field.SetVisible(False)
    fp.SetDNP(c["dnp"])
    fp.SetExcludedFromBOM(not c["in_bom"])


def sync_fields():
    """Update an existing (routed) board's footprint fields from the
    schematic without touching placement or copper. pcbnew cannot edit the
    fields of a loaded board (its field accessors come back untyped), so the
    property nodes are edited in the file and pcbnew then re-saves it."""
    import copy
    import uuid

    comps, _ = read_netlist()
    by_ref = {c["ref"]: c for c in comps}
    schematic_names = set().union(*(c["fields"] for c in comps))
    with open(PCB, encoding="utf-8") as f:
        tree = sexpr.parse(f.read())
    for fp in sexpr.find_all(tree, "footprint"):
        props = sexpr.find_all(fp, "property")
        ref = next(p[2] for p in props if p[1] == "Reference")
        if ref not in by_ref:
            continue                               # mounting holes
        wanted = {k: v for k, v in by_ref[ref]["fields"].items() if k != "Footprint"}
        template = next(p for p in props if p[1] == "Datasheet")
        for prop in props:
            name = prop[1]
            if name in wanted:
                prop[2] = sexpr.QStr(wanted.pop(name))
            elif name in schematic_names and name not in KEEP_FIELDS:
                fp.remove(prop)                    # dropped from this symbol
        for name, value in wanted.items():
            prop = copy.deepcopy(template)
            prop[1], prop[2] = sexpr.QStr(name), sexpr.QStr(value)
            for node in sexpr.find_all(prop, "uuid"):
                node[1] = sexpr.QStr(str(uuid.uuid4()))
            fp.insert(fp.index(template) + 1, prop)
    with open(PCB, "w", encoding="utf-8", newline="\n") as f:
        f.write(sexpr.dumps(tree) + "\n")
    board = pcbnew.LoadBoard(PCB)                  # normalise the formatting
    pcbnew.SaveBoard(PCB, board)
    print("synced fields of", len(comps), "parts into", os.path.relpath(PCB, ROOT))


def add_parts(board, comps):
    sides = {p.ref: p.side for p in circuit.PARTS}
    fps = {}
    for c in comps:
        ref = c["ref"]
        if ref not in placement.PLACEMENT:
            raise KeyError("no placement for " + ref)
        x, y, rot, side = placement.PLACEMENT[ref]
        if side != sides[ref]:
            raise ValueError("%s: placement side %s but circuit side %s" % (ref, side, sides[ref]))
        fp = load_footprint(c["footprint"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        fp.SetSheetname(c["sheetname"])
        fp.SetSheetfile(c["sheetfile"])
        set_fields(fp, c)
        enlarge_small_vias(fp)
        board.Add(fp)                  # Flip() needs the board (layer stack)
        place(fp, x, y, rot, side)
        fps[ref] = fp
    for i, (x, y) in enumerate(placement.MOUNTING_HOLES, start=1):
        fp = load_footprint(HOLE_FP)
        fp.SetReference("H%d" % i)
        fp.SetValue("M3")
        fp.SetBoardOnly(True)
        fp.SetExcludedFromBOM(True)
        fp.SetExcludedFromPosFiles(True)
        board.Add(fp)
        place(fp, x, y, 0, "F")
    return fps


def add_nets(board, fps, nets):
    infos = {}
    for name, nodes in nets.items():
        info = pcbnew.NETINFO_ITEM(board, name)
        board.Add(info)
        infos[name] = info
        for ref, pin in nodes:
            pads = [p for p in fps[ref].Pads() if p.GetNumber() == pin]
            if not pads:
                raise KeyError("%s has no pad %s (net %s)" % (ref, pin, name))
            for pad in pads:
                pad.SetNet(info)
    return infos


# ----------------------------------------------------- board geometry
def outline_points():
    (cx0, cy0), (cx1, cy1) = placement.CHAMFER
    return [(0, 0), (placement.BOARD_W, 0), (cx0, cy0), (cx1, cy1), (0, placement.BOARD_H)]


def add_outline(board):
    pts = outline_points()
    for a, b in zip(pts, pts[1:] + pts[:1]):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetStart(V(*a))
        seg.SetEnd(V(*b))
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(MM(0.1))
        board.Add(seg)
    cx, cy, r = placement.SPEAKER_CUTOUT
    circle = pcbnew.PCB_SHAPE(board)
    circle.SetShape(pcbnew.SHAPE_T_CIRCLE)
    circle.SetCenter(V(cx, cy))
    circle.SetEnd(V(cx + r, cy))
    circle.SetLayer(pcbnew.Edge_Cuts)
    circle.SetWidth(MM(0.1))
    board.Add(circle)


def set_rules(board):
    ds = board.GetDesignSettings()
    for attr, value in (("m_TrackMinWidth", 0.2), ("m_MinClearance", 0.2),
                        ("m_ViasMinSize", 0.6), ("m_MinThroughDrill", 0.3),
                        ("m_CopperEdgeClearance", 0.5), ("m_HoleClearance", 0.25),
                        ("m_HoleToHoleMin", 0.25)):
        setattr(ds, attr, MM(value))
    # Every GND pad also has a routed track (route.py), so a thermal relief
    # with a single spoke is enough; KiCad's default asks for two.
    ds.m_MinResolvedSpokes = 1


def copper_layers():
    layers = pcbnew.LSET()
    layers.AddLayer(pcbnew.F_Cu)
    layers.AddLayer(pcbnew.B_Cu)
    return layers


def add_zones(board, gnd):
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone = pcbnew.ZONE(board)
        zone.SetLayer(layer)
        zone.SetNet(gnd)
        zone.SetZoneName("GND")
        zone.SetLocalClearance(MM(0.3))
        zone.SetMinThickness(MM(0.25))
        zone.SetThermalReliefGap(MM(0.3))
        zone.SetThermalReliefSpokeWidth(MM(0.5))
        zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        zone.SetAssignedPriority(0)
        outline = zone.Outline()
        outline.NewOutline()
        for x, y in outline_points():
            outline.Append(MM(x), MM(y))
        board.Add(zone)

    x0, y0, x1, y1 = placement.ANTENNA_KEEPOUT
    area = pcbnew.ZONE(board)
    area.SetIsRuleArea(True)
    area.SetZoneName("Antenna keep-out")
    area.SetLayerSet(copper_layers())
    area.SetDoNotAllowTracks(True)
    area.SetDoNotAllowVias(True)
    area.SetDoNotAllowZoneFills(True)
    area.SetDoNotAllowPads(False)
    area.SetDoNotAllowFootprints(False)
    outline = area.Outline()
    outline.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        outline.Append(MM(x), MM(y))
    board.Add(area)


def add_track(board, net, a, b, width):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(V(*a))
    track.SetEnd(V(*b))
    track.SetWidth(MM(width))
    track.SetLayer(pcbnew.F_Cu)
    track.SetNet(net)
    track.SetLocked(True)
    board.Add(track)


def add_via(board, net, x, y):
    via = pcbnew.PCB_VIA(board)
    via.SetViaType(pcbnew.VIATYPE_THROUGH)
    via.SetPosition(V(x, y))
    via.SetWidth(MM(0.6))
    via.SetDrill(MM(0.3))
    via.SetNet(net)
    via.SetLocked(True)
    board.Add(via)


def add_gnd_vias(board, fps, gnd):
    for ref, number, x, y in placement.GND_VIAS:
        pad = next(p for p in fps[ref].Pads() if p.GetNumber() == number)
        if pad.GetNetname() != gnd.GetNetname():
            raise ValueError("%s pad %s is not GND" % (ref, number))
        start = (pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y))
        add_track(board, gnd, start, (x, y), 0.6)
        add_via(board, gnd, x, y)


def add_cutout_keepout(board):
    """Rule area (no tracks, no vias) slightly larger than the speaker cutout,
    so the router keeps copper-to-edge clearance on this inner edge too."""
    cx, cy, _ = placement.SPEAKER_CUTOUT
    n = 72
    r = placement.CUTOUT_KEEPOUT_R / math.cos(math.pi / n)   # polygon contains the circle
    area = pcbnew.ZONE(board)
    area.SetIsRuleArea(True)
    area.SetZoneName("Speaker cutout keep-out")
    area.SetLayerSet(copper_layers())
    area.SetDoNotAllowTracks(True)
    area.SetDoNotAllowVias(True)
    area.SetDoNotAllowZoneFills(False)
    area.SetDoNotAllowPads(False)
    area.SetDoNotAllowFootprints(False)
    outline = area.Outline()
    outline.NewOutline()
    for i in range(n):
        a = 2 * math.pi * i / n
        outline.Append(MM(cx + r * math.cos(a)), MM(cy + r * math.sin(a)))
    board.Add(area)


def add_neckdowns(board, fps, infos):
    """U4 (TSSOP-8, 0.65 mm pitch) can't take 0.6 mm power tracks: lead its
    paired source pins out with 0.4 mm stubs joined by a 0.6 mm bar, which the
    router then connects to."""
    u4 = fps["U4"]
    pads = {p.GetNumber(): p for p in u4.Pads()}
    for (p1, p2), bar_dx in ((("2", "3"), -1.85), (("6", "7"), 1.85)):
        pos = [pads[n].GetPosition() for n in (p1, p2)]
        net = pads[p1].GetNet()
        bar_x = pcbnew.ToMM(pos[0].x) + bar_dx
        ys = [pcbnew.ToMM(p.y) for p in pos]
        for p, y in zip(pos, ys):
            add_track(board, net, (pcbnew.ToMM(p.x), y), (bar_x, y), 0.4)
        add_track(board, net, (bar_x, ys[0]), (bar_x, ys[1]), 0.6)


# ---------------------------------------------------------- silkscreen
def add_text(board, text, x, y, size, side="F"):
    item = pcbnew.PCB_TEXT(board)
    item.SetText(text)
    item.SetPosition(V(x, y))
    item.SetLayer(pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS)
    item.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    item.SetTextThickness(MM(size * 0.15))
    if side == "B":
        item.SetMirrored(True)
    board.Add(item)


def add_circle(board, x, y, r, width, layer, filled=False):
    circle = pcbnew.PCB_SHAPE(board)
    circle.SetShape(pcbnew.SHAPE_T_CIRCLE)
    circle.SetCenter(V(x, y))
    circle.SetEnd(V(x + r, y))
    circle.SetLayer(layer)
    circle.SetWidth(MM(width))
    if filled:
        circle.SetFilled(True)
    board.Add(circle)


def add_silkscreen(board):
    add_text(board, "paraIntercom v1.0", 30.0, 97.0, 1.5)
    for label, x, y in (("ENC", 14.45, 2.0), ("OLED", 27.45, 2.0), ("MIC", 77.45, 2.0),
                        ("SPK", 72.0, 40.0)):
        add_text(board, label, x, y, 1.2)
    add_text(board, "USB", 57.0, 85.0, 1.2, "B")
    # battery polarity, both sides (the + terminal is at the top)
    add_text(board, "+", 2.0, 16.0, 2.0)
    add_text(board, "-", 2.5, 88.0, 2.0)
    add_text(board, "+", 19.0, 10.3, 2.0, "B")
    add_text(board, "-", 19.0, 89.7, 2.0, "B")
    add_text(board, "18650", 12.5, 50.0, 1.5, "B")
    # HAL-style eye on the back
    add_circle(board, 49.0, 56.0, 7.0, 0.3, pcbnew.B_SilkS)
    add_circle(board, 49.0, 56.0, 4.5, 0.3, pcbnew.B_SilkS)
    add_circle(board, 49.0, 56.0, 1.5, 0.2, pcbnew.B_SilkS, filled=True)
    add_text(board, "paraIntercom", 49.0, 65.0, 1.5, "B")


def main():
    if os.path.exists(PCB):
        os.remove(PCB)
    board = pcbnew.NewBoard(PCB)
    board.SetCopperLayerCount(2)
    set_rules(board)
    comps, nets = read_netlist()
    fps = add_parts(board, comps)
    infos = add_nets(board, fps, nets)
    add_outline(board)
    add_zones(board, infos["/GND"])
    add_neckdowns(board, fps, infos)
    add_gnd_vias(board, fps, infos["/GND"])
    add_cutout_keepout(board)
    add_silkscreen(board)
    pcbnew.SaveBoard(PCB, board)
    print("wrote", os.path.relpath(PCB, ROOT), "with", len(comps), "parts,", len(nets), "nets")


if __name__ == "__main__":
    if sys.argv[1:] == ["--fields-only"]:
        sync_fields()
    else:
        main()
