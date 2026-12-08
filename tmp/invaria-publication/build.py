from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import zipfile

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Inches
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from lxml import etree
from PIL import Image

ROOT = Path.cwd()
HERE = Path(__file__).parent
OUTPUT = ROOT / "output/invaria-publication"
TEMPLATE = Path.home() / "Downloads"
RESULTS = json.loads((HERE / "benchmark.json").read_text())
COMMIT = RESULTS["commit"][:12]

def fmt(n, mode, metric="median"):
    return f"{RESULTS['scaling'][str(n)][mode][metric]:.2f}"

def substitute(text):
    return text.format(commit=COMMIT, d10=fmt(10,"direct"), d200=fmt(200,"direct"),
                       w10=fmt(10,"worker"), w200=fmt(200,"worker"))

def replace(p, value):
    runs = p.runs
    if runs:
        preferred = next((r for r in runs if r.text.strip()), runs[0])
        preferred.text = value
        for r in runs:
            if r is not preferred:
                r.text = ""
    elif value:
        p.add_run(value)

def replace_image(p, name, alt, *, natural_height=False):
    blip = p._p.xpath(".//a:blip")[0]
    rid = blip.get(qn("r:embed"))
    path = HERE / (name + ".png")
    p.part.rels[rid].target_part._blob = path.read_bytes()
    for prop in p._p.xpath(".//wp:docPr"):
        prop.set("descr", alt)
        prop.set("name", alt)
        prop.attrib.pop("title", None)
    if natural_height:
        with Image.open(path) as im:
            ratio = im.height/im.width
        for part in p._p.xpath(".//wp:extent | .//a:ext[@cx and @cy]"):
            part.set("cy",str(round(int(part.get("cx"))*ratio)))

def copy_cell_text(cell, value):
    for p in cell.paragraphs[1:]:
        replace(p, "")
    replace(cell.paragraphs[0], value)

def save(doc, filename, title, subject, authors):
    props = doc.core_properties
    props.title = title
    props.subject = subject
    props.author = authors
    props.keywords = "Invaria, static analysis, source evidence, scan comparison"
    props.comments = ""
    props.last_modified_by = ""
    props.created = datetime(2026,12,7,13,0,tzinfo=timezone.utc)
    props.modified = datetime(2026,12,7,13,0,tzinfo=timezone.utc)
    props.revision = 1
    for rel in tuple(doc.part.rels.values()):
        if rel.reltype == RT.IMAGE and not doc.part.element.xpath(f'.//a:blip[@r:embed="{rel.rId}"]'):
            del doc.part.rels[rel.rId]
    doc.save(OUTPUT / filename)
    path = OUTPUT / filename
    temp = HERE / filename
    with zipfile.ZipFile(path) as original, zipfile.ZipFile(temp,"w",zipfile.ZIP_DEFLATED) as target:
        for item in original.infolist():
            data = original.read(item.filename)
            if item.filename == "docProps/app.xml":
                root = etree.fromstring(data)
                for node in root.iter():
                    if node.tag.endswith("}lpstr") and node.text and "Hallucination" in node.text:
                        node.text = title
                data = etree.tostring(root, encoding="UTF-8",xml_declaration=True,standalone=True)
            target.writestr(item,data)
    temp.replace(path)

prior = Document(next((ROOT/"patent-output").glob("Invaria*.docx")))
applicants = [[c.text for c in row.cells] for row in prior.tables[0].rows[1:3]]
applicants[0][2] = "666, Upper Indiranagar, Bibwewadi, Pune, Maharashtra, India – 411 037"
inventors = [[c.text for c in row.cells] for row in prior.tables[1].rows[1:]]
paper_names = ["Shashank Kakad", "Soham Moholkar", "Omkar Kakade", "Yash Pardeshi"]
inventor_by_name = {row[0]:row for row in inventors}
inventor_by_name["Shashank Kakad"][3] = "shashank.kakad24@vit.edu"

