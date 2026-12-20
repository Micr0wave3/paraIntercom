"""Minimal KiCad S-expression reader/writer.

Nodes are nested lists of `str`. Numbers stay strings.

Quoting is preserved: `parse` returns tokens that were quoted in the source as
`QStr` and bare tokens as `Atom` (both are `str` subclasses, equal to plain
strings). `dumps` writes `QStr` quoted and `Atom` bare, so parse -> dumps
reproduces the original token stream exactly. A plain `str` (built by
generator code) is written bare only if it is a number or a keyword matching
`[a-z_][a-z0-9_]*`; everything else is written quoted.
"""
import re

_KEYWORD = re.compile(r"^[a-z_][a-z0-9_]*$")
_NUMBER = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)$")


class QStr(str):
    """A string that was (or must be) written in double quotes."""


class Atom(str):
    """A bare token that is written without quotes."""


def tokenize(text):
    """Yield (kind, value) with kind in '(' ')' 'atom' 'str'."""
    pos = 0
    n = len(text)
    while pos < n:
        c = text[pos]
        if c in " \t\r\n":
            pos += 1
        elif c in "()":
            yield (c, c)
            pos += 1
        elif c == '"':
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
            yield ("str", "".join(buf))
        else:
            start = pos
            while pos < n and text[pos] not in " \t\r\n()":
                pos += 1
            yield ("atom", text[start:pos])


def parse(text):
    stack = []
    result = None
    for kind, val in tokenize(text):
        if kind == "(":
            stack.append([])
        elif kind == ")":
            if not stack:
                raise ValueError("unbalanced ')'")
            node = stack.pop()
            if stack:
                stack[-1].append(node)
            else:
                result = node
        else:
            if not stack:
                raise ValueError("token outside list: %r" % val)
            stack[-1].append(QStr(val) if kind == "str" else Atom(val))
    if stack:
        raise ValueError("unbalanced '('")
    return result


def _atom(s):
    if isinstance(s, Atom):
        return str(s)
    if not isinstance(s, QStr) and (_NUMBER.match(s) or _KEYWORD.match(s)):
        return str(s)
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
