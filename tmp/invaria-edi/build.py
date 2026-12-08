from collections import Counter
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
OUT = ROOT/"report-output/edi"
OUT_DOCX = OUT/"Invaria_EDI_Project_Report_Submission.docx"
TITLE = "INVARIA: EVIDENCE-FIRST APPLICATION SECURITY REVIEW"
NAMES = ["Shashank Kakad","Soham Moholkar","Omkar Kakade","Yash Pardeshi"]
GUIDE = "Prof Nitin Sakhare"
ACADEMIC_YEAR = "2025-26"  # Matches the academic year specified by the supplied EDI template.
EXAM_FIELD = "EXAM NO. __________________"
CERTIFICATE_DATE = "08 December 2026"  # Tomorrow's stated submission date.
TABLES = json.loads((HERE/"tables.json").read_text(encoding="utf-8-sig"))
FIGURES = {
 "overview":"Invaria review workflow","incremental":"Incremental software development model",
 "architecture":"Invaria system architecture","context":"Context diagram (level 0)",
 "dfd1":"Data flow diagram (level 1)","dfd2":"Evidence processing data flow (level 2)",
 "erd":"Entity relationship diagram of persisted records","usecase":"UML use case model",
 "sequence":"UML sequence for a saved scan","deploy":"Component and deployment view",
 "state":"Scan and Studio job state model","classes":"Logical scan, finding and evidence class relationships",
 "tasks":"Project task dependencies","timeline":"Repository milestones and report work",
 "intake":"Bounded source intake and extraction","gate":"Rule and excerpt checks",
 "path":"Static path with source-linked operation","comparisonplot":"Focal comparison outcomes across the 44 controlled cases",
 "timings":"Measured analyzer and isolated-worker latency","livefindings":"Completed bundled authorization scan in the workspace",
 "liveevidence":"Source evidence and static playback in the live finding panel",
 "livecompare":"Saved comparison of the two bundled authorization scans",
}
LEGENDS = {
 "architecture":"Solid arrows indicate the deterministic flow. Dashed arrows indicate separate contextual or advisory inputs.",
 "dfd1":"A business upload follows its own context path and cannot supply source evidence.",
 "dfd2":"The inventory is reused for excerpt verification. The verdict applies only to the supported source observation.",
 "erd":"PK denotes a primary key and FK denotes a foreign key. A Studio job can use a second scan as its baseline.",
 "deploy":"The verified local profile uses ports 3001 and 8001. The model branch is optional.",
 "timeline":"Dates refer to repository milestones; the chart does not represent recorded effort or exact task durations.",
 "comparisonplot":"The correct decision categories exclude abstentions. Expected and avoidable unknown outcomes are shown separately.",
 "timings":"Each mode uses its own vertical scale. Latency excludes repository retrieval, inference and interface time.",
 "livefindings":"Captured from the running local deployment. The source is a bundled fixture.",
 "liveevidence":"The panel represents saved static observations from the bundled fixture.",
 "livecompare":"The displayed classification applies to the saved scans and their observed analysis coverage.",
}
REFS = [
 "Invaria project, source repository, documentation and test suite, revision 7ddce1c2900946e75e3ca12347e4a537d5250ec1. https://github.com/shashankk-42/invaria",
 "OWASP Foundation, API1:2023 Broken Object Level Authorization, OWASP API Security Top 10, 2023. https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/",
 "MITRE, CWE-639: Authorization Bypass Through User-Controlled Key, Common Weakness Enumeration. https://cwe.mitre.org/data/definitions/639.html",
 "V. B. Livshits and M. S. Lam, “Finding security vulnerabilities in Java applications with static analysis,” 14th USENIX Security Symposium, pp. 271–286, 2005.",
 "F. Yamaguchi, N. Golde, D. Arp, and K. Rieck, “Modeling and discovering vulnerabilities with code property graphs,” IEEE Symposium on Security and Privacy, pp. 590–604, 2014. doi:10.1109/SP.2014.44.",
 "Tree-sitter, “Introduction,” project documentation. https://tree-sitter.github.io/tree-sitter/",
 "GitHub, “About code scanning with CodeQL,” GitHub Docs. https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-code-scanning",
 "Semgrep, “Overview of taint analysis,” Semgrep documentation. https://docs.semgrep.dev/writing-rules/data-flow/taint-mode/overview",
 "OASIS, Static Analysis Results Interchange Format (SARIF), Version 2.1.0, OASIS Standard, March 2020.",
 "J. Spacco, D. Hovemeyer, and W. Pugh, “Tracking defect warnings across versions,” Proceedings of MSR, pp. 133–136, 2006. doi:10.1145/1137983.1138014.",
 "J. Li and J. Yang, “Tracking the evolution of static code warnings: the state-of-the-art and a better approach,” arXiv:2210.02651, revised 2024.",
 "GitHub, “SARIF support for code scanning,” GitHub Docs. https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support",
 "S. Kakad, S. Moholkar, O. Kakade, and Y. Pardeshi, “Invaria: Coverage-Aware Comparison of Static Application-Security Findings Across Revisions,” seven-page author manuscript and controlled study artifact, unpublished.",
 "P. E. Black, The Software Assurance Reference Dataset (SARD), NIST IR 8561, January 2025. doi:10.6028/NIST.IR.8561.",
 "Invaria project team, “Computer-Implemented System and Method for Verifying Source Evidence and Comparing Static Application-Security Findings,” unpublished preliminary technical disclosure."
]

