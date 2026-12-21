"""Compile and run every test_*.c in this directory against pi_core/src/*.c.

Usage: python firmware/test_host/run_tests.py [name-substring ...]
Exits non-zero if any test fails to compile or any test binary fails.
"""
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIRMWARE = os.path.dirname(HERE)
ROOT = os.path.dirname(FIRMWARE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from check_env import find_tools  # noqa: E402

CORE = os.path.join(FIRMWARE, "components", "pi_core")
BUILD = os.path.join(HERE, "build")


# Tests are compiled and run strictly one at a time (never more than 8 threads).


def main(argv):
    zig = find_tools()["zig"]
    os.makedirs(BUILD, exist_ok=True)
    sources = sorted(glob.glob(os.path.join(CORE, "src", "*.c")))
    tests = sorted(glob.glob(os.path.join(HERE, "test_*.c")))
    if argv:
        tests = [t for t in tests if any(a in os.path.basename(t) for a in argv)]
    if not tests:
        print("no tests found")
        return 1

    failed = []
    for test in tests:
        name = os.path.splitext(os.path.basename(test))[0]
        exe = os.path.join(BUILD, name + (".exe" if os.name == "nt" else ""))
        cmd = [zig, "cc", "-std=c99", "-Wall", "-Wextra", "-Werror",
               "-I", os.path.join(CORE, "include"), "-I", HERE,
               "-o", exe, test] + sources
        print(f"== {name}")
        build = subprocess.run(cmd, capture_output=True, text=True)
        if build.returncode != 0:
            print(build.stdout + build.stderr)
            failed.append(name + " (compile)")
            continue
        result = subprocess.run([exe], capture_output=True, text=True)
        print(result.stdout + result.stderr, end="")
        if result.returncode != 0:
            failed.append(name)

    if failed:
        print("FAILED: " + ", ".join(failed))
        return 1
    print(f"all {len(tests)} test file(s) passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
