"""Small LaTeX subset -> native Word equation (OMML). Supports \\frac \\sqrt \\text \\left( \\right) ^ _ {} Greek and operators."""
import re

from docx.oxml import OxmlElement
from docx.oxml.ns import nsmap, qn

M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
nsmap.setdefault("m", M)
SYM = {"pi": "π", "varepsilon": "ε", "epsilon": "ε", "nu": "ν", "sigma": "σ", "tau": "τ", "delta": "δ", "Delta": "Δ", "beta": "β", "gamma": "γ", "times": "×", "cdot": "·",
       "le": "≤", "ge": "≥", "approx": "≈", "sum": "Σ", "ln": "ln", "sin": "sin", "quad": "   ", "circ": "°", "theta": "θ", "varnothing": "Ø", "to": "→", "pm": "±"}
TOK = re.compile(r"\\left\(|\\right\)|\\left\[|\\right\]|\\text\{[^}]*\}|\\[A-Za-z]+|\d+(?:[.,]\d+)?|\s+|.")


def el(tag):
    return OxmlElement("m:" + tag)


def run(text, normal=False, size=22):
    r = el("r")
    rp = el("rPr")
    if normal:
        rp.append(el("nor"))
    r.append(rp)
    w = OxmlElement("w:rPr")
    f = OxmlElement("w:rFonts")
    for a in ("ascii", "hAnsi"):
        f.set(qn("w:" + a), "Cambria Math")
    w.append(f)
    for t in ("sz", "szCs"):
        s = OxmlElement("w:" + t)
        s.set(qn("w:val"), str(size))
        w.append(s)
    r.append(w)
    t = el("t")
    t.text = text
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    r.append(t)
    return r


def wrap(tag, items):
    e = el(tag)
    for i in items:
        e.append(i)
    return e


class P:
    def __init__(self, s):
        self.t = [x for x in TOK.findall(s)]
        self.i = 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def group(self):
        while self.peek() and self.peek().isspace():
            self.i += 1
        if self.peek() == "{":
            self.i += 1
            out = self.seq(("}",))
            self.i += 1
            return out
        return self.atom()

    def atom(self):
        k = self.t[self.i]
        self.i += 1
        if k.isspace():
            return []
        if k.startswith("\\text{"):
            return [run(k[6:-1], True)]
        if k == "\\frac":
            a, b = self.group(), self.group()
            f = el("f")
            f.append(wrap("num", a))
            f.append(wrap("den", b))
            return [f]
        if k == "\\sqrt":
            r = el("rad")
            p = el("radPr")
            d = el("degHide")
            d.set(qn("m:val"), "1")
            p.append(d)
            r.append(p)
            r.append(el("deg"))
            r.append(wrap("e", self.group()))
            return [r]
        if k in ("\\left(", "\\left["):
            inner = self.seq(("\\right)", "\\right]"))
            c = self.t[self.i]
            self.i += 1
            d = el("d")
            p = el("dPr")
            for tag, v in (("begChr", k[-1]), ("endChr", c[-1])):
                x = el(tag)
                x.set(qn("m:val"), v)
                p.append(x)
            d.append(p)
            d.append(wrap("e", inner))
            return [d]
        if k == "{":
            out = self.seq(("}",))
            self.i += 1
            return out
        if k.startswith("\\"):
            n = k[1:]
            if n not in SYM:
                raise ValueError(k)
            return [run(SYM[n], n in ("ln", "sin", "quad"))]
        if k in "=+-/<>≤":
            return [run(f" {'−' if k == '-' else k} " if k in "=+-<>≤" else k)]
        return [run(k)]

    def seq(self, stop=()):
        out = []
        while self.peek() is not None and self.peek() not in stop:
            a = self.atom()
            sub = sup = None
            while self.peek() in ("_", "^"):
                k = self.peek()
                self.i += 1
                g = self.group()
                if k == "_":
                    sub = g
                else:
                    sup = g
            if a and (sub or sup):
                base, pre = a[-1:], a[:-1]
                out += pre
                e = el("sSubSup" if sub and sup else "sSub" if sub else "sSup")
                e.append(wrap("e", base))
                if sub:
                    e.append(wrap("sub", sub))
                if sup:
                    e.append(wrap("sup", sup))
                out.append(e)
            else:
                out += a
        return out


def omath_para(latex, left=True):
    mp = el("oMathPara")
    pr = el("oMathParaPr")
    jc = el("jc")
    jc.set(qn("m:val"), "left" if left else "center")
    pr.append(jc)
    mp.append(pr)
    mp.append(wrap("oMath", P(latex).seq()))
    return mp