pages=[]
chapter=None
for name in ("part1.txt","part2.txt"):
    raw=(HERE/name).read_text(encoding="utf-8-sig")
    for line in raw.splitlines():
        if line.startswith("# "):
            chapter=line[2:]
            continue
        if line.startswith("## "):
            if not chapter: raise AssertionError("Missing chapter")
            pages.append({"section":line[3:],"chapter":chapter,"lines":[]})
        elif pages:
            pages[-1]["lines"].append(line)
assert len(pages)==52,len(pages)
assert Counter(p["chapter"].split()[0] for p in pages)==dict(zip("123456789",[4,5,7,9,6,8,5,5,3]))

# Derive the manual TOC and figure/table lists from the authored section and exhibit order.
toc=[]
lists={"fig":[],"table":[]}
entries={}
prev=""
counts=Counter()
for page_num,p in enumerate(pages,1):
    ch=p["chapter"].split()[0]
    if prev!=ch:
        toc.append((p["chapter"],f"ch{ch}",page_num,0))
    prev=ch
    toc.append((p["section"],f"sec{page_num}",page_num,1))
    sub=0
    for line in p["lines"]:
        if line.startswith("### "):
            sub+=1
            toc.append((line[4:],f"s{page_num}_{sub}",page_num,2))
        if line.startswith(("@fig ","@table ")):
            kind,key=line[1:].split()
            counts[ch,kind]+=1
            num=f"{ch}.{counts[ch,kind]}"
            title=FIGURES[key] if kind=="fig" else TABLES[key][0]
            entry=(num,title,f"{kind}_{key}",page_num)
            lists[kind].append(entry)
            entries[key]=entry
for n,title in enumerate(["APPENDIX A  PROBLEM FEASIBILITY AND COMPLEXITY",
    "APPENDIX B  PAPER PUBLICATION DETAILS","APPENDIX C  PLAGIARISM REPORT","REFERENCES"],53):
    toc.append((title,f"end{n}",n,0))

doc=Document(HERE/"EDI_Source.docx")
body=doc._element.body
for node in list(body):
    if node.tag!=qn("w:sectPr"): body.remove(node)

def elem(tag,**attrs):
    el=OxmlElement('w:'+tag)
    for k,v in attrs.items(): el.set(qn('w:'+k),str(v))
    return el

def font(run, size=12, bold=False):
    run.font.name="Times New Roman"
    run.font.size=Pt(size)
    run.font.bold=bold
    run.font.color.rgb=RGBColor(0,0,0)
    return run

