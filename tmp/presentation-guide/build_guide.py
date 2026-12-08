import os
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

root = Path.cwd()
output = root / "report-output"
output.mkdir(exist_ok=True)
work = root / "tmp" / "presentation-guide"
work.mkdir(parents=True, exist_ok=True)
board_capture = work / "tldraw.png"
diagram = board_capture if board_capture.exists() else work / "flows.png"
if not board_capture.exists():
    canvas = Image.new("RGB", (1440, 570), "white")
    ink = ImageDraw.Draw(canvas)
    fonts = Path(os.environ["WINDIR"]) / "Fonts"
    normal = ImageFont.truetype(str(fonts / "segoeui.ttf"), 27)
    bold = ImageFont.truetype(str(fonts / "segoeuib.ttf"), 29)
    def row(y, label, steps, color, pale):
        ink.rounded_rectangle((12,y,1428,y+58), radius=13, fill=pale)
        ink.text((31,y+8), label, fill=color, font=bold)
        for i, step in enumerate(steps):
            x=12+i*365
            ink.rounded_rectangle((x,y+81,x+321,y+192), radius=14, fill=pale, outline=color, width=2)
            ink.multiline_text((x+160,y+136), step, anchor="mm", align="center", spacing=5, font=normal, fill="#10283F")
            if i < 3:
                ink.line((x+326,y+137,x+357,y+137), fill=color, width=4)
                ink.polygon([(x+357,y+137),(x+345,y+130),(x+345,y+144)],fill=color)
    row(12,"CURRENT  •  APPLICATION SOURCE SCAN",["GitHub or fixture\nPin source snapshot","Tree-sitter\nParse code and build graph","INVARIANT\nCheck rules and evidence","Dashboard and Studio\nReview, compare, export"],"#15588D","#EAF4FC")
    ink.line((903,205,903,231), fill="#15588D", width=4)
    ink.polygon([(903,234),(896,223),(910,223)], fill="#15588D")
    ink.rounded_rectangle((704,236,1102,307), radius=14, fill="#F0ECF8", outline="#674C91", width=2)
    ink.text((903,271),"Optional Gemma evidence review", anchor="mm", font=normal, fill="#453172")
    row(355,"PROPOSED  •  PACKET TRACER EXAMINATION",["Accept .pkt\nCheck size and hash","Isolated decoder\nValidate XML","Normalize devices,\nlinks and settings","Check configurations\nReport evidence and gaps"],"#925218","#FFF4E4")
    canvas.save(diagram)

doc=Document()
section=doc.sections[0]
section.page_width,section.page_height=Inches(8.27),Inches(11.69)
section.top_margin,section.bottom_margin=Inches(.57),Inches(.53)
section.left_margin=section.right_margin=Inches(.71)
section.footer_distance=Inches(.24)
def rgb(value): return RGBColor.from_string(value)
normal=doc.styles["Normal"]
normal.font.name="Aptos"
normal.font.size=Pt(11)
normal.font.color.rgb=rgb("15304A")
normal.paragraph_format.space_after=Pt(7)
normal.paragraph_format.line_spacing=1.10
for name, size, color in [("Title",34,"102D49"),("Heading 1",29,"102D49"),("Heading 2",15,"15588D")]:
    style=doc.styles[name]
    style.font.name="Aptos Display"
    style.font.size=Pt(size)
    style.font.bold=True
    style.font.color.rgb=rgb(color)
    style.paragraph_format.space_before=Pt(8 if name=="Heading 2" else 1)
    style.paragraph_format.space_after=Pt(4 if name=="Heading 2" else 9)
footer=section.footer.paragraphs[0]
footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
f=footer.add_run("INVARIA  /  PRESENTATION GUIDE     ")
f.font.size=Pt(9)
f.font.color.rgb=rgb("506881")
field=OxmlElement("w:fldSimple")
field.set(qn("w:instr"), "PAGE")
footer._p.append(field)
def label(text):
    r=doc.add_paragraph().add_run(text)
    r.bold=True
    r.font.size=Pt(10)
    r.font.color.rgb=rgb("476886")
