from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


def set_vert_align(cell, val="center"):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    vAlign = OxmlElement("w:vAlign")
    vAlign.set(qn("w:val"), val)
    tcPr.append(vAlign)


def set_row_height(row, height_pt):
    tr = row._tr
    trPr = tr.get_or_add_trPr()
    trHeight = OxmlElement("w:trHeight")
    trHeight.set(qn("w:val"), str(int(height_pt * 20)))
    trHeight.set(qn("w:hRule"), "atLeast")
    trPr.append(trHeight)


def cell_text(cell, text, size=10, color=None, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT):
    p = cell.paragraphs[0]
    p.alignment = align
    if text:
        run = p.add_run(text)
        run.font.size = Pt(size)
        if color:
            run.font.color.rgb = RGBColor(*color)
        run.font.bold = bold


def fill_element(tbl, base_row, base_col, atomic_num, symbol, sym_color, atomic_mass, name, sym_on_left=False):
    """Fill a 3-row × 2-col block for one chemical element."""
    info_col = base_col + (1 if sym_on_left else 0)
    sym_col = base_col + (0 if sym_on_left else 1)

    cell_text(tbl.rows[base_row].cells[info_col], atomic_num, size=9)

    sym_top = tbl.rows[base_row].cells[sym_col]
    sym_bot = tbl.rows[base_row + 1].cells[sym_col]
    merged = sym_top.merge(sym_bot)
    cell_text(merged, symbol, size=36, color=sym_color, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_vert_align(merged, "center")

    cell_text(tbl.rows[base_row + 1].cells[info_col], atomic_mass, size=9)

    name_l = tbl.rows[base_row + 2].cells[base_col]
    name_r = tbl.rows[base_row + 2].cells[base_col + 1]
    merged_name = name_l.merge(name_r)
    cell_text(merged_name, name, size=9, bold=True)


doc = Document()
section = doc.sections[0]
section.top_margin = Cm(2)
section.bottom_margin = Cm(2)
section.left_margin = Cm(2.5)
section.right_margin = Cm(2.5)

p = doc.add_paragraph("Набрать текст по представленному ниже образцу")
p.runs[0].font.size = Pt(11)

# Table: 4 columns, 12 rows (4 element pairs × 3 rows each)
tbl = doc.add_table(rows=12, cols=4)
tbl.style = "Table Grid"

col_widths_cm = [3.0, 3.5, 3.0, 3.5]
for row in tbl.rows:
    for i, cell in enumerate(row.cells):
        tc = cell._tc
        tcPr = tc.get_or_add_tcPr()
        tcW = OxmlElement("w:tcW")
        twips = int(col_widths_cm[i] * 567)  # 1 cm = 567 twips
        tcW.set(qn("w:w"), str(twips))
        tcW.set(qn("w:type"), "dxa")
        tcPr.append(tcW)

# Set minimum heights per row group
row_heights = [20, 36, 14]  # pt: atomic-num row, symbol row, name row
for group in range(4):
    for ri, h in enumerate(row_heights):
        set_row_height(tbl.rows[group * 3 + ri], h)

RED = (210, 0, 0)
BLUE = (0, 0, 200)

# (row_group, atomic_num, symbol, color, mass, name, sym_on_left)
pairs = [
    (0,
     ("7",  "N",  RED,  "14,067", "АЗОТ",     False),
     ("8",  "O",  RED,  "15,999", "КИСЛОРОД",  False)),
    (1,
     ("15", "P",  RED,  "30,973", "ФОСФОР",   False),
     ("16", "S",  RED,  "32,06",  "СЕРА",      False)),
    (2,
     ("",   "V",  BLUE, "",       "ВАНАДИЙ",   True),
     ("24", "Cr", BLUE, "",       "ХРОМ",      True)),
    (3,
     ("33", "As", RED,  "74,921", "МЫШЬЯК",   False),
     ("34", "Se", RED,  "78,96",  "СЕЛЕН",     False)),
]

for row_group, e1, e2 in pairs:
    base = row_group * 3
    fill_element(tbl, base, 0, *e1)
    fill_element(tbl, base, 2, *e2)

doc.add_paragraph()

p2 = doc.add_paragraph("Создайте новый документ, наберите текст по приведенному ниже образцу:")
p2.runs[0].font.size = Pt(11)

doc.add_paragraph()

note = doc.add_paragraph(
    "[Молекулярная диаграмма: реакция фотосинтеза — "
    "CH₄ + O₂ ⇌ CO₂ + H₂O. "
    "Вставьте фигуры в Word вручную: солнце, облако, молекулы H, O, C, CO₂, H₂O.]"
)
note.runs[0].font.size = Pt(10)
note.runs[0].font.color.rgb = RGBColor(130, 130, 130)

doc.add_paragraph()

p4 = doc.add_paragraph("Сохраните документ в своей папке под именем «Фигуры»")
p4.runs[0].font.size = Pt(11)

output = "/Users/eva/PycharmProjects/PriceTracker/periodic_elements.docx"
doc.save(output)
print(f"Saved: {output}")