def style(name, size, before=0,after=0,bold=False,align=WD_ALIGN_PARAGRAPH.LEFT):
    try: s=doc.styles[name]
    except KeyError: s=doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
    s.base_style=None
    s.font.name="Times New Roman"
    s.font.size=Pt(size)
    s.font.bold=bold
    s.font.italic=False
    s.font.color.rgb=RGBColor(0,0,0)
    s.paragraph_format.alignment=align
    s.paragraph_format.left_indent=Pt(0)
    s.paragraph_format.right_indent=Pt(0)
    s.paragraph_format.first_line_indent=Pt(0)
    s.paragraph_format.space_before=Pt(before)
    s.paragraph_format.space_after=Pt(after)
    s.paragraph_format.line_spacing=1.5
    s.paragraph_format.keep_together=False
    s.paragraph_format.keep_with_next=False
    s.paragraph_format.page_break_before=False
    return s

style("Normal",12,after=18,align=WD_ALIGN_PARAGRAPH.JUSTIFY).paragraph_format.first_line_indent=Inches(.24)
style("EDI Chapter",14,after=20,bold=True,align=WD_ALIGN_PARAGRAPH.CENTER).paragraph_format.keep_with_next=True
style("EDI Section",12,before=4,after=12,bold=True).paragraph_format.keep_with_next=True
style("EDI Subsection",12,before=5,after=7,bold=True).paragraph_format.keep_with_next=True
style("EDI Plain",12,after=8)
style("EDI Front",12,after=0,align=WD_ALIGN_PARAGRAPH.CENTER)
style("EDI Figure",12,before=3,after=2,align=WD_ALIGN_PARAGRAPH.CENTER).paragraph_format.keep_with_next=True
style("EDI Caption",12,before=3,after=4,align=WD_ALIGN_PARAGRAPH.CENTER)
style("EDI Legend",10,after=9,align=WD_ALIGN_PARAGRAPH.CENTER)
style("EDI Table",10.5)
style("EDI Index",11,after=1)
style("EDI Reference",11,after=7)
style("EDI Footer",10,align=WD_ALIGN_PARAGRAPH.CENTER)

start=doc.sections[0]
def geometry(s):
    s.page_width=Inches(8.5)
    s.page_height=Inches(11)
    s.top_margin=Inches(1)
    s.left_margin=Inches(1.5)
    s.right_margin=Inches(1)
    s.bottom_margin=Inches(1.25)
    s.footer_distance=Inches(.42)
    s.header_distance=Inches(.45)
geometry(start)

for heading in ("EDI Chapter","EDI Section","EDI Subsection"):
    level={"EDI Chapter":0,"EDI Section":1,"EDI Subsection":2}[heading]
    fmt=doc.styles[heading].element.get_or_add_pPr()
    fmt.append(elem("outlineLvl",val=level))

def page(p):
    p.paragraph_format.page_break_before=True
    return p

def txt(value, name="Normal"):
    p=doc.add_paragraph(value,name)
    return p

def front(value="",size=12,bold=False,after=0,before=0):
    p=txt("","EDI Front")
    p.paragraph_format.space_after=Pt(after)
    p.paragraph_format.space_before=Pt(before)
    font(p.add_run(value),size,bold)
    return p

bookmark_id=0
def mark(p,key):
    global bookmark_id
    bookmark_id+=1
    p._p.insert(1 if p._p.pPr is not None else 0,elem("bookmarkStart",id=bookmark_id,name=key))
    p._p.append(elem("bookmarkEnd",id=bookmark_id))

def field(p,code,value):
    el=elem("fldSimple",instr=code)
    r=elem("r")
    t=elem("t")
    t.text=str(value)
    r.append(t)
    el.append(r)
    p._p.append(el)