def page(kicker,title,first=False):
    if not first:
        doc.add_page_break()
    label(kicker)
    doc.add_paragraph(title, "Title" if first else "Heading 1")
def p(text):
    return doc.add_paragraph(text)
def h(text):
    doc.add_heading(text,2)
def item(name, text):
    ap=doc.add_paragraph()
    ap.add_run(name+"  ").bold=True
    ap.add_run(text)
    return ap
def link(ap, name, url):
    rel=ap.part.relate_to(url,"http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",is_external=True)
    el=OxmlElement("w:hyperlink");el.set(qn("r:id"),rel)
    run=OxmlElement("w:r");props=OxmlElement("w:rPr")
    color=OxmlElement("w:color");color.set(qn("w:val"),"15588D");props.append(color)
    underline=OxmlElement("w:u");underline.set(qn("w:val"),"single");props.append(underline)
    run.append(props);t=OxmlElement("w:t");t.text=name;run.append(t);el.append(run);ap._p.append(el)
def picture(path):
    ap=doc.add_paragraph()
    ap.alignment=WD_ALIGN_PARAGRAPH.CENTER
    shape=ap.add_run().add_picture(str(path),width=Inches(6.82))
    shape._inline.docPr.set("descr","Application source moves from a GitHub repository or fixture to parsing, evidence checks and the dashboard. Optional Gemma reviews checked evidence. The proposed PKT path validates a file, decodes it, extracts topology and reports configuration evidence.")
def code(text):
    ap=doc.add_paragraph()
    r=ap.add_run(text);r.font.name="Consolas";r.font.size=Pt(10)

page("START HERE  /  8 DECEMBER 2026","Invaria presentation guide",True)
p("Invaria is a local application-security tool. It reads source code, traces how a request reaches sensitive data or actions, and shows the exact code behind each finding so a developer can review it.")
h("Why we built it")
p("Security reviewers need to answer questions that span several files. For example, a route can require login and still fail to check whether an order belongs to the person requesting it. Invaria connects the route, handler and database lookup, then shows the evidence and what still needs checking.")
picture(diagram)
if board_capture.exists():
    p("Flow diagram created in tldraw. Editable copy accompanies this guide.")
h("Three words you’ll use")
item("Route", "The API entry point, such as the endpoint that fetches an order.")
item("Invariant", "A security rule that should always hold. For an order lookup, the order must belong to the signed-in customer or their permitted tenant.")
item("Evidence", "The file, line range and excerpt that support a finding. A candidate is a potential issue for a reviewer to confirm or dismiss.")

page("WORKING SYSTEM  /  SOURCE SCAN","From code to a finding")
item("1  Ingest", "Submit a public GitHub repository or choose a bundled test fixture. FastAPI returns a scan ID and queues the work. GitHub input is pinned to a commit. A bounded source snapshot excludes dependencies, build output, binaries and symlinks. Target code stays unexecuted.")
item("2  Parse and connect", "Tree-sitter turns JavaScript and TypeScript into a syntax tree. The scanner resolves supported Express routes, handlers, local helper calls and queries, then records links between routes, functions, database operations and data models. Limited direct Python credential and Firebase configuration checks also run.")
item("3  Test a hypothesis", "INVARIANT 1.1 stands for Invariant-based Networked Verification and Attack-path Reasoning. It follows supported request data to a lookup, sensitive change or execution point, checks recognized controls, and requires specific evidence for each rule. The Semgrep baseline is optional and its overlapping candidates can be deduplicated.")
item("4  Verify and explain", "The backend checks file, lines and excerpts against the snapshot before optional model review. It records the gate decision, assumptions, coverage and confidence basis. Confidence is a heuristic. Raw temporary source is cleaned up after the scan.")
item("5  Review and save", "Open the graph or a finding to see the path, severity, redacted evidence and remediation. Confirm or dismiss it with a note. History persists and reports export as JSON or Markdown.")
h("What the current rules look for")
item("BOLA001 · Broken Object Level Authorization", "A request supplies an object ID for a private lookup. A same-query owner or tenant filter tied to signed-in identity is a recognized control.")
item("BFL001 · Sensitive business write", "Request data controls values such as refund amount, price or status. Optional .invaria/invariants.json declares expected controls. A named control call still leaves its enforcement unverified.")
item("INJ001 · Injection", "Request input reaches executable SQL, a shell command or code. A separately parameterized SQL value is treated differently.")
item("SEC001 and supplemental checks", "Flags credential-like literals with redacted evidence. CFG001 and FBA001 cover credential fallbacks and selected Firebase client configuration. Semgrep adds a separate baseline when available.")

