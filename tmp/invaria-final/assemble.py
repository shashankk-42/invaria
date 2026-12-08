from copy import deepcopy
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from docx.text.paragraph import Paragraph
from docx.table import Table
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = Path.cwd()
OUT = ROOT / "output/invaria-publication/final"
BASE = ROOT / "output/invaria-publication/Invaria_Research_Paper_Corrected.docx"
STUDY = json.loads((HERE/"study-results.json").read_text())
ADD = json.loads((HERE/"additions.json").read_text(encoding="utf-8-sig"))
BENCH = json.loads((ROOT/"tmp/invaria-publication/benchmark.json").read_text())
MODES = ["line","identity_only","full"]
LABEL = ["Rule–file–line", "Semantic only", "Full comparison"]
TITLE = "Invaria: Coverage-Aware Comparison of Static Application-Security Findings Across Revisions"
ANON_TITLE = "When Static Security Findings Disappear Across Express Revisions"

table1 = [["Method","Exact","Decided","Correct¹","Abstain","False abs."]]
for m,label in zip(MODES,LABEL):
    r = STUDY["comparison"][m]
    table1.append([label,str(r["exact"]),str(r["decided"]),str(r["correct_decisions"]),
                   str(r["abstain"]),str(r["false_disappearances"])])
table2 = [
    ["Check or timing scope","Observed result","Denominator"],
    ["Original / shifted refs accepted","6 / 6 each","6 each"],
    ["Invalid edits rejected","18 / 18","18 edits"],
    ["Stale ranges rejected","6 / 6","6 bundles"],
    ["Consistent substitutes accepted","6 / 6","6 bundles"],
    ["Direct analysis p50, 10 → 200", "2.30 → 41.86 ms","21 per size"],
    ["Worker p50, 10 → 200", "439.97 → 536.62 ms","21 per size"],
    ["44-pair batch p50 / p95",
     f"{STUDY['comparison_batch_ms']['p50']:.2f} / {STUDY['comparison_batch_ms']['p95']:.2f} ms","31 batches"]
]
cap1 = "TABLE I. FOCAL DECISIONS ACROSS 44 CONTROLLED CASES"
cap2 = "TABLE II. EXCERPT VERIFICATION AND COMPONENT TIMING"
note1 = "¹ Correct among decided cases. False abs. counts incorrect no-longer-reported decisions."
note2 = "Shifted references use consistently updated source and intervals. Timing ranges show the 10- and 200-file endpoints."
capfig2 = "Fig. 2. Focal outcomes by comparator. Extra rows are excluded."
new_refs = [
    "[11] J. Spacco, D. Hovemeyer, and W. Pugh, “Tracking defect warnings across versions,” in Proc. MSR, 2006, pp. 133–136, doi: 10.1145/1137983.1138014.",
    "[12] J. Li and J. Yang, “Tracking the evolution of static code warnings: The state-of-the-art and a better approach,” arXiv:2210.02651, rev. 2024. https://arxiv.org/abs/2210.02651",
    "[13] GitHub, “SARIF support for code scanning,” GitHub Docs. https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support"
]

