from pathlib import Path
from shutil import copy2

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


ROOT = Path.cwd()
SOURCE = ROOT / "artifacts/FF_180_Midsem_Review_1_Updated.docx"
OUTPUT = ROOT / "artifacts/FF_180_Midsem_Review_2_Completed.docx"

copy2(SOURCE, OUTPUT)
doc = Document(OUTPUT)

group_cell = doc.tables[5].cell(0, 1)
group_paragraph = group_cell.paragraphs[0]
group_paragraph.clear()
group_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
group_run = group_paragraph.add_run("TY-B5")
group_run.bold = True
group_run.font.name = "Times New Roman"
group_run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Times New Roman")
group_run.font.size = Pt(11)

review_table = doc.tables[7]
header = review_table.cell(0, 0).paragraphs[0]
header.clear()
header.alignment = WD_ALIGN_PARAGRAPH.LEFT
header.paragraph_format.page_break_before = True
header.paragraph_format.keep_with_next = True
header.paragraph_format.tab_stops.add_tab_stop(Inches(2.05))
header.paragraph_format.tab_stops.add_tab_stop(Inches(4.45))
run = header.add_run("Review No.: 2\tGroup No.: TY-B5\tDate: 08/12/2026")
run.bold = True
run.font.name = "Times New Roman"
run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Times New Roman")
run.font.size = Pt(11)

body_cell = review_table.cell(1, 0)
for paragraph in list(body_cell.paragraphs):
    p = paragraph._element
    p.getparent().remove(p)


def add_paragraph(text, *, bold=False, title=False):
    paragraph = body_cell.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT if title else WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.space_after = Pt(7 if title else 4)
    paragraph.paragraph_format.line_spacing = 1.0
    paragraph.paragraph_format.keep_with_next = title
    run = paragraph.add_run(text)
    run.bold = bold
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(11 if title else 10.5)
    return paragraph


add_paragraph("Progress Review Report", bold=True, title=True)
add_paragraph("Work completed since Review 1:", bold=True, title=True)
add_paragraph(
    "1. Implemented Invaria as a local-first application-security review prototype with a FastAPI service, "
    "Next.js dashboard, bounded analysis worker and persistent scan reports. It accepts public repository "
    "sources or bundled fixtures and analyzes source without executing the target application."
)
add_paragraph(
    "2. Built bounded source intake and Tree-sitter parsing for supported JavaScript and TypeScript patterns. "
    "The analyzer constructs a typed source graph and generates review candidates for object-level authorization, "
    "injection, credential-like literals and configured sensitive business flows. Findings retain source excerpts "
    "and analysis-coverage information."
)
add_paragraph(
    "3. Added source-reference and excerpt verification, saved review decisions, JSON and Markdown exports, "
    "static investigation paths, and comparison of compatible saved scans. An optional local Gemma review can "
    "provide advisory context; deterministic findings remain available without model inference."
)
add_paragraph(
    "4. The latest full automated run completed with 91 tests passing and one opt-in integration test skipped. "
    "In the controlled comparison study, the full coverage-aware policy matched 40 of 44 authored focal cases, "
    "with zero incorrect-disappearance outcomes and 24 abstentions. The line-based baseline matched 24 cases "
    "and produced 20 incorrect disappearances. These authored fixtures measure policy behavior, not field "
    "detection accuracy."
)
add_paragraph("Scope reconciliation and remaining work:", bold=True, title=True)
add_paragraph(
    "The initial proposal described GitHub Pull Request webhooks and comments, Neo4j, Redis and Claude. "
    "The implemented version narrowed this to repository or fixture submission, a typed JSON graph saved "
    "with relational scan records, a bounded in-process queue and optional local Gemma assistance. GitHub PR "
    "automation, Neo4j and hosted Claude integration were not completed and are not reported as implemented. "
    "The 44-case experiment compares analysis policies; it is not an evaluation against Snyk or Semgrep or an "
    "independently labeled CVE benchmark. Next priorities are broader framework coverage, independent "
    "repository-history evaluation and any approved deployment integrations."
)

doc.core_properties.title = "FF No. 180 Project Registration and Progress Review"
doc.core_properties.comments = "Review 2 completed from implemented Invaria project evidence; guide signature remains for approval."
doc.save(OUTPUT)
print(OUTPUT)
