"""ページに埋め込まれた `window.wmt.xxx=safeParseList(`...`)` を Python オブジェクトにする。

中身は JSON ではなく JS のオブジェクトリテラル（キーがクォートなし・文字列がシングル
クォート・末尾カンマあり）なので、小さな再帰下降パーサーで読む。eval はしない。
"""
from __future__ import annotations

import re
from typing import Any

_VAR_RE = re.compile(r"window\.wmt\.(\w+)\s*=\s*safeParseList\(`(.*?)`\)", re.S)


def extract_wmt(html: str) -> dict[str, list[Any]]:
    """HTML 中の window.wmt.* = safeParseList(`...`) をすべて取り出す。"""
    return {name: parse_js_list(body) for name, body in _VAR_RE.findall(html)}


def parse_js_list(text: str) -> list[Any]:
    p = _Parser("[" + text + "]")
    value = p.value()
    p.skip_ws()
    if p.i != len(p.s):
        raise ValueError(f"trailing data at {p.i}: {p.s[p.i:p.i + 40]!r}")
    return value


class _Parser:
    _NUM_RE = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")
    _IDENT_RE = re.compile(r"[A-Za-z_$][\w$]*")

    def __init__(self, s: str):
        self.s = s
        self.i = 0

    def skip_ws(self) -> None:
        while self.i < len(self.s) and self.s[self.i] in " \t\r\n":
            self.i += 1

    def peek(self) -> str:
        self.skip_ws()
        return self.s[self.i] if self.i < len(self.s) else ""

    def expect(self, ch: str) -> None:
        if self.peek() != ch:
            raise ValueError(f"expected {ch!r} at {self.i}: {self.s[self.i:self.i + 40]!r}")
        self.i += 1

    def value(self) -> Any:
        ch = self.peek()
        if ch == "{":
            return self.obj()
        if ch == "[":
            return self.arr()
        if ch in "'\"":
            return self.string()
        m = self._NUM_RE.match(self.s, self.i)
        if m:
            self.i = m.end()
            t = m.group()
            return float(t) if any(c in t for c in ".eE") else int(t)
        m = self._IDENT_RE.match(self.s, self.i)
        if m:
            self.i = m.end()
            lit = {"true": True, "false": False, "null": None, "undefined": None}
            if m.group() in lit:
                return lit[m.group()]
        raise ValueError(f"unexpected token at {self.i}: {self.s[self.i:self.i + 40]!r}")

    def string(self) -> str:
        q = self.s[self.i]
        self.i += 1
        out = []
        while True:
            c = self.s[self.i]
            if c == "\\":
                n = self.s[self.i + 1]
                if n == "u":
                    out.append(chr(int(self.s[self.i + 2:self.i + 6], 16)))
                    self.i += 6
                    continue
                out.append({"n": "\n", "t": "\t", "r": "\r"}.get(n, n))
                self.i += 2
                continue
            self.i += 1
            if c == q:
                return "".join(out)
            out.append(c)

    def key(self) -> str:
        ch = self.peek()
        if ch in "'\"":
            return self.string()
        m = self._IDENT_RE.match(self.s, self.i)
        if not m:
            raise ValueError(f"bad key at {self.i}: {self.s[self.i:self.i + 40]!r}")
        self.i = m.end()
        return m.group()

    def obj(self) -> dict[str, Any]:
        self.expect("{")
        out: dict[str, Any] = {}
        while self.peek() != "}":
            k = self.key()
            self.expect(":")
            out[k] = self.value()
            if self.peek() == ",":
                self.i += 1
        self.i += 1
        return out

    def arr(self) -> list[Any]:
        self.expect("[")
        out = []
        while self.peek() != "]":
            out.append(self.value())
            if self.peek() == ",":
                self.i += 1
        self.i += 1
        return out