def plot():
    fig, ax = plt.subplots(figsize=(3.23,1.98))
    fig.subplots_adjust(left=.27,right=.98,bottom=.22,top=.69)
    y = [2,1,0]
    groups = []
    for m in MODES:
        n = STUDY["comparison"][m]
        groups.append([n["correct_decisions"], n["abstain"]-n["avoidable_abstentions"],
                       n["decided"]-n["correct_decisions"], n["avoidable_abstentions"]])
    left = [0,0,0]
    colors = ["#325d79","#91bbcb","#bb7540","#d8c592"]
    labels = ["Correct decision", "Expected unknown", "Incorrect decision", "Avoidable unknown"]
    for i,(label,color) in enumerate(zip(labels,colors)):
        values = [row[i] for row in groups]
        ax.barh(y,values,left=left,color=color,label=label,height=.55,edgecolor="white",linewidth=.6)
        for pos,l,n in zip(y,left,values):
            if n: ax.text(l+n/2,pos,str(n),ha="center",va="center",fontsize=7,
                          color="white" if i in (0,2) else "#172637")
        left = [l+n for l,n in zip(left,values)]
    ax.set(yticks=y,yticklabels=LABEL,xlim=(0,44),xticks=[0,11,22,33,44])
    ax.tick_params(length=0,labelsize=6.8)
    ax.set_xlabel("Focal cases",fontsize=7)
    for s in ax.spines.values(): s.set_visible(False)
    handles,labels = ax.get_legend_handles_labels()
    fig.legend(handles,labels,loc="upper center",ncol=2,frameon=False,fontsize=6.6,
               bbox_to_anchor=(.51,.98),handletextpad=.43,columnspacing=.82)
    fig.savefig(HERE/"comparison.png",dpi=400)
    plt.close(fig)

def put_text(p, value):
    runs = p.runs
    if runs:
        first = next((r for r in runs if r.text.strip()),runs[0])
        for r in runs:
            r.text = value if r is first else ""
    else:
        p.add_run(value)

def insert(p, sample, value):
    item = deepcopy(sample._p)
    p._p.addnext(item)
    new = Paragraph(item, p._parent)
    put_text(new,value)
    return new

def metric(value):
    return value.format(cp50=f"{STUDY['comparison_batch_ms']['p50']:.2f}",
                        cp95=f"{STUDY['comparison_batch_ms']['p95']:.2f}")

def set_table(table, records, widths):
    while len(table.rows) > len(records):
        table._tbl.remove(table.rows[-1]._tr)
    while len(table.rows) < len(records):
        table._tbl.append(deepcopy(table.rows[-1]._tr))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for i,col in enumerate(table.columns):
        col.width = Inches(widths[i] if i < len(widths) else 0.06)
    for idx,vals in enumerate(records):
        row=table.rows[idx]
        for j,c in enumerate(row.cells):
            c.width=Inches(widths[j] if j<len(widths) else 0.06)
            p=c.paragraphs[0]
            put_text(p, vals[j] if j<len(vals) else "")
            p.paragraph_format.space_before=Pt(0)
            p.paragraph_format.space_after=Pt(0)
            p.paragraph_format.line_spacing=Pt(10)
            for r in p.runs:
                r.font.size=Pt(7.6)
                r.bold=idx==0
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j==0 else WD_ALIGN_PARAGRAPH.CENTER
    if len(widths)<len(table.columns):
        for col in list(table._tbl.tblGrid)[len(widths):]:
            table._tbl.tblGrid.remove(col)
        for row in table.rows:
            for cell in list(row._tr.tc_lst)[len(widths):]:
                row._tr.remove(cell)

