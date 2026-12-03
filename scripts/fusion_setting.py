"""Parser for Fusion .setting / .comp files (Lua-table text).

parse(text) returns nested Python values. A table becomes a Table (dict)
with .type set to the constructor name (e.g. "TextPlus", "Input", "ordered")
and positional items in .pos.
"""
import re


class Table(dict):
    def __init__(self, type_=None):
        super().__init__()
        self.type = type_
        self.pos = []


_TOKEN = re.compile(r"""
    (?P<ws>\s+|--\[\[.*?\]\]|--[^\n]*)
  | (?P<lstr>\[(?P<eq>=*)\[.*?\](?P=eq)\])
  | (?P<str>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')
  | (?P<num>-?(?:0x[0-9a-fA-F]+|(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)|-?inf|-?nan)
  | (?P<name>[A-Za-z_][A-Za-z0-9_.]*)
  | (?P<op>[{}\[\]=,;()])
""", re.S | re.X)

_ESC = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'", "\n": "\n", "a": "\a", "b": "\b", "f": "\f", "v": "\v"}


def _unescape(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            if n.isdigit():
                m = re.match(r"\d{1,3}", s[i + 1:])
                out.append(chr(int(m.group())))
                i += 1 + len(m.group())
                continue
            out.append(_ESC.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def tokenize(text):
    pos, toks = 0, []
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            raise ValueError(f"bad character at {pos}: {text[pos:pos+30]!r}")
        pos = m.end()
        k = m.lastgroup
        if k == "ws":
            continue
        v = m.group()
        if k == "lstr":
            eq = len(m.group("eq"))
            v = v[2 + eq:-2 - eq]
            if v.startswith("\n"):
                v = v[1:]
            toks.append(("str", v))
        elif k == "str":
            toks.append(("str", _unescape(v[1:-1])))
        elif k == "eq":
            continue
        else:
            toks.append((k, v))
    return toks


class _P:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self, o=0):
        j = self.i + o
        return self.t[j] if j < len(self.t) else (None, None)

    def take(self, val=None):
        tok = self.t[self.i]
        if val is not None and tok[1] != val:
            raise ValueError(f"expected {val!r}, got {tok!r} at token {self.i}")
        self.i += 1
        return tok

    def value(self):
        k, v = self.peek()
        if k == "str":
            self.i += 1
            return v
        if k == "num":
            self.i += 1
            lv = v.lower()
            if "inf" in lv or "nan" in lv:
                return float(lv)
            if lv.lstrip("-").startswith("0x"):
                return int(v, 16)
            f = float(v)
            return int(f) if re.fullmatch(r"-?\d+", v) else f
        if k == "op" and v == "{":
            return self.table(None)
        if k == "name":
            self.i += 1
            if v == "true":
                return True
            if v == "false":
                return False
            if v == "nil":
                return None
            if self.peek()[1] == "(":
                self.take("(")
                args = []
                while self.peek()[1] != ")":
                    args.append(self.value())
                    if self.peek()[1] == ",":
                        self.i += 1
                self.take(")")
                if self.peek()[1] == "{":
                    return self.table(v)
                t = Table(v)
                t.pos = args
                return t
            if self.peek()[1] == "{":
                return self.table(v)
            if self.peek()[0] == "str":  # e.g. Name "x"
                s = self.take()[1]
                t = Table(v)
                t.pos = [s]
                return t
            return Table(v) if v[:1].isupper() else v
        raise ValueError(f"unexpected {k}:{v!r} at token {self.i}")

    def table(self, type_):
        t = Table(type_)
        self.take("{")
        while self.peek()[1] != "}":
            k, v = self.peek()
            if k == "op" and v == "[":
                self.take("[")
                key = self.value()
                self.take("]")
                self.take("=")
                t[key] = self.value()
            elif k == "name" and self.peek(1)[1] == "=":
                self.i += 2
                t[v] = self.value()
            else:
                t.pos.append(self.value())
            if self.peek()[1] in (",", ";"):
                self.i += 1
        self.take("}")
        return t


def parse(text):
    p = _P(tokenize(text))
    v = p.value()
    return v
