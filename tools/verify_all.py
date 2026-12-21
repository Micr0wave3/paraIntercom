"""Run every check in the repository and print one PASS/FAIL line each.

    python tools/verify_all.py

Checks: the Python test suite (hardware generators, BOM, fab outputs, case
clearances), the firmware host tests, the ESP-IDF firmware build, KiCad ERC
and DRC, and the case build (STLs and renders). Each check's full output is
kept in build/verify/<check>.log. Exits non-zero if any check fails.
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from check_env import find_tools  # noqa: E402

LOGS = os.path.join(ROOT, "build", "verify")
SCH = os.path.join(ROOT, "hardware", "kicad", "paraIntercom.kicad_sch")
PCB = os.path.join(ROOT, "hardware", "kicad", "paraIntercom.kicad_pcb")


def checks():
    tools = find_tools()
    cli = tools["kicad_cli"]
    return [
        ("pytest", [sys.executable, "-m", "pytest", "-q"]),
        ("firmware host tests", [sys.executable, "firmware/test_host/run_tests.py"]),
        ("firmware build", ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            "firmware/tools/idf.ps1", "-C", "firmware", "build"]),
        ("ERC", [cli, "sch", "erc", "--severity-error", "--exit-code-violations",
                 "-o", os.path.join(LOGS, "erc.rpt"), SCH]),
        ("DRC", [cli, "pcb", "drc", "--schematic-parity", "--severity-error",
                 "--exit-code-violations", "-o", os.path.join(LOGS, "drc.rpt"), PCB]),
        ("case build", [sys.executable, "case/build.py"]),
    ]


def main():
    os.makedirs(LOGS, exist_ok=True)
    failed = 0
    for name, cmd in checks():
        log = os.path.join(LOGS, name.replace(" ", "_") + ".log")
        t0 = time.time()
        with open(log, "w", encoding="utf-8", errors="replace") as f:
            code = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode
        verdict = "PASS" if code == 0 else "FAIL"
        failed += code != 0
        print("%s  %-20s %5.0f s  (%s)" % (verdict, name, time.time() - t0,
                                          os.path.relpath(log, ROOT)), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