page("ARCHITECTURE  /  FEATURES AND LIMITS","The stack and why it’s there")
item("Dashboard", "Next.js 16, React 19 and TypeScript render scan intake, executive and technical views, findings, the typed graph, coverage/audit and Investigation Studio. Tailwind and shadcn/Base UI provide interface primitives.")
item("Backend", "Python 3.11+, FastAPI, Uvicorn and Pydantic validate requests and run jobs through a single bounded worker. Tree-sitter 0.25.2 parses source in an isolated process with a time limit. Built-in static rules run locally, with Semgrep CE available in the Linux Docker image.")
item("Storage", "SQLAlchemy stores scans, typed graph JSON, evidence, audit and human review. SQLite is the local default. Docker Compose uses PostgreSQL 17 with pgvector. Studio saves questions and comparisons in a separate jobs table.")
item("AI and retrieval", "Ollama runs Gemma 4 E4B for optional commentary. EmbeddingGemma turns curated OWASP/CWE guidance into vectors for pgvector cosine search. SQLite uses category-based guidance. This is RAG, or retrieval-augmented generation. The backend validates model structure and evidence references. The static result survives unavailable or rejected model output.")
item("Uploaded documents", "Optional Markdown, TXT, PDF, DOCX or DOC files can explain intended roles or workflows. They remain separate, untrusted hints. Findings require repository evidence. TaskForge is an example scan target.")
h("What Investigation Studio adds")
p("Ask “Who can access this?”, “Follow the money”, “Trace the request”, or “Explain the fix”. It reads saved evidence and graph links, plays the recorded steps, and compares compatible scans. It labels observed facts, candidates and unknowns. An absent finding becomes “no longer reported” only when comparison coverage supports it.")
h("Current boundaries")
p("Static playback shows extracted code relationships. Dynamic routes, unsupported frameworks, external access controls and multi-step business rules can leave gaps. Zero findings still calls for a coverage check. This MVP uses public GitHub repositories and a single local worker. Private repo access, accounts, a durable queue, broader framework adapters and automatic patches are roadmap work.")
p("Code map   ingestion.py → parser.py and engine.py → algorithm.py → pipeline.py → storage.py. Studio uses studio.py, traces.py and studio_api.py.")

