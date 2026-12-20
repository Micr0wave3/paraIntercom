"""Minimal KiCad S-expression reader/writer.

Nodes are nested lists; quoted strings and bare atoms both become `str`
(numbers stay strings).
"""
import re

_ATOM = re.compile(r"^[A-Za-z0-9_.+\-*/:${}~!?<>=,|&@%^#\[\]\\]+$")
_NUMBER = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)$")


def parse(text):
    pos = 0
    n = len(text)
    stack = []
    result = None
    while pos < n:
        c = text[pos]
        if c in " \t\r\n":
            pos += 1
        elif c == "(":
            stack.append([])
            pos += 1
        elif c == ")":
            if not stack:
                raise ValueError("unbalanced ')' at %d" % pos)
            node = stack.pop()
            if stack:
                stack[-1].append(node)
            else:
                result = node
            pos += 1
        else:
            if c == '"':
                pos += 1
                buf = []
                while True:
                    if pos >= n:
                        raise ValueError("unterminated string")
                    ch = text[pos]
                    if ch == "\\" and pos + 1 < n:
                        nxt = text[pos + 1]
                        buf.append({"n": "\n", "t": "\t"}.get(nxt, nxt))
                        pos += 2
                    elif ch == '"':
                        pos += 1
                        break
                    else:
                        buf.append(ch)
                        pos += 1
                tok = "".join(buf)
            else:
                start = pos
                while pos < n and text[pos] not in " \t\r\n()":
                    pos += 1
                tok = text[start:pos]
            if not stack:
                raise ValueError("token outside list: %r" % tok)
            stack[-1].append(tok)
    if stack:
        raise ValueError("unbalanced '('")
    return result


def _atom(s):
    if _ATOM.match(s) and (_NUMBER.match(s) or s[0].isalpha() or s[0] == "_"):
        return s
    esc = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return '"' + esc + '"'


def dumps(node, indent=0):
    pad = "\t" * indent
    if isinstance(node, str):
        return pad + _atom(node)
    if not node:
        return pad + "()"
    if all(isinstance(x, str) for x in node):
        return pad + "(" + " ".join(_atom(x) for x in node) + ")"
    head = []
    i = 0
    while i < len(node) and isinstance(node[i], str):
        head.append(_atom(node[i]))
        i += 1
    lines = [pad + "(" + " ".join(head)]
    for child in node[i:]:
        lines.append(dumps(child, indent + 1))
    lines.append(pad + ")")
    return "\n".join(lines)


def find_all(node, head):
    return [c for c in node if isinstance(c, list) and c and c[0] == head]


def find(node, head):
    hits = find_all(node, head)
    return hits[0] if hits else None
