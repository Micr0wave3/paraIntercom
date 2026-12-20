import subprocess
import sys

import pytest

from check_env import find_tools


def test_all_tools_found():
    tools = find_tools()
    assert set(tools) == {
        "kicad_cli", "kicad_python", "java", "freerouting_jar",
        "openscad", "zig", "idf_activate",
    }
    import os
    for name, path in tools.items():
        assert os.path.exists(path), f"{name}: {path} does not exist"


def test_kicad_version():
    out = subprocess.run([find_tools()["kicad_cli"], "version"],
                         capture_output=True, text=True, check=True)
    assert out.stdout.strip().startswith("10.")


def test_java_version():
    out = subprocess.run([find_tools()["java"], "-version"],
                         capture_output=True, text=True, check=True)
    text = out.stderr + out.stdout
    import re
    major = int(re.search(r'version "(\d+)', text).group(1))
    assert major >= 25


def test_pcbnew_importable():
    out = subprocess.run([find_tools()["kicad_python"], "-c", "import pcbnew"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
