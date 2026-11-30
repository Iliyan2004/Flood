"""Convert a paper manuscript.md to .docx (headings, paragraphs, bold/italic/code, lists, tables), embedding each figure
right after the figure-list line that names its PNG.  python md_to_docx.py <paper folder> [out.docx]"""
import os, re, sys
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

INLINE = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")


def add_runs(p, text):
    text = text.replace("\\*", "*")
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            p.add_run(part[2:-2]).bold = True
        elif part.startswith("`") and part.endswith("`"):
            r = p.add_run(part[1:-1]); r.font.name = "Consolas"; r.font.size = Pt(9.5)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            p.add_run(part[1:-1]).italic = True
        else:
            p.add_run(part)


def table(doc, rows):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    cells = [r for r in cells if not all(re.fullmatch(r":?-{2,}:?", c) for c in r)]
    n = max(len(r) for r in cells)
    t = doc.add_table(rows=len(cells), cols=n); t.style = "Table Grid"
    for i, r in enumerate(cells):
        for j in range(n):
            par = t.cell(i, j).paragraphs[0]; add_runs(par, r[j] if j < len(r) else "")
            for run in par.runs:
                run.font.size = Pt(8.5)
                if i == 0:
                    run.bold = True
    doc.add_paragraph()


def convert(folder, out):
    md = open(os.path.join(folder, "manuscript.md")).read().splitlines()
    figdir = os.path.join(folder, "figures")
    doc = Document()
    st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)
    i = 0
    while i < len(md):
        line = md[i]
        if line.strip() == "---" or not line.strip():
            i += 1; continue
        if line.startswith("|"):
            rows = []
            while i < len(md) and md[i].startswith("|"):
                rows.append(md[i]); i += 1
            table(doc, rows); continue
        m = re.match(r"(#{1,4}) (.*)", line)
        if m:
            lvl = len(m.group(1)); h = doc.add_heading(level=0 if lvl == 1 else lvl - 1)
            add_runs(h, m.group(2)); i += 1; continue
        m = re.match(r"(\s*)([-*]|\d+\.) (.*)", line)
        if m:
            if m.group(2)[0].isdigit():
                p = doc.add_paragraph(); p.paragraph_format.left_indent = Inches(0.35 + 0.3 * (len(m.group(1)) >= 2))
                p.paragraph_format.first_line_indent = Inches(-0.25); p.add_run(m.group(2) + " "); add_runs(p, m.group(3))
            else:
                p = doc.add_paragraph(style="List Bullet 2" if len(m.group(1)) >= 2 else "List Bullet"); add_runs(p, m.group(3))
            for png in re.findall(r"`?([\w\-]+\.png)`?", m.group(3)):
                path = os.path.join(figdir, png)
                if os.path.exists(path):
                    doc.add_picture(path, width=Inches(6.0))
                    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            i += 1; continue
        buf = [line.strip()]; i += 1
        while i < len(md) and md[i].strip() and not re.match(r"(#|\||\s*[-*] |\s*\d+\. |---)", md[i]):
            buf.append(md[i].strip()); i += 1
        add_runs(doc.add_paragraph(), " ".join(buf))
    doc.save(out)
    return out


if __name__ == "__main__":
    f = sys.argv[1]; o = sys.argv[2] if len(sys.argv) > 2 else os.path.join(f, os.path.basename(f.rstrip("/")) + ".docx")
    print(convert(f, o))
