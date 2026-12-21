"""Autoroute hardware/kicad/paraIntercom.kicad_pcb with Freerouting.

    python hardware/tools/route.py

Re-runs itself under KiCad's Python (pcbnew is needed), then:
export Specctra DSN -> Freerouting (headless, at most 8 CPU threads, the
owner's cap) -> import the SES session -> fill all zones -> save.
Run hardware/tools/gen_pcb.py first; routing an already routed board is
refused so tracks are never doubled.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from check_env import find_tools  # noqa: E402

PCB = os.path.join(ROOT, "hardware", "kicad", "paraIntercom.kicad_pcb")
MAX_PASSES = 100
THREADS = 8


def route():
    import pcbnew

    tools = find_tools()
    board = pcbnew.LoadBoard(PCB)
    if any(not t.IsLocked() for t in board.GetTracks()):
        sys.exit("board already has routed tracks; regenerate it with gen_pcb.py first")
    # Freerouting treats exported copper pours as planes that connect every
    # pad of their net, so it would leave GND unrouted although the real fill
    # is cut up by tracks. Export from a copy without the pours (rule areas
    # stay) so every GND connection gets a track; the pours only add copper.
    dsn_board = pcbnew.LoadBoard(PCB)
    for zone in list(dsn_board.Zones()):
        if not zone.GetIsRuleArea():
            dsn_board.Remove(zone)
    with tempfile.TemporaryDirectory() as tmp:
        dsn = os.path.join(tmp, "board.dsn")
        ses = os.path.join(tmp, "board.ses")
        if not pcbnew.ExportSpecctraDSN(dsn_board, dsn):
            sys.exit("DSN export failed")
        cmd = [tools["java"], "-XX:ActiveProcessorCount=%d" % THREADS, "-jar",
               tools["freerouting_jar"], "-de", dsn, "-do", ses, "-mp", str(MAX_PASSES),
               "-mt", str(THREADS - 1), "--gui.enabled=false"]
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp)
        log = (result.stdout + result.stderr).splitlines()
        print("\n".join(line for line in log if "INFO" not in line or "complete" in line.lower())[-3000:])
        if result.returncode != 0 or not os.path.exists(ses):
            sys.exit("Freerouting failed (exit %d)" % result.returncode)
        if not pcbnew.ImportSpecctraSES(board, ses):
            sys.exit("SES import failed")
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print("routed and saved", os.path.relpath(PCB, ROOT))


def main():
    try:
        import pcbnew  # noqa: F401
    except ImportError:
        python = find_tools()["kicad_python"]
        sys.exit(subprocess.call([python, os.path.abspath(__file__)] + sys.argv[1:]))
    route()


if __name__ == "__main__":
    main()