def number_section(fmt, start_page=1, left=1.5, right=1.0):
    s=doc.add_section(WD_SECTION.NEW_PAGE)
    geometry(s)
    s.left_margin=Inches(left)
    s.right_margin=Inches(right)
    s.footer.is_linked_to_previous=False
    s.header.is_linked_to_previous=False
    s.different_first_page_header_footer=False
    pr=s._sectPr
    for item in pr.xpath("./w:pgNumType"): pr.remove(item)
    n=elem("pgNumType",fmt=fmt,start=start_page)
    adj=pr.xpath("./w:cols")
    if adj: adj[0].addprevious(n)
    else: pr.append(n)
    p=s.footer.paragraphs[0]
    p.style="EDI Footer"
    p.add_run("VIT, Department of Computer Science & Engineering- Data Science 2025-26")
    p.paragraph_format.line_spacing=1
    p=s.footer.add_paragraph(style="EDI Footer")
    p.paragraph_format.line_spacing=1
    field(p," PAGE ", "i" if fmt=="lowerRoman" else 1)
    return s

def fixed_table(records, widths, header=True):
    t=doc.add_table(rows=0,cols=len(widths))
    t.alignment=WD_TABLE_ALIGNMENT.CENTER
    t.autofit=False
    for i,w in enumerate(widths): t.columns[i].width=Inches(w)
    pr=t._tbl.tblPr
    borders=elem("tblBorders")
    for token in ["top","left","bottom","right","insideH","insideV"]:
        borders.append(elem(token,val="single",sz=5,color="777777"))
    pr.append(borders)
    for j,values in enumerate(records):
        r=t.add_row()
        tp=r._tr.get_or_add_trPr()
        tp.append(elem("cantSplit"))
        if header and j==0: tp.append(elem("tblHeader"))
        for i,(value,w) in enumerate(zip(values,widths)):
            c=r.cells[i]
            c.width=Inches(w)
            c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if header and j==0: c._tc.get_or_add_tcPr().append(elem("shd",fill="E6E6E6"))
            p=c.paragraphs[0]
            p.style="EDI Table"
            p.paragraph_format.line_spacing=1.15
            p.paragraph_format.space_before=Pt(3)
            p.paragraph_format.space_after=Pt(3)
            if j==0 and header: p.paragraph_format.keep_with_next=True
            font(p.add_run(value),10.5,header and j==0)
    return t

def add_cover(is_front):
    first=front("A PRELIMINARY REPORT ON",12,True,after=22,before=31)
    if is_front: page(first)
    front(TITLE,16,True,after=22)
    front("SUBMITTED TO THE\nVISHWAKARMA INSTITUTE OF TECHNOLOGY, PUNE\nIN THE PARTIAL FULFILLMENT OF THE REQUIREMENTS\nFOR THE TERM WORK SUBMISSION OF TY PROJECT WORK 1",12,after=20)
    front("SUBMITTED BY",12,True,after=12)
    for n in NAMES:
        front(f"{n.upper()}     {EXAM_FIELD}",12,True,after=4)
    front("DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING – DATA SCIENCE",16,True,before=18,after=9)
    front("BRACT’S\nVISHWAKARMA INSTITUTE OF TECHNOLOGY, PUNE.",12,True,after=8)
    front(f"ACADEMIC YEAR {ACADEMIC_YEAR}",12,True)

cover_footer=start.footer.paragraphs[0]
cover_footer.style="EDI Footer"
cover_footer.add_run("VIT, Department of Computer Science & Engineering- Data Science 2025-26")
add_cover(False)
add_cover(True)
number_section("lowerRoman")
front("CERTIFICATE",14,True,after=24,before=20)
front("This is to certify that the project report entitled",12,after=14)
front("“"+TITLE+"”",12,True,after=20)
front("Submitted by",12,after=12)
for n in NAMES: front(f"{n.upper()}     {EXAM_FIELD}",12,True,after=4)
txt("The above students are bonafide students of this institute. The project work has been carried out under the supervision of Prof Nitin Sakhare for the partial fulfilment of the requirements of Savitribai Phule Pune University as stated in the EDI certificate format.","EDI Plain")
p=txt("","EDI Plain")
p.paragraph_format.space_before=Pt(46)
p.paragraph_format.tab_stops.add_tab_stop(Inches(3.55))
p.add_run("________________________\t________________________\n")
p.add_run("Prof Nitin Sakhare\tHead of Department\n")
p.add_run("Guide, Department of CSE–DS\tDepartment of CSE–DS")
txt(f"Place: Pune\nDate: {CERTIFICATE_DATE}","EDI Plain")

