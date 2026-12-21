"""Read top-level `NAME = literal;` assignments from a .scad file
(numbers, strings and nested vectors)."""
import ast
import re

_ASSIGN = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([^;]*);", re.M)


def scad_vars(path):
    with open(path, encoding="utf-8") as f:
        text = re.sub(r"//[^\n]*|/\*.*?\*/", "", f.read(), flags=re.S)
    out = {}
    for name, value in _ASSIGN.findall(text):
        value = value.strip().replace("true", "True").replace("false", "False")
        try:
            out[name] = ast.literal_eval(value)
        except (ValueError, SyntaxError):
            out[name] = value                       # an expression: kept as text
    return out
