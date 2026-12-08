from pathlib import Path
import re

from docx import Document
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

HERE = Path(__file__).resolve().parent
OUT = Path('output/invaria-publication/final')
d = Document(OUT/'Invaria_Research_Paper_Final.docx')

SUBS = {'&':r'\&','%':r'\%','_':r'\_','#':r'\#','$':r'\$',
        '{':r'\{','}':r'\}', '¹':r'\textsuperscript{1}', '→':r'$\to$'}
def escape(t):
    clean = t.replace('Invaria', 'the prototype').replace('Investigation Studio', 'the review interface')
    if t.startswith('Invaria'):
        clean = clean[0].upper() + clean[1:]
    clean = re.sub(r'at commit [a-f0-9]{12} with', 'at the recorded revision with', clean)
    return ''.join(SUBS.get(c,c) for c in clean)

def formatted(t):
    parts=re.split(r'(https?://[^\s]+|\[\d+\])',t)
    out=[]
    for token in parts:
        if token.startswith(('https://','http://')):
            out.append(r'\url{'+token.rstrip('.')+'}'+('.' if token.endswith('.') else ''))
        elif re.fullmatch(r'\[\d+\]',token):
            out.append(r'\cite{r'+token[1:-1]+'}')
        else:
            out.append(escape(token))
    return ''.join(out)

tex=[r'''\documentclass[conference]{IEEEtran}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{tabularx}
\usepackage{url}
\setlength{\emergencystretch}{1.5em}
\title{When Static Security Findings Disappear Across Express Revisions}
\author{}
\begin{document}
\maketitle
''']
body = list(d._element.body)
active = False
bib = False
images = 0
for i,node in enumerate(body):
    if node.tag==qn('w:tbl'):
        if not active:
            continue
        t=Table(node,d._body)
        rows=[[cell.text for cell in row.cells] for row in t.rows]
        spec='@{}lrrrrr@{}' if len(rows[0]) == 6 else '@{}Xll@{}'
        tex.append(r'\centering\footnotesize\setlength{\tabcolsep}{2.3pt}')
        tex.append(r'\begin{tabularx}{\columnwidth}{'+spec+r'}' if 'X' in spec else r'\begin{tabular}{'+spec+r'}')
        tex.append(r'\toprule')
        for j,row in enumerate(rows):
            tex.append(' & '.join(escape(x) for x in row)+r' \\')
            if j == 0:
                tex.append(r'\midrule')
        tex.append(r'\bottomrule')
        tex.append(r'\end{tabularx}' if 'X' in spec else r'\end{tabular}')
        continue
    if node.tag!=qn('w:p'):
        continue
    p = Paragraph(node,d._body)
    t=p.text.strip()
    if t.startswith('Abstract:'):
        active=True
        tex += [r'\begin{abstract}',formatted(t.partition(':')[2].strip()),r'\end{abstract}']
    elif not active:
        continue
    elif t.startswith('Index Terms'):
        tex += [r'\begin{IEEEkeywords}',escape(t.partition('—')[2]),r'\end{IEEEkeywords}']
    elif t=='REFERENCES':
        bib=True
        tex.append(r'\begin{thebibliography}{13}')
    elif bib:
        match=re.match(r'\[(\d+)\]\s+(.*)',t)
        if match:
            number,ref=match.groups()
            if number=='13':
                ref='Anonymous study artifact, controlled case manifest and reproduction scripts. A metrics supplement accompanies the manuscript. Identifying repository details are withheld for review.'
            tex.append(r'\bibitem{r'+number+'} '+formatted(ref))
    elif re.match(r'^[IVX]+\.\s',t):
        tex.append(r'\section{'+escape(t.split('. ',1)[1].title())+'}')
    elif re.match(r'^[A-F]\.\s',t):
        tex.append(r'\subsection{'+escape(t.split('. ',1)[1])+'}')
    elif t.startswith('TABLE '):
        tex += [r'\begin{table}[!t]',r'\caption{'+escape(t.split('. ',1)[1].capitalize())+'}']
    elif t.startswith(('¹ Correct among decided','Shifted references use')):
        tex += [r'\par\smallskip\raggedright\scriptsize '+escape(t)+r'\par',r'\end{table}']
    elif p._p.xpath('.//a:blip'):
        images+=1
        blip=p._p.xpath('.//a:blip')[0]
        name=f'review-figure-{images}.png'
        if images==1:
            # Regenerate the source diagram with the internal interface label removed.
            script=(HERE.parent/'invaria-publication/figures.py').read_text(encoding='utf-8-sig')
            implementation=script[script.index('def diagram'):script.index('diagram("patent1"')]
            invocation=script[script.index('diagram("paper1"'):script.index('fig, ax = plt.subplots')]
            invocation=invocation.replace('"paper1"',f'"{Path(name).stem}"').replace('Investigation Studio','Review workspace')
            plt.rcParams.update({"font.family":"DejaVu Sans","savefig.dpi":400})
            exec(implementation+invocation,dict(HERE=HERE,plt=plt,FancyArrowPatch=FancyArrowPatch,Rectangle=Rectangle))
        else:
            (HERE/name).write_bytes(p.part.rels[blip.get(qn('r:embed'))].target_part.blob)
        tex += [r'\begin{figure}[!t]',r'\centering',r'\includegraphics[width=\columnwidth]{'+name+'}']
    elif re.match(r'^Fig\. \d\.',t):
        tex += [r'\caption{'+formatted(t.split('. ',2)[2])+'}',r'\end{figure}']
    elif t:
        tex += [formatted(t),'']
assert images==3
tex += [r'\end{thebibliography}',r'\end{document}']
(HERE/'Anonymous_Conference_Manuscript.tex').write_text('\n'.join(tex),encoding='utf-8')