page(front("ACKNOWLEDGEMENT",14,True,after=21,before=21))
txt("We thank Prof Nitin Sakhare, our faculty guide, and the Department of Computer Science and Engineering – Data Science at Vishwakarma Institute of Technology, Pune, for the opportunity to develop and present this EDI project.")
txt("We acknowledge the open-source maintainers whose libraries and documentation support the prototype. The project uses their work for parsing, application development, persistence and testing. We also acknowledge the team effort involved in implementing the analyzer, reviewing its evidence, and documenting the findings and limits of the demonstration.")
for n in NAMES: front(n.upper(),12,True,after=6)

# Give the abstract its own narrower text block while preserving the preliminary
# roman folio sequence. The surrounding preliminary matter retains template margins.
number_section("lowerRoman",start_page=3,left=.75,right=.75)
front("ABSTRACT",14,True,after=21,before=21)
txt("Application-security review often requires a maintainer to connect an endpoint, its underlying operation and the relevant evidence across multiple files. Invaria is a local review prototype that extracts supported Express routes and related JavaScript and TypeScript structure, identifies static candidates and ties their evidence to a revision-backed source snapshot.")
txt("The project applies the INVARIANT evidence policy, verifies redacted excerpts, records coverage and stores the result for human review. Investigation Studio can present a bounded source-linked path and compare related saved scans. A local model can optionally explain verified observations. The deterministic report remains available without inference.")
txt("The live deployment demonstrated the review workflow on bundled fixtures. The repository test run recorded 91 passes and one skip. In a separate 44-case controlled study, the complete comparator matched 40 expected outcomes and produced no incorrect disappearances, with 24 abstentions. The comparison data use authored fixtures and do not establish detection accuracy across independently labeled applications.")

