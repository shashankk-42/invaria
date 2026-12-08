from pathlib import Path
from collections import Counter
import json
import re
import fitz
from PIL import Image, ImageDraw
from docx import Document

base=Path(__file__).resolve().parent
out=Path("report-output/edi")
data=json.loads((base/"layout.json").read_text())
doc=fitz.open(out/"Invaria_EDI_Project_Report_Submission.pdf")
d=Document(out/"Invaria_EDI_Project_Report_Submission.docx")
print("Word sections",len(d.sections),"embedded",len(d.inline_shapes),"PDF pages",len(doc),"tables",len(d.tables))
print("Text words",sum(len(p.text.split()) for p in d.paragraphs))
print("Page geometry",tuple(doc[0].rect))
text=[" ".join(p.get_text(sort=True).split()) for p in doc]
intro=next(i for i,t in enumerate(text) if t.startswith("1 INTRODUCTION"))
app=next(i for i,t in enumerate(text) if t.startswith("APPENDIX A"))
print("Intro physical page",intro+1,"first appendix physical page",app+1,"chapter count",app-intro)
foot="VIT, Department of Computer Science & Engineering- Data Science 2025-26"
for i,p in enumerate(doc):
    t=text[i]
    figs=len(p.get_image_info())
    footn = re.search(r"2025-26\s*([0-9ivxlcdm]+)\s*$",t)
    body=t.split(foot)[0] if foot in t else t
    print(i+1,"body words",len(body.split()),"figs",figs,"folio",footn.group(1) if footn else "-", t[:115].encode('ascii','replace').decode())
    if i >= intro and i < app:
        if len(body.split()) < 34: print("WARNING unexpected short body",i+1)
    if figs>2: print("WARNING image limit",i+1,figs)
    if "Error! Bookmark not defined" in t: print("WARNING bad field",i+1)
    if foot not in t: print("WARNING missing footer",i+1)
    if any(w[0]<32 or w[2]>582 or w[1]<34 or w[3]>774 for w in p.get_text('words')):
        print("WARNING outlying content",i+1)
# Fitz XML translations, such as a dash, can differ from the authoring typography.
for n,title,bookmark,expected in data["figures"]+data["tables"]:
    if not bookmark.startswith("fig_"): continue
    pattern="Figure "+n+"."
    hits=[i for i,t in enumerate(text) if pattern in t]
    if hits!=[intro+expected-1]: print("WARNING figure location",pattern,hits,expected)
assert 50<=app-intro<=60
assert len(d.inline_shapes)==len(data["figures"])
assert all(len(p.get_image_info())<=2 for p in doc)

for start in range(0,len(doc),12):
    spread=Image.new("RGB",(1472,1450),"#dce0e4")
    draw=ImageDraw.Draw(spread)
    for offset,p in enumerate(doc[start:start+12]):
        y,x=divmod(offset,4)
        at=(x*368+10,y*482+22)
        draw.text((at[0],at[1]-16),f"Page {p.number+1}",fill="#202020")
        pix=p.get_pixmap(matrix=fitz.Matrix(.56,.56),alpha=False)
        spread.paste(Image.frombytes("RGB",(pix.width,pix.height),pix.samples),at)
    spread.save(base/f"proof-{start+1:02}.png")