def author_doc():
    doc = Document(BASE)
    original = doc.paragraphs
    starts = {p.text:p for p in original if p.text}
    by_prefix = lambda prefix: next(p for t,p in starts.items() if t.startswith(prefix))
    normal = by_prefix("The parser supports a subset")
    sub = by_prefix("A. Evaluation set")
    cap_table = by_prefix("TABLE I. LOCAL")
    cap_chart = by_prefix("Fig. 2.")
    chart = Paragraph(cap_chart._p.getprevious(),cap_chart._parent)
    by_prefix("Abstract:").runs[1].text = " " + ADD["abstract"]
    by_prefix("I. INTRODUCTION").paragraph_format.keep_with_next = True
    put_text(original[0], TITLE)
    put_text(by_prefix("B. Metrics"),"C. Metrics")
    measured = by_prefix("C. Measured outputs")
    put_text(measured,"D. Measured outcomes")
    for prefix, replacement in ADD["replace"].items():
        if prefix != "On the regression split the engine matched":
            put_text(by_prefix(prefix),metric(replacement))
    anchors = {}
    for prefix, values in ADD["after"].items():
        if prefix == "On the regression split the engine matched":
            anchor = measured
        else:
            anchor = by_prefix(prefix)
        for value in values:
            value = metric(value)
            if value.startswith("§D."):
                continue
            if value.startswith("§E."):
                anchors["before_evidence"] = anchor
            anchor = insert(anchor,sub if value.startswith("§") else normal,value.lstrip("§"))
        if prefix == "On the regression split the engine matched":
            anchor=insert(anchor,normal,ADD["replace"][prefix])
    by_prefix("On the regression split the engine matched")._p.getparent().remove(by_prefix("On the regression split the engine matched")._p)
    prefix_anchor = anchors["before_evidence"]
    header1=insert(prefix_anchor,cap_table,cap1)
    table_secondary = doc.tables[1]
    primary = Table(deepcopy(table_secondary._tbl),doc._body)
    header1._p.addnext(primary._tbl)
    set_table(primary,table1,[.92,.42,.48,.49,.47,.58])
    note = insert(header1,normal,note1)
    primary._tbl.addnext(note._p)
    note.runs[0].font.size=Pt(8)
    note.paragraph_format.line_spacing=Pt(10)
    chart_heading = chart._p.xpath(".//a:blip")[0]
    chart.part.rels[chart_heading.get(qn("r:embed"))].target_part._blob = (HERE/"comparison.png").read_bytes()
    for x in chart._p.xpath(".//wp:extent|.//a:ext[@cx and @cy]"):
        x.set("cy",str(round(int(x.get("cx"))*1.98/3.23)))
    for x in chart._p.xpath(".//wp:docPr"):
        x.set("descr","Classification outcomes for three comparison policies")
        x.set("name","Classification outcomes")
    note._p.addnext(chart._p)
    chart._p.addnext(cap_chart._p)
    put_text(cap_chart,capfig2)
    put_text(cap_table,cap2)
    set_table(table_secondary,table2,[1.41,1.12,.83])
    note2_p=insert(cap_table,normal,note2)
    table_secondary._tbl.addnext(note2_p._p)
    note2_p.runs[0].font.size=Pt(8)
    note2_p.paragraph_format.line_spacing=Pt(10)
    last_ref = by_prefix("[10]")
    for value in new_refs:
        last_ref=insert(last_ref,by_prefix("[4]"),value)
    refs=by_prefix("REFERENCES")
    refs.paragraph_format.keep_with_next=True
    refs.paragraph_format.page_break_before=True
    redundant = by_prefix("A broader study would freeze")
    redundant._p.getparent().remove(redundant._p)
    suite = by_prefix("The local project suite reported")
    insert(suite,sub,"F. Component cost")
    prior_manifest = by_prefix("The version 1 manifest contains")
    put_text(prior_manifest,prior_manifest.text.replace(" Figure 2 shows the composition.",""))
    mapping={8:11,9:12,10:13,11:8,12:9,13:10}
    bibliography=[]
    for p in doc.paragraphs:
        is_ref = re.match(r"^\[(\d+)\]", p.text)
        if is_ref:
            num=int(is_ref[1])
            bibliography.append((mapping.get(num,num),p))
        if re.search(r"\[\d+\]", p.text):
            put_text(p,re.sub(r"\[(\d+)\]",lambda m: f"[{mapping.get(int(m[1]),int(m[1]))}]",p.text))
    current=refs._p
    for _,p in sorted(bibliography):
        current.addnext(p._p)
        current=p._p
    for p in doc.paragraphs:
        if p.text.startswith(("A. ","B. ","C. ","D. ","E. ","F. ","TABLE ")):
            p.paragraph_format.keep_with_next=True
    doc.core_properties.title=TITLE
    doc.core_properties.subject="Seven-page research manuscript and controlled comparison study"
    doc.save(OUT/"Invaria_Research_Paper_Final.docx")
    return doc

plot()
doc=author_doc()
print("Body words",sum(len(p.text.split()) for p in doc.paragraphs))