def patent():
    doc = Document(TEMPLATE/"patent-draft-revised.docx")
    pars = doc.paragraphs
    content = json.loads((HERE/"patent.json").read_text(encoding="utf-8-sig"))
    for i, value in content.items():
        replace(pars[int(i)], substitute(value))
    applicant, persons, signatures, *keys = doc.tables
    for row, values in zip(applicant.rows[1:], applicants):
        for c, value in zip(row.cells, values):
            copy_cell_text(c,value.replace("\ufffd","–"))
    persons._tbl.append(deepcopy(persons.rows[-1]._tr))
    for index, width in enumerate([1.23,.8,2.34,1.71,.709]):
        persons.columns[index].width = Inches(width)
        for row in persons.rows:
            row.cells[index].width = Inches(width)
    inventor_names = [*paper_names, "Rupali Mahajan"]
    for row, name in zip(persons.rows[1:], inventor_names):
        for c, value in zip(row.cells, inventor_by_name[name]):
            copy_cell_text(c,value)
    for cell in signatures.rows[0].cells:
        for p in cell.paragraphs:
            for child in tuple(p._p):
                if child.tag != qn("w:pPr"):
                    p._p.remove(child)
        signatures.rows[0].height = Inches(.34)
    for c, name in zip(signatures.rows[1].cells,paper_names):
        copy_cell_text(c,name)
    signatures._tbl.append(deepcopy(signatures.rows[0]._tr))
    signatures._tbl.append(deepcopy(signatures.rows[1]._tr))
    for c, name in zip(signatures.rows[3].cells,["Rupali Mahajan","","",""]):
        copy_cell_text(c,name)
    pars[10].paragraph_format.keep_with_next = True
    for idx in [1,2,3,5,6,7,8,9]:
        p = pars[idx]
        p.paragraph_format.line_spacing = .55
    for idx in [14,15,19,20,23,24,28,29,33,34,37,38,48,49,58,59,62,63,73,74,77,78,81,82]:
        pars[idx].paragraph_format.keep_with_next = True
    pars[64].paragraph_format.keep_together = True
    for row in signatures.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = row._tr is not signatures.rows[-1]._tr
    pars[62].paragraph_format.keep_with_next = True
    pars[63].paragraph_format.keep_with_next = True
    fig_keys = [
      ["Browser-based selection of source repository or bundled fixture.",
       "Commit-identified, bounded source inventory and manifest.",
       "Time-limited worker for parsing source and resolving supported handlers.",
       "Typed representation of routes, handlers and application operations.",
       "Rule evaluation over graph and source observations.",
       "Correspondence check for source locations and redacted excerpts.",
       "Saved candidates, decision ledger, evidence, coverage and graph.",
       "Reviewer inspection, comparison and recorded dispositions.",
       "Machine-readable JSON or readable Markdown report."],
      ["Graph of recognized routes, handlers and affected operations.",
       "Declared business intent and observed control call metadata.",
       "Generation of candidate findings and supporting evidence records.",
       "Check for the evidence kinds required by the candidate rule.",
       "Repository-relative file paths and the available source lines.",
       "Verification of range validity and redacted excerpt correspondence.",
       "Failure reason recorded for an inadmissible candidate.",
       "Candidate passing both evidence checks.",
       "Optional guidance and model commentary with reference checks.",
       "Decision, rule, evidence references and unresolved conditions."],
      ["Persisted scan record containing source references and coverage.",
       "Optional comparison record for the same eligible target.",
       "Bounded investigation or coverage-aware comparison of records.",
       "Extracted path steps with linked evidence where available.",
       "Structured comparison with an explicit unknown outcome."]]
    for j,(table,descriptions) in enumerate(zip(keys,fig_keys),1):
        for i,(row,definition) in enumerate(zip(table.rows[1:],descriptions),1):
            copy_cell_text(row.cells[0],f"{j}.{i}")
            copy_cell_text(row.cells[1],definition)
    for idx,number,title in [(88,1,"System architecture"),(92,2,"Candidate evidence verification"),(95,3,"Saved-record investigation and comparison")]:
        replace_image(pars[idx],f"patent{number}",title)
    save(doc,"Invaria_Patent_Draft.docx",content["16"],"Preliminary technical disclosure for review",", ".join(inventor_names))

def paper():
    doc = Document(TEMPLATE/"final-paper.docx")
    pars = doc.paragraphs
    content = json.loads((HERE/"paper.json").read_text(encoding="utf-8-sig"))
    for i,value in content["p"].items():
        if int(i) == 4:
            pars[4].runs[0].text = "Abstract:"
            pars[4].runs[1].text = " " + substitute(value).removeprefix("Abstract: ")
            for run in pars[4].runs[2:]:
                run.text = ""
        else:
            replace(pars[int(i)],substitute(value))
    for i,items in content["extras"].items():
        source = pars[int(i)]
        for value in items:
            new = deepcopy(source._p)
            source._p.addnext(new)
            for j,t in enumerate(new.xpath(".//w:t")):
                t.text = value if j == 0 else ""
    for r in pars[15].runs:
        r.bold = False
        r.italic = False
    author_grid, table = doc.tables
    for c,name in zip([c for row in author_grid.rows for c in row.cells],paper_names):
        replace(c.paragraphs[0],name)
        replace(c.paragraphs[1],"Vishwakarma Institute of\nTechnology\nPune, India")
        email = c.paragraphs[2]
        for h in email._p.xpath("./w:hyperlink"):
            email._p.remove(h)
        prior_email = inventor_by_name[name][3]
        replace(email, prior_email)
    while len(table.rows) > 6:
        table._tbl.remove(table.rows[-1]._tr)
    for index, width in enumerate([.44,.53,.53,.59,.59,.61]):
        table.columns[index].width = Inches(width)
        for row in table.rows:
            row.cells[index].width = Inches(width)
    for c, val in zip(table.rows[0].cells,["Files","Direct\np50","Direct\np95","Worker\np50","Worker\np95","Resolved\nroutes"]):
        copy_cell_text(c,val)
    for n,row in zip([10,25,50,100,200],table.rows[1:]):
        cells = [str(n), *(fmt(n,mode,metric) for mode in ["direct","worker"] for metric in ["median","p95"]), str(n)]
        for c,val in zip(row.cells,cells):
            copy_cell_text(c,val)
    for idx,number,title in [(22,1,"Source evidence and scan review architecture"),(34,2,"Regression and frozen benchmark case composition"),(43,3,"Direct and worker latency by route count")]:
        replace_image(pars[idx],f"paper{number}",title,natural_height=True)
        pars[idx].paragraph_format.keep_with_next = True
    pars[42].paragraph_format.keep_with_next = True
    for i,ref in enumerate(content["refs"],1):
        replace(pars[56+i], f"[{i}] {substitute(ref)}")
    for p in pars[57+len(content["refs"]):84]:
        p._p.getparent().remove(p._p)
    save(doc,"Invaria_Research_Paper_Draft.docx",content["p"]["0"],"Conference-style research paper draft",", ".join(paper_names))

patent()
paper()