page("NETWORKING  /  PROPOSED FEATURE","How Packet Tracer fits")
item(".pkt", "Cisco Packet Tracer’s saved model of a simulated network. Think devices, links and settings.")
item("Simulated packet", "A unit of traffic inside Packet Tracer. In Simulation Mode, step through the Event List and open an event’s PDU details to see how the modeled equipment processes it.")
item(".pcap / .pcapng", "A packet capture records observed traffic. A tool such as Wireshark decodes headers and shows traffic details. Invaria currently has neither packet-capture analysis nor a .pkt reader. The network proposal covers saved .pkt configurations. .pka activities and .pkz packages are outside its first release.")
h("What the proposed flow would do")
item("1  Accept and identify", "Upload one .pkt in a separate network scan mode. Record its size and SHA-256 fingerprint. Enforce upload, time and decoded-size limits.")
item("2  Decode and validate", "A candidate reverse-engineered adapter would unpack supported versions into XML. Validate output size and structure, and fail visibly on corrupt or unsupported files. Decoder compatibility still needs authentic files from the Packet Tracer versions being claimed.")
item("3  Build an inventory", "Read device IDs, interfaces, links, addresses, VLANs and available configurations. Keep facts and coverage gaps so unsupported devices or incomplete settings remain visible.")
item("4  Check and show evidence", "Apply rules to explicit configuration, for example management lines that allow Telnet. Show the device and redacted configuration excerpt, and retain its file fingerprint and source location. Physical connectivity alone cannot establish whether traffic can pass.")
h("What could come next")
p("A later stage could evaluate a specific access policy against supported routing and access-control lists and return allowed, blocked or unknown. For example, “Can Guest reach Finance on this port?” requires forwarding and policy evidence. The proposal does not run packets or simulate a live network.")
ap=p("Reference  ");link(ap,"Cisco topology and file formats","https://tutorials.ptnetacad.net/help/default/interfaceOverview.htm");ap.add_run("  ·  ");link(ap,"Cisco Simulation Mode","https://tutorials.ptnetacad.net/help/default/mode_simulation.htm")

page("REHEARSE  /  LIVE DEMO","What to say and show")
h("30-second opening")
p("“Invaria helps developers investigate possible security issues directly from source code. We parse supported application routes, trace requests to sensitive database or business operations, and show the exact evidence behind each finding. I’ll demonstrate it with an order lookup, then compare it with a version that includes the ownership check.”")
h("Two-minute live demo")
item("Open", "Start the stack before presenting. Docker dashboard uses port 3001 and FastAPI docs use 8001/docs. The local scripts use ports 3000 and 8000/docs. Leave Gemma off for the shortest demo.")
code("docker compose up --build -d    →    http://127.0.0.1:3001")
item("Show the finding", "Scan the Authorization · vulnerable fixture. Open BOLA001 and point to the route, lookup and missing recognized owner scope.")
item("Show how we investigate", "In Investigation Studio, choose “Who can access this?” and run it. Play the evidence path. Explain that the animation is a saved static trace through the code.")
item("Show the change", "Run Authorization · fixed as a fresh scan. On the fixed scan select the vulnerable one as Baseline, then Compare scans. Point to the owner condition and “no longer reported.” Show JSON or Markdown export if time allows.")
h("Likely viva questions")
item("Why is login insufficient?", "Login tells you who the caller is. Authorization checks whether that caller may access this particular record.")
item("What makes this different from a pattern scanner?", "Invaria links supported routes and local helpers to sensitive operations, checks controls, and exposes the decision and exact source evidence to a reviewer.")
item("Does AI decide or does a clean scan prove safety?", "Rules decide which candidates have evidence. Gemma can explain a candidate. A clean scan only means the enabled checks reported nothing within their coverage.")
item("Does it scan PKT files today?", "Packet Tracer is in the design. The first milestone is to validate saved-file extraction with real samples. Today’s demo is the repository scanner and Investigation Studio.")
item("How would you scale it?", "Replace the in-process queue with durable jobs and isolated workers, then add authenticated workspaces and measured coverage before opening it to multiple users.")
h("Project references")
p("Local test run had 91 passing tests and one skipped optional integration test. Fixtures verify expected behavior within their scope.")
p("README.md · docs/INVARIANT_ENGINE.md · docs/INVESTIGATION_STUDIO.md · docs/PKT_ANALYSIS_PLAN.md · docs/ROADMAP.md. Guide checked against repository commit 7ddce1c.")
if board_capture.exists():
    doc.core_properties.comments=""
doc.core_properties.title="Invaria presentation guide"
doc.core_properties.subject="Project walkthrough, architecture, Packet Tracer proposal, and viva rehearsal"
doc.save(output / "Invaria_Presentation_Guide.docx")
print(output / "Invaria_Presentation_Guide.docx")