def index_row(value,key,num,level=0):
    p=txt("","EDI Index")
    p.paragraph_format.left_indent=Inches(.18*level)
    p.paragraph_format.line_spacing=1.2
    p.paragraph_format.tab_stops.add_tab_stop(Inches(5.92),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
    font(p.add_run(value),11,level==0)
    p.add_run("\t")
    field(p,f" PAGEREF {key} \\h ",num)
    return p

pref=[("LIST OF ABBREVIATIONS","abbrev","viii",0),("LIST OF FIGURES","figlist","ix",0),
      ("LIST OF TABLES","tablist","x",0)]
sections=pref+toc
# Restore the original template margins for contents and front-matter indexes.
number_section("lowerRoman",start_page=4,left=1.5,right=1.0)
for i in range(0,len(sections),27):
    heading=front("TABLE OF CONTENTS" if i==0 else "TABLE OF CONTENTS (CONTINUED)",14,True,after=13)
    if i: page(heading)
    p=txt("CHAPTER / SECTION\tPAGE","EDI Index")
    p.paragraph_format.tab_stops.add_tab_stop(Inches(5.92),WD_TAB_ALIGNMENT.RIGHT)
    p.runs[0].bold=True
    for row in sections[i:i+27]: index_row(*row)

page(marked:=front("LIST OF ABBREVIATIONS",14,True,after=16))
mark(marked,"abbrev")
abbrev=[["Abbreviation","Meaning"],["API","Application Programming Interface"],["AST","Abstract Syntax Tree"],
 ["BOLA","Broken Object-Level Authorization"],["BFS","Breadth-First Search"],["CE","Community Edition"],
 ["CWE","Common Weakness Enumeration"],["DFD","Data Flow Diagram"],["EDI","Engineering Design and Innovation"],
 ["ERD","Entity Relationship Diagram"],["FK","Foreign Key"],["FR","Functional Requirement"],["HTTP","Hypertext Transfer Protocol"],
 ["INVARIANT","Invariant-based Networked Verification and Attack-path Reasoning"],
 ["JSON","JavaScript Object Notation"],["LLM","Large Language Model"],["NFR","Nonfunctional Requirement"],
 ["PK","Primary Key"],["RAG","Retrieval-Augmented Generation"],["SARIF","Static Analysis Results Interchange Format"],
 ["SDLC","Software Development Life Cycle"],["SRS","Software Requirements Specification"],
 ["UI","User Interface"],["UML","Unified Modeling Language"]]
fixed_table(abbrev,[1.25,4.75])

for kind,key in [("fig","figlist"),("table","tablist")]:
    page(p:=front("LIST OF FIGURES" if kind=="fig" else "LIST OF TABLES",14,True,after=16))
    mark(p,key)
    for num,title,bm,pg in lists[kind]:
        index_row(f"{num}  {title}",bm,pg,1)

number_section("decimal",start_page=1,left=.75,right=.75)
build_pages=[]
prev=""
for i,item in enumerate(pages,1):
    chapter=item["chapter"]
    ch=chapter.split()[0]
    if ch!=prev:
        h=txt(chapter,"EDI Chapter")
        if i!=1: page(h)
        mark(h,f"ch{ch}")
    parts=item["section"].split()[0].count(".")
    h=txt(item["section"] if parts>1 else item["section"].upper(),
          "EDI Subsection" if parts>1 else "EDI Section")
    if ch==prev: page(h)
    mark(h,f"sec{i}")
    prev=ch
    sub=0
    for line in item["lines"]:
        if not line.strip(): continue
        if line.startswith("### "):
            sub+=1
            title=line[4:]
            is_sub=title.split()[0].count(".")>1
            mark(txt(title if is_sub else title.upper(),"EDI Subsection" if is_sub else "EDI Section"),
                 f"s{i}_{sub}")
        elif line.startswith("@fig "):
            key=line.split()[1]
            serial,title,bm,_=entries[key]
            path=HERE/(key+".png")
            with Image.open(path) as im: shape=im.height/im.width
            max_h=4.3 if key.startswith("live") else 2.85
            width=min(5.95,max_h/shape)
            pic=txt("","EDI Figure").add_run().add_picture(str(path),width=Inches(width))
            pic._inline.docPr.set("descr",title)
            caption=txt(f"Figure {serial}. {title}","EDI Caption")
            if key in LEGENDS:
                caption.paragraph_format.keep_with_next=True
            mark(caption,bm)
            if key in LEGENDS: txt(LEGENDS[key],"EDI Legend")
        elif line.startswith("@table "):
            key=line.split()[1]
            serial,title,bm,_=entries[key]
            p=txt(f"Table {serial}. {title}","EDI Caption")
            p.paragraph_format.keep_with_next=True
            mark(p,bm)
            records=TABLES[key][1:]
            col=len(records[0])
            widths=[2.0,4.0] if col==2 else [1.35,1.80,2.85] if col==3 else [1.65,.64,.80,.78,2.13]
            fixed_table(records,widths)
        else:
            txt(line)

def appendix(n,title): mark(page(txt(title,"EDI Chapter")),f"end{n}")
appendix(53,"APPENDIX A  PROBLEM FEASIBILITY AND COMPLEXITY")
txt("The feasibility questions here concern explicit models constructed from supported source. In the fixed directed graph G = (V, E), define the reachability question as whether a target operation is reachable from a given route along supported edges. Standard breadth-first reachability on an explicitly materialized graph runs in time proportional to the number of vertices and edges and uses memory proportional to the number of vertices when represented by adjacency lists and a visited set. That decision problem belongs to P.")
txt("The prototype uses a bounded path enumerator with per-path history, not a single global visited set. Multiple simple path prefixes may revisit the same vertex through different histories. With maximum depth h and maximum out-degree d, a coarse bound on explored prefixes without the visit cap is the sum 1 + d + d² + … + dʰ. The implementation also imposes a visit budget and bounds returned paths. A result marked incomplete describes a limit on the evidence it can provide. It does not prove the absence of another path.")
txt("The evidence admission check is a conjunction of explicit predicates. The required evidence kinds must be a subset of observed kinds, the relative file must exist in the inventory, and the redacted text at the stated interval must equal the saved excerpt. Given indexed files and bounded intervals, these finite checks are directly computable. Arbitrary program semantics or unbounded invariant satisfiability are outside this formalization. No claim of NP-hardness or NP-completeness is made for the modeled checks.")
fixed_table([["Nomenclature","Meaning"],["G, V, E","Directed graph, vertices and edges"],["h and d","Maximum traversal depth and maximum out-degree"],["P","Decision problems solvable in polynomial time"]],[1.45,4.55])

appendix(54,"APPENDIX B  PAPER PUBLICATION DETAILS")
txt("The associated unpublished author manuscript is Invaria: Coverage-Aware Comparison of Static Application-Security Findings Across Revisions. Its authors are Shashank Kakad, Soham Moholkar, Omkar Kakade and Yash Pardeshi. The paper documents the controlled comparison study and reproducibility materials described in Chapters 7 and 8. The complete seven-page author paper accompanies this report. [13]")
def link(p,label,target):
    h=elem("hyperlink",id="")
    h.attrib.pop(qn("w:id"),None)
    h.set(qn("r:id"),p.part.relate_to(target,RT.HYPERLINK,is_external=True))
    r=elem("r")
    rpr=elem("rPr")
    rpr.append(elem("u",val="single"))
    r.append(rpr)
    t=elem("t"); t.text=label;r.append(t);h.append(r);p._p.append(h)

p=txt("Companion paper  ","EDI Plain")
link(p,"Invaria research paper (author PDF)","Invaria_Research_Paper_Companion.pdf")
fixed_table([["Publication item","Status"],["Prospective venue","ICSME Research Track identified in the manuscript planning record"],["Conference or journal decision","No submitted, accepted or published outcome is documented in the supplied project materials."],["Reviewer comments","No comments provided"],["Publication certificate","No certificate provided"],["Research paper","Complete author manuscript supplied as companion PDF"],["Patent disclosure","Preliminary unpublished draft"]],[1.85,4.15])
txt("The separate patent draft is a technical disclosure concerning verified source evidence and static finding comparison. It is supporting project context. The report makes no claim that an application was filed or that a patent was granted. [15]")

appendix(55,"APPENDIX C  PLAGIARISM REPORT")
txt("This appendix is reserved for the institution-approved plagiarism or similarity report for the final version of this project report. Attach the complete official result and retain the checking service, date and reported score shown on that record.")
fixed_table([["Field","Submission record"],["Checking service","________________________"],["Date checked","________________________"],["Similarity result","________________________"],["Official report","Attach complete report here"]],[1.8,4.2])

appendix(56,"REFERENCES")
for i,ref in enumerate(REFS,1):
    p=txt(f"[{i}] {ref}","EDI Reference")
    p.paragraph_format.left_indent=Inches(.28)
    p.paragraph_format.first_line_indent=Inches(-.28)
    p.paragraph_format.line_spacing=1.0
    p.paragraph_format.space_after=Pt(5)

doc.core_properties.title="Invaria EDI Project Report"
doc.core_properties.subject="Vishwakarma Institute of Technology EDI report draft"
doc.core_properties.author=", ".join(NAMES)
doc.core_properties.comments=""
doc.save(OUT_DOCX)
(HERE/"layout.json").write_text(json.dumps({"toc":toc,"figures":lists["fig"],"tables":lists["table"]},indent=2),encoding="utf-8")
print(f"{len(pages)} designed chapter pages; {len(lists['fig'])} figures; {len(lists['table'])} chapter tables")




