"""Locate the external tools the paraIntercom build scripts depend on.

find_tools() returns a dict of absolute paths. For each tool it checks, in
order: an environment variable, PATH, then known install locations (so tools
installed after the current shell started are still found).
"""
import glob
import os
import shutil
import subprocess


class ToolMissing(Exception):
    def __init__(self, name, hint):
        super().__init__(f"{name} not found. {hint}")
        self.name = name
        self.hint = hint


def run(cmd, **kw):
    """subprocess.run with captured text output; raises with stderr on failure."""
    kw.setdefault("capture_output", True)
    kw.setdefault("text", True)
    result = subprocess.run(cmd, **kw)
    if result.returncode != 0:
        raise RuntimeError(
            f"command failed ({result.returncode}): {cmd}\n{result.stderr}")
    return result


def _first_existing(patterns):
    for pattern in patterns:
        hits = sorted(glob.glob(os.path.expandvars(pattern)))
        if hits:
            return hits[-1]
    return None


def _locate(name, hint, env=None, exe=None, patterns=()):
    if env and os.environ.get(env) and os.path.exists(os.environ[env]):
        return os.environ[env]
    if exe:
        found = shutil.which(exe)
        if found:
            return found
    found = _first_existing(patterns)
    if found:
        return found
    raise ToolMissing(name, hint)


def find_tools():
    kicad_bin = os.environ.get("KICAD_BIN", r"C:\Program Files\KiCad\10.0\bin")
    tools = {}

    tools["kicad_cli"] = _locate(
        "kicad_cli", "Install KiCad 10 or set KICAD_BIN to its bin dir.",
        patterns=[os.path.join(kicad_bin, "kicad-cli.exe")])
    tools["kicad_python"] = _locate(
        "kicad_python", "KiCad's bundled python.exe must be in KICAD_BIN.",
        patterns=[os.path.join(kicad_bin, "python.exe")])
    tools["java"] = _locate(
        "java", "winget install Microsoft.OpenJDK.25", env="JAVA", exe="java",
        patterns=[r"C:\Program Files\Microsoft\jdk-25*\bin\java.exe"])
    tools["freerouting_jar"] = _locate(
        "freerouting_jar",
        "Download freerouting-2.6.0.jar to " + os.path.join(os.path.expanduser("~"), "tools", "freerouting"),
        env="FREEROUTING_JAR",
        patterns=[os.path.join(os.path.expanduser("~"), "tools", "freerouting", "freerouting-2.6.0.jar")])
    tools["openscad"] = _locate(
        "openscad", "winget install OpenSCAD.OpenSCAD (2021.01)",
        env="OPENSCAD", exe="openscad.com",
        patterns=[r"C:\Program Files\OpenSCAD*\openscad.com",
                  r"%LOCALAPPDATA%\Programs\OpenSCAD*\openscad.com",
                  r"C:\Program Files\OpenSCAD*\openscad.exe",
                  r"%LOCALAPPDATA%\Programs\OpenSCAD*\openscad.exe"])
    tools["zig"] = _locate(
        "zig", "winget install zig.zig", env="ZIG", exe="zig",
        patterns=[r"%LOCALAPPDATA%\Microsoft\WinGet\Links\zig.exe",
                  r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\zig.zig_*\zig-*\zig.exe"])
    tools["idf_activate"] = _locate(
        "idf_activate", "Install ESP-IDF v5.5.x with `eim install`.",
        env="IDF_ACTIVATE",
        patterns=[r"C:\Espressif\tools\Microsoft.v5.5*.PowerShell_profile.ps1",
                  r"C:\Espressif\tools\activate_idf_v5.5*.ps1",
                  r"%USERPROFILE%\.espressif\tools\activate_idf_v5.5*.ps1"])
    return tools
