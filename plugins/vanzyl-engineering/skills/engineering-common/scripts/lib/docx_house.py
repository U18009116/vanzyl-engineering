"""Build a Word report in the house style from assets/report_template.docx (marked front matter, empty body).

Markup inside text: **bold**, {fig:key} {tab:key} -> live cross-reference, {ref:key} -> [n] (numbered by first use).
"""
import copy
import os
import re

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Emu, Pt, RGBColor

XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def trim(im, shot):
    """Cut empty margins: white border of drawn pictures, plain blue background of Inventor screenshots."""
    import numpy as np
    a = np.asarray(im).astype(int)
    bg = a[a.shape[0] // 2, -2] if shot else np.array([255, 255, 255])
    m = (abs(a - bg).sum(2) > 24)
    if shot:  # ignore the thin white legend text when it is far from the model
        m[:, : int(a.shape[1] * 0.0)] = False
    ys, xs = np.where(m.any(1))[0], np.where(m.any(0))[0]
    g = 15
    return im.crop((max(xs[0] - g, 0), max(ys[0] - g, 0), min(xs[-1] + g, im.width), min(ys[-1] + g, im.height)))


class House:
    def __init__(self, template, refs):
        self.d = docx.Document(template)
        self.body = self.d.element.body
        self.refs, self.order = refs, []
        self.bm = 9000
        self.n = {"Figure": 0, "Table": 0}
        self.final = list(self.body.iterchildren())[-1]
        txt = lambda e: "".join(x.text or "" for x in e.iter(qn("w:t"))).strip()  # noqa: E731
        self.proto, self.shade = {}, None
        for e in list(self.body.iterchildren()):
            if e.tag == qn("w:p") and txt(e) in ("@@H1", "@@H2", "@@APP"):
                self.proto[{"@@H1": "h1", "@@H2": "h2", "@@APP": "app"}[txt(e)]] = copy.deepcopy(e)
                self.body.remove(e)
            elif e.tag == qn("w:tbl") and "@@TABLE" in txt(e):
                for sh in e.iter(qn("w:shd")):
                    self.shade = sh.get(qn("w:fill"))
                    break
                self.body.remove(e)
        if len(self.proto) != 3:
            raise SystemExit("template markers @@H1 @@H2 @@APP not found")
        self.bullet_id = self._bullet()

    def front(self, title, subtitle, line1, line2, date, author="", disclaimer="", head1=None, head2=None, abbreviations=(), cover=None):
        """Cover, control sheet, header, disclaimer, abbreviations. Names and numbers not given stay blank."""
        m = {"@@TITLE": title, "@@SUBTITLE": subtitle, "@@LINE1": line1, "@@LINE2": line2, "@@DATE": date, "@@AUTHOR": author, "@@DISCLAIMER": disclaimer,
             "@@HEAD1": head1 or line1, "@@HEAD2": head2 or line2}
        els = [self.body]
        for s in self.d.sections:
            els += [s.header._element, s.first_page_header._element]
        for el in els:
            for x in el.iter(qn("w:t")):
                if x.text in m:
                    x.text = m[x.text]
        for e in list(self.body.iterchildren()):
            if "".join(x.text or "" for x in e.iter(qn("w:t"))).strip() == "@@ABBR":
                for a, b in abbreviations:
                    n = copy.deepcopy(e)
                    rs = [r for r in n.iter(qn("w:r")) if r.find(qn("w:t")) is not None]
                    for x in n.iter(qn("w:t")):
                        x.text = ""
                    rs[0].find(qn("w:t")).text = a
                    last = rs[-1].findall(qn("w:t"))[-1]
                    if last is rs[0].find(qn("w:t")):
                        r = OxmlElement("w:r")
                        r.append(OxmlElement("w:tab"))
                        y = OxmlElement("w:t")
                        y.text = b
                        r.append(y)
                        rs[0].addnext(r)
                    else:
                        last.text = b
                    e.addprevious(n)
                self.body.remove(e)
        if cover:
            from PIL import Image
            rid, _ = self.d.part.get_or_add_image(cover)
            for e in self.body.iterchildren():
                bl = e.find(".//" + qn("a:blip"))
                if bl is not None:
                    bl.set(qn("r:embed"), rid)
                    w0, h0 = Image.open(cover).size
                    cx = 3500000
                    for q in list(e.iter(qn("wp:extent"))) + list(e.iter(qn("a:ext"))):
                        if q.get("cx"):
                            q.set("cx", str(cx))
                            q.set("cy", str(int(cx * h0 / w0)))
                    break

    # ------------------------------------------------ front matter
    def settext(self, el, new):
        """Put new text in the first w:t of an element (paragraph/cell), clear the others."""
        ts = list(el.iter(qn("w:t")))
        for i, t in enumerate(ts):
            t.text = new if i == 0 else ""
            t.set(XML_SPACE, "preserve")

    def replace_all_parts(self, pairs):
        els = [self.body]
        for s in self.d.sections:
            for h in (s.header, s.footer, s.first_page_header, s.first_page_footer):
                els.append(h._element)
        for el in els:
            for p in el.iter(qn("w:p")):
                own = [t for t in p.iter(qn("w:t"))]
                txt = "".join(t.text or "" for t in own)
                for a, b in pairs:
                    if txt.strip() == a:
                        self.settext(p, b)

    # ------------------------------------------------ runs
    def _field(self, p, instr, text, italic=False):
        for kind in ("begin", "instr", "separate", "text", "end"):
            r = p.add_run()
            r.italic = italic or None
            if kind == "instr":
                e = OxmlElement("w:instrText")
                e.set(XML_SPACE, "preserve")
                e.text = instr
                r._r.append(e)
            elif kind == "text":
                r.text = text
            else:
                e = OxmlElement("w:fldChar")
                e.set(qn("w:fldCharType"), kind)
                r._r.append(e)

    def runs(self, p, text, size=None, color=None):
        for part in re.split(r"(\*\*.+?\*\*|\{\w+:[\w\-]+\})", text):
            if not part:
                continue
            m = re.match(r"\{(\w+):([\w\-]+)\}", part)
            if m:
                k, key = m.groups()
                if k == "ref":
                    if key not in self.refs:
                        raise KeyError(key)
                    if key not in self.order:
                        self.order.append(key)
                    r = p.add_run(f"[{self.order.index(key) + 1}]")
                    if size:
                        r.font.size = Pt(size)
                else:
                    self._field(p, f" REF {k}_{key} \\h ", {"fig": "Figure 0", "tab": "Table 0", "eq": "0"}[k], k != "eq")
                continue
            b = part.startswith("**")
            r = p.add_run(part.strip("*") if b else part)
            r.bold = True if b else None
            if size:
                r.font.size = Pt(size)
            if color:
                r.font.color.rgb = RGBColor.from_string(color)

    def _add(self, p):
        self.final.addprevious(p._p if hasattr(p, "_p") else p)

    # ------------------------------------------------ blocks
    def h(self, level, text):
        e = copy.deepcopy(self.proto["h1" if level == 1 else "h2" if level == 2 else "app"])
        for b in list(e.iter(qn("w:bookmarkStart"))) + list(e.iter(qn("w:bookmarkEnd"))) + list(e.iter(qn("w:lastRenderedPageBreak"))):
            b.getparent().remove(b)
        self.settext(e, text)
        ppr0 = e.find(qn("w:pPr"))
        if ppr0.find(qn("w:keepNext")) is None:
            kn = OxmlElement("w:keepNext")
            ppr0.find(qn("w:pStyle")).addnext(kn)
        if level == 1 or level == "app":
            ppr = e.find(qn("w:pPr"))
            if ppr.find(qn("w:pageBreakBefore")) is None:
                pb = OxmlElement("w:pageBreakBefore")
                ppr.find(qn("w:keepNext")).addnext(pb)
        self._add(e)

    def p(self, text, keep=False, align=None):
        p = self.d.add_paragraph()
        self._add(p)
        self.runs(p, text)
        if keep:
            p.paragraph_format.keep_with_next = True
        if align == "center":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        return p

    def note(self, text):
        p = self.d.add_paragraph()
        self._add(p)
        self.runs(p, text, 10)
        return p

    def _bullet(self):
        num = self.d.part.numbering_part.element
        for a in num.findall(qn("w:abstractNum")):
            lv = a.find(qn("w:lvl"))
            f = lv.find(qn("w:numFmt"))
            if f is not None and f.get(qn("w:val")) == "bullet":
                aid = a.get(qn("w:abstractNumId"))
                for n in num.findall(qn("w:num")):
                    if n.find(qn("w:abstractNumId")).get(qn("w:val")) == aid:
                        return n.get(qn("w:numId"))
        raise SystemExit("no bullet list in template")

    def bullets(self, items):
        for i, t in enumerate(items):
            p = self.d.add_paragraph(style="List Paragraph")
            self._add(p)
            ppr = p._p.get_or_add_pPr()
            np_ = OxmlElement("w:numPr")
            il = OxmlElement("w:ilvl")
            il.set(qn("w:val"), "0")
            ni = OxmlElement("w:numId")
            ni.set(qn("w:val"), self.bullet_id)
            np_.append(il)
            np_.append(ni)
            ppr.append(np_)
            p.paragraph_format.left_indent = Cm(1.0)
            p.paragraph_format.first_line_indent = Cm(-0.6)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.space_before = Pt(8 if i == 0 else 0)
            self.runs(p, t)
        p.paragraph_format.space_after = Pt(8)

    def caption(self, kind, key, text, above=False):
        p = self.d.add_paragraph(style="Caption")
        self._add(p)
        self.n[kind] += 1
        self.bm += 1
        s = OxmlElement("w:bookmarkStart")
        s.set(qn("w:id"), str(self.bm))
        s.set(qn("w:name"), f"{'fig' if kind == 'Figure' else 'tab'}_{key}")
        p._p.append(s)
        p.add_run(f"{kind} ")
        self._field(p, f" SEQ {kind} \\* ARABIC ", str(self.n[kind]))
        e = OxmlElement("w:bookmarkEnd")
        e.set(qn("w:id"), str(self.bm))
        p._p.append(e)
        self.runs(p, " - " + text)
        if above:
            p.paragraph_format.keep_with_next = True

    def _jpg(self, q):
        from PIL import Image
        im = trim(Image.open(q).convert('RGB'), 'shots' in q)
        if im.width > 1700:
            im = im.resize((1700, int(im.height * 1700 / im.width)), Image.LANCZOS)
        o = os.path.join(os.environ['TEMP'], 'fea_' + os.path.basename(os.path.dirname(os.path.dirname(q))) + '_' + os.path.basename(q).rsplit('.', 1)[0] + '.jpg')
        im.save(o, quality=90)
        return o

    def fig(self, key, paths, text, width=15.5):
        paths = [paths] if isinstance(paths, str) else paths
        p = self.d.add_paragraph()
        self._add(p)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(6)
        for q in paths:
            r = p.add_run()
            r.add_picture(self._jpg(q), width=Cm(width if len(paths) == 1 else 7.9))
            for dp in r._r.iter(qn("wp:docPr")):
                dp.set("descr", re.sub(r"\{.*?\}|\*", "", text))
        self.caption("Figure", key, text)

    def table(self, key, rows, widths, text, bold_first=False, red=(), green=()):
        self.caption("Table", key, text, above=True)
        t = self.d.add_table(rows=len(rows), cols=len(rows[0]), style="Table Grid")
        self._add(t._tbl)
        t.autofit = False
        t.alignment = 1
        for c, w in enumerate(widths):
            t.columns[c].width = Cm(w)
        for i, row in enumerate(rows):
            tr = t.rows[i]._tr
            pr = tr.get_or_add_trPr()
            cs = OxmlElement("w:cantSplit")
            pr.append(cs)
            if i == 0:
                th = OxmlElement("w:tblHeader")
                pr.append(th)
            for c, v in enumerate(row):
                cell = t.cell(i, c)
                cell.width = Cm(widths[c])
                cell.vertical_alignment = 1
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = 1.0
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c and i == 0 or (c and len(str(v)) < 26) else WD_ALIGN_PARAGRAPH.LEFT
                if i < len(rows) - 1:
                    p.paragraph_format.keep_with_next = len(rows) < 14
                self.runs(p, f"**{v}**" if i == 0 or (bold_first and c == 0 and "**" not in str(v)) else str(v), 9)
                fill = self.shade if i == 0 else "F8D4D4" if (i, c) in red else "DDEFDD" if (i, c) in green else None
                if fill:
                    sh = OxmlElement("w:shd")
                    sh.set(qn("w:val"), "clear")
                    sh.set(qn("w:color"), "auto")
                    sh.set(qn("w:fill"), fill)
                    cell._tc.get_or_add_tcPr().append(sh)
        sp = self.d.add_paragraph()
        self._add(sp)
        sp.paragraph_format.space_after = Pt(2)
        sp.paragraph_format.space_before = Pt(0)

    def eq(self, key, lines, where=None):
        """Numbered native Word equation; several lines share one number. Number at the right, bookmark eq_<key>."""
        from docx_math import omath_para
        lines = [lines] if isinstance(lines, str) else lines
        tb = self.d.add_table(rows=1, cols=3)
        self._add(tb._tbl)
        tb.autofit = False
        tb.alignment = 1
        tr = tb.rows[0]._tr
        tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for c, wd in enumerate((0.7, 13.9, 1.6)):
            tb.columns[c].width = Cm(wd)
            tb.cell(0, c).width = Cm(wd)
            tb.cell(0, c).vertical_alignment = 1
        cell = tb.cell(0, 1)
        for i, ln in enumerate(lines):
            p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
            p.paragraph_format.space_before = Pt(5)
            p.paragraph_format.space_after = Pt(5)
            p.paragraph_format.line_spacing = 1.25 if 'frac' in ln else 1.1
            p._p.append(omath_para(ln))
        p = tb.cell(0, 2).paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        self.bm += 1
        s = OxmlElement("w:bookmarkStart")
        s.set(qn("w:id"), str(self.bm))
        s.set(qn("w:name"), f"eq_{key}")
        p.add_run("(")
        p._p.append(s)
        self.neq = getattr(self, "neq", 0) + 1
        self._field(p, " SEQ Equation \\* ARABIC ", str(self.neq))
        e = OxmlElement("w:bookmarkEnd")
        e.set(qn("w:id"), str(self.bm))
        p._p.append(e)
        p.add_run(")")
        sp = self.d.add_paragraph()
        self._add(sp)
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(0)
        sp.paragraph_format.line_spacing = Pt(5)
        if where:
            self.note(where)

    def references(self):
        for i, k in enumerate(self.order):
            p = self.d.add_paragraph()
            self._add(p)
            p.paragraph_format.left_indent = Cm(1.1)
            p.paragraph_format.first_line_indent = Cm(-1.1)
            p.paragraph_format.tab_stops.add_tab_stop(Cm(1.1))
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.add_run(f"[{i + 1}]\t{self.refs[k]}")
        unused = [k for k in self.refs if k not in self.order]
        if unused:
            print("UNUSED REFERENCES:", unused)

    def save(self, path):
        used = set()
        x = self.body.xml
        for rid, rel in list(self.d.part.rels.items()):
            if "image" in rel.reltype and not rel.is_external and f'"{rid}"' not in x:
                self.d.part.rels.pop(rid)
        self.d.save(path)
        print("saved", path, round(os.path.getsize(path) / 1e6, 1), "MB")
