"""Smallest complete house-style report. Copy this and fill it for a job. No job values in here.

    py report_example.py out.docx      then update_fields.ps1 -Doc out.docx -Pdf out.pdf
"""
import os
import sys

from docx_house import House

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "..", "assets", "report_template.docx")
REFS = {"std": "Standard or source: author, title, edition, clause, link, date read."}


def build(out, title="TITLE OF THE REPORT", subtitle="SUBTITLE", line1="PROJECT", line2="PART", date="MONTH YEAR", author="NAME"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    png = os.path.join(os.path.dirname(os.path.abspath(out)), "_example.png")
    fg, ax = plt.subplots(figsize=(5, 2))
    ax.plot([0, 1], [0, 1])
    fg.savefig(png, dpi=120)
    plt.close(fg)
    h = House(TEMPLATE, REFS)
    h.front(title=title, subtitle=subtitle, line1=line1, line2=line2, date=date, author=author, disclaimer="Say what this report is and is not.",
            abbreviations=[("FEA", "Finite element analysis"), ("MPa", "Megapascal (N/mm²)")])
    h.h(1, "INTRODUCTION")
    h.h(2, "Background")
    h.p("Text with a **bold** part, {fig:one}, {tab:one}, Equation {eq:one} and a source {ref:std}.")
    h.fig("one", png, "A figure.", 9)
    h.table("one", [["Item", "Received", "Used"], ["Load", "to be given", "to be given"]], [5, 5, 5], "A table.", True)
    h.eq("one", [r"\sigma = \frac{F}{A}", r"A = \frac{\pi}{4} d^{2}"])
    h.bullets(["First point", "Second point"])
    h.h(1, "REFERENCES")
    h.references()
    h.h("app", "Appendix A - Calculations")
    h.p("Numbered equations.")
    h.save(out)
    return out


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "example.docx")
