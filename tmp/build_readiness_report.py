from pathlib import Path
import json
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'report-output'; OUT.mkdir(exist_ok=True)
WORK=ROOT/'tmp/readiness'; WORK.mkdir(exist_ok=True)
v=json.loads((WORK/'verification.json').read_text())

def diagram(name,boxes):
    im=Image.new('RGB',(1500,390),'white'); draw=ImageDraw.Draw(im)
    font=ImageFont.truetype('C:/Windows/Fonts/times.ttf',31)
    small=ImageFont.truetype('C:/Windows/Fonts/times.ttf',27)
    for i,(title,sub) in enumerate(boxes):
        x=12+i*300
        draw.rounded_rectangle((x,65,x+274,295),radius=13,fill='#f1f5f9',outline='#42566b',width=3)
        draw.multiline_text((x+137,145),title,font=font,fill='#14293b',anchor='mm',align='center',spacing=8)
        draw.multiline_text((x+137,236),sub,font=small,fill='#314459',anchor='mm',align='center')
        if i<4:
            draw.line((x+277,180,x+297,180),fill='#42566b',width=4)
            draw.polygon([(x+297,180),(x+287,172),(x+287,188)],fill='#42566b')
    im.crop((0,45,1500,315)).save(WORK/name)

diagram('application-flow.png', [('Ingest','Commit + hints'),('Model\napplication','Parser + graph'),('Generate\nhypotheses','Rules + Semgrep'),('Review and\nverify','RAG + Gemma'),('Save and\nreview','Report + feedback')])
diagram('network-flow.png',[('Upload PKT','Hash + limits'),('Decode safely','Validated XML'),('Extract model','Device + config'),('Check and\ncompare','Rules + revisions'),('Review results','Topology + audit')])

d=Document(); sec=d.sections[0]
sec.page_width=Inches(8.5); sec.page_height=Inches(11)
sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Caption','Header','Footer','List Bullet','List Number']:
    st=d.styles[name]; st.font.name='Times New Roman'; st.font.color.rgb=RGBColor(0,0,0)
    st.font.size=Pt(12 if name not in ['Title','Heading 1','Heading 2','Caption','Header','Footer'] else {'Title':18,'Heading 1':15,'Heading 2':12,'Caption':10,'Header':10,'Footer':10}[name])
    st.paragraph_format.line_spacing=1.1
    st.paragraph_format.space_after=Pt(4)
    fonts=st.element.get_or_add_rPr().rFonts
    if fonts is not None:
        for attr in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:
            fonts.attrib.pop(qn('w:'+attr),None)
        for attr in ['ascii','hAnsi','eastAsia','cs']:fonts.set(qn('w:'+attr),'Times New Roman')
d.styles['Normal'].paragraph_format.widow_control=True
for nm in ['Heading 1','Heading 2']:
    d.styles[nm].paragraph_format.space_before=Pt(8)
    d.styles[nm].paragraph_format.keep_with_next=True
for border in d.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):border.set(qn('w:val'),'nil')
sec.header.paragraphs[0].text='INVARIA     Project readiness review     6 December 2026'
footer=sec.footer.paragraphs[0]; footer.alignment=1
footer.add_run('Invaria readiness report   ')
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld)

def p(t):d.add_paragraph(t)
def h(t):d.add_heading(t,2)
def bullet(t):d.add_paragraph(t,'List Bullet')
def page(n,title):
    head=d.add_heading(f'{n}. {title}',1)
    if n>1:head.paragraph_format.page_break_before=True
def table(headers,rows,widths=None):
    tb=d.add_table(rows=1,cols=len(headers));tb.autofit=False
    if widths:
        for col,w in zip(tb.columns,widths):col.width=Inches(w)
    for cell,t in zip(tb.rows[0].cells,headers):cell.text=t
    repeat=OxmlElement('w:tblHeader');tb.rows[0]._tr.get_or_add_trPr().append(repeat)
    for row in rows:
        for cell,t in zip(tb.add_row().cells,row):cell.text=str(t)
    for i,row in enumerate(tb.rows):
        if widths:
            for cell,w in zip(row.cells,widths):cell.width=Inches(w)
        pr=row._tr.get_or_add_trPr();no=OxmlElement('w:cantSplit');pr.append(no)
        for cell in row.cells:
            cell.vertical_alignment=0
            tc=cell._tc.get_or_add_tcPr(); borders=OxmlElement('w:tcBorders')
            for side in ['top','left','bottom','right']:
                el=OxmlElement('w:'+side);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'4');el.set(qn('w:color'),'D9D9D9');borders.append(el)
            tc.append(borders)
            if i==0:
                shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'E9EEF2');tc.append(shade)
            for para in cell.paragraphs:
                para.paragraph_format.space_after=Pt(4);para.paragraph_format.line_spacing=1.02
                for run in para.runs:run.font.size=Pt(10.5);run.bold=i==0
    d.add_paragraph().paragraph_format.space_after=Pt(0)
    return tb
def source(t):
    para=d.add_paragraph('Evidence: '+t);para.paragraph_format.space_after=Pt(4)
    for run in para.runs:run.font.size=Pt(10)
def link(label,url):
    para=d.add_paragraph();hyper=OxmlElement('w:hyperlink');hyper.set(qn('r:id'),para.part.relate_to(url,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',is_external=True))
    run=OxmlElement('w:r');props=OxmlElement('w:rPr');c=OxmlElement('w:color');c.set(qn('w:val'),'173E69');props.append(c);run.append(props);text=OxmlElement('w:t');text.text=label;run.append(text);hyper.append(run);para._p.append(hyper)

page(1,'Purpose and readiness decision')
d.add_paragraph('Invaria Project Readiness Report','Title')
p('Invaria is a working local security-review MVP. It can ingest a public GitHub repository, build a bounded application model, generate security candidates, attach optional local-model commentary, and save a report for human review. Its strongest current value is making the evidence and uncertainty behind a candidate visible.')
p('For a college demonstration, the scan-to-report path is usable with explicit limits. Detection quality still needs an independent benchmark and stronger control verification. The current trusted-workstation architecture does not meet the requirements of a shared production service.')
table(['Readiness area','Assessment','Basis'],[
('College demonstration','Ready with stated limits','Fresh fixture scans complete; UI build and isolated API lifecycle tests pass.'),
('Detection quality','Partial; not independently validated','Narrow rule coverage; business-policy suppression defects reproduced.'),
('Production deployment','Not ready for shared use','No user/tenant isolation or durable distributed job execution.'),
('Packet Tracer support','Proposed only','Existing design plan; no implemented or validated PKT decoder.')],[1.35,1.55,3.6])
h('Review basis')
p('Review date: 6 December 2026, Asia/Calcutta. Code baseline: b92f57a7f8460618df705e266a52a5d48ab5094b. The working tree already contained untracked .diagnostic-repos and revised_drafts directories. This assignment creates a report and verification artifacts; it does not repair application behavior.')
p('Fresh checks returned 41 passed and 1 skipped, with 2 dependency deprecation warnings. A separate API lifecycle run passed all 8 tests. The frontend production build passed. Ruff reported one existing import-formatting error. These outcomes validate selected behavior, not general vulnerability-detection accuracy.')
h('How to use this report')
p('Pages 2-5 explain the project and implementation. Pages 6-9 cover demonstrated loopholes and other risks. Pages 10-12 define PKT support and the delivery roadmap. Pages 13-14 provide the viva guide and evidence record. No overall completion percentage is assigned because the original vision contains capabilities of very different size and maturity.')

page(2,'Problem, objectives and architecture')
p('A small team can deploy an application that authenticates users yet still exposes another user\'s records, accepts unsafe query text, or trusts client-supplied financial values. A useful review must connect the input, sensitive operation, expected policy, and source evidence. Invaria attempts this connection for a limited set of supported patterns.')
h('Objectives and intended users')
bullet('Developers and student teams: inspect potential authorization, injection, credential, configuration and sensitive-write issues before release.')
bullet('Human reviewers: inspect the path, assumptions, source excerpts and guidance; confirm or dismiss a candidate with a retained note.')
bullet('Evaluators: understand which portions are deterministic, which are model-assisted, and which claims remain unproven.')
table(['Component','Why it is used','Practical boundary'],[
('FastAPI and Python','HTTP API, orchestration, analysis and extraction.','One bounded in-process job executor.'),
('Next.js, React, TypeScript','Dashboard, graph views, review and export.','Marketing screens do not establish SaaS readiness.'),
('Tree-sitter','Parse supported JS/TS syntax without running the target.','Rich route analysis focuses on Express.'),
('Semgrep CE','Independent deterministic baseline in Docker.','Bounded rules; separate status and error count.'),
('PostgreSQL and pgvector','Persist reports and retrieve embedded guidance.','SQLite/category fallback remains supported.'),
('Ollama and Gemma','Local advisory review and product explanations.','Availability is separate from valid inference.')],[1.45,2.5,2.55])
h('Role of INVARIANT')
p('INVARIANT means Invariant-based Networked Verification and Attack-path Reasoning. The implementation separates hypothesis generation from the decision policy. Each rule requires specified evidence kinds before a candidate can be reported. A ledger records the hypothesis, evidence gate, risk signals, policy coverage, unresolved conditions and confidence basis.')
p('The graph is a structured application/security graph, not a neural network. The model is replaceable and cannot supply missing source evidence. RAG supplies guidance, not proof. Current confidence is a heuristic rather than a calibrated probability.')
source('README.md; backend/invaria/algorithm.py, models.py, engine.py; compose.yaml; docs/INVARIANT_ENGINE.md.')

page(3,'Complete flow: ingestion to application model')
d.add_picture(str(WORK/'application-flow.png'),width=Inches(6.5))
d.add_paragraph('Figure 1. Current application scan pipeline; every security claim still requires human assessment.','Caption')
h('1. Input and queue admission')
p('The workspace submits a public GitHub URL or one of six fixtures. Optional MD, TXT, PDF, DOCX or legacy DOC files are business context. GitHub URLs are restricted to an owner/repository form without branch selectors or credentials. Repository availability is checked before a scan record is created. A semaphore bounds accepted work to six jobs, including active work.')
h('2. Immutable repository ingestion')
p('The worker resolves the default branch to a 40-character commit SHA, requests its recursive tree, and downloads supported files from that exact commit. It rejects truncated trees and unsafe paths, excludes dependency/build directories and symlinks, and checks declared and downloaded sizes. It never installs dependencies or executes the scanned application.')
p('Limits include 2,000 eligible files, 500 KB per file and 20 MB of eligible source. Unsupported extensions are excluded; oversized and non-UTF-8 files are reported as skipped. A commit identifies the target version, but does not preserve the full analysis environment.')
h('3. Optional document processing')
p('Uploads use generated IDs and a manifest, with per-file and aggregate byte limits. A subprocess extracts bounded text; documents remain separate from source files and graph evidence. Their metadata and extracted context are persisted. Unreadable documents produce visible metadata rather than becoming vulnerability evidence.')
h('4. Parsing and modeling')
p('A separate worker parses eligible JS/TS files and builds routes, resolved functions, queries and models. It follows a bounded set of statically resolved handlers/helpers and simple router mounts. Dynamic routes, unresolved handlers and parsing failures should be read through coverage warnings. Direct Python credential and Firebase configuration checks supplement the Express model; they do not establish full Python framework analysis.')
source('backend/invaria/api.py, ingestion.py, documents.py, worker.py, parser.py and supplemental_checks.py.')

page(4,'Complete flow: hypotheses to reviewed report')
h('5. Deterministic hypotheses and baseline')
p('The engine generates candidates for request-controlled object lookup, request input reaching execution sinks, credential-like literals, direct configuration patterns and sensitive business writes. BFL001 detects writes to fields such as refund amount, price, inventory and status; it does not analyze a complete refund or payment lifecycle. Semgrep runs separately and its candidates receive an evidence gate and deduplication.')
h('6. Retrieval and optional evidence review')
p('For each candidate, the pipeline retrieves trusted guidance using EmbeddingGemma vectors and pgvector where available, otherwise category-based curated guidance. Seven guidance entries were indexed in the running stack earlier in this session. If model review is requested and Gemma is installed, the model receives a bounded evidence bundle and untrusted document hints. Invalid output or unknown references are rejected; the static candidate remains.')
h('7. Verification and persistence')
p('The verifier compares evidence filenames, line ranges and redacted snippets with the source snapshot. Successful checks mean that the reference matches the supplied text. They do not prove a vulnerability, enforce authorization, or demonstrate an attack. The report stores graph, coverage, findings, pipeline events, decision metadata, model runs and reviewer state in a JSON payload. Original source and upload directories are removed after processing.')
h('8. Human review and export')
p('The dashboard polls scan state and presents overview, findings, graph, coverage and audit details. A reviewer can confirm or dismiss a finding and add a note. JSON and Markdown exports preserve report content and review status. PDF and Word security-report export are not current application API features; this project-readiness document is a separate deliverable.')
h('Independent overview paths')
p('POST /api/scans/{id}/overview and /business-impact accept completed scans and schedule work on the same executor. Product overview uses routes, function/model labels and bounded document text. Business impact uses existing finding metadata and validates returned finding IDs. These are advisory explanations; neither changes deterministic evidence into runtime proof. Failure is recorded as unavailable and may be retried.')
source('backend/invaria/pipeline.py, rag.py, reasoning.py, storage.py, api.py and overview.py.')

page(5,'Implementation matrix against the original vision')
p('Implemented means code exists and selected behavior is verified. Partial means a useful subset exists. Proposed means design or roadmap only. Unverified means fresh evidence is insufficient. No category implies general detection accuracy.')
table(['Capability','Status','What exists and what remains'],[
('Repository and document ingestion','Implemented','Public GitHub commit snapshot and context-only uploads; private integration remains absent.'),
('Application model and graph','Partial','Express routes, functions, queries and models; incomplete roles, trust boundaries and field relationships.'),
('Authorization and tenant checks','Partial','Bounded owner/tenant predicates and helper propagation; no general dominance or external policy proof.'),
('Injection and credentials','Partial','Deterministic source checks and Semgrep baseline; no comprehensive language or secret-format coverage.'),
('Business-flow analysis','Partial','Sensitive-write hypotheses and named policy controls; no state-machine, race or double-spend proof.'),
('RAG and reasoning','Implemented, bounded','Curated/category or vector guidance; optional evidence-bound local Gemma review.'),
('Verification and human review','Partial','Snippet/reference checks and saved feedback; no semantic verifier or exploit validation.'),
('Risk and blast radius','Partial','Severity, heuristic confidence, graph paths and advisory impact; no computed organizational exposure.'),
('Reports and history','Implemented','Dashboard and JSON/Markdown exports; no incremental revision comparison.'),
('Investigation and agents','Proposed','Fixed pipeline; no general question-driven planner or specialized agent system.'),
('Learning and fine-tuning','Proposed','Feedback is saved; no dataset-curation/training/evaluation improvement loop.'),
('Production integrations','Proposed','GitHub App, private repos, CI, draft PRs, durable queues and tenant isolation remain.'),
('PKT analysis and tracking','Proposed','Documented design only; no decoder, topology extractor or comparison UI.')],[1.7,1.1,3.7])
p('The earlier completion chat reported a narrower implementation before subsequent helper and sensitive-write work. Its historical percentage and test count must not be reused as current measurements. The current distinction is a functioning vertical slice with substantial analysis and platform depth still to build.')
source('Reviewed chats and current modules; docs/ROADMAP.md and docs/PKT_ANALYSIS_PLAN.md.')

page(6,'Demonstrated loopholes: policy suppression')
p('Classification: demonstrated with in-memory fixtures against the current engine. Priority: P0 for analysis integrity, meaning address before strengthening claims or adding dependent policy features. This is a scanner false-negative mechanism, not proof of an exploit in a scanned payment application.')
h('L01. Empty controls suppress a sensitive write')
p('A synthetic authenticated refund route writes req.body.amount to Payment.update, scoped to req.user.id. Without repository policy, the engine reports BFL001. Adding a matching version-1 invariant with fields=["amount"] and controls=[] produces no finding. The loader accepts an empty list, and the missing-controls set is empty, so the engine skips the candidate.')
h('L02. A string can stand in for a control')
p('With controls=["assertRefundAllowed"], placing const label="assertRefundAllowed" in the handler also suppresses BFL001. The control is only text in a string; it is not invoked. policy_controls searches the handler text using a word-boundary regular expression, so the name satisfies the presence test.')
table(['Reproduction','Observed engine output','Meaning'],[
('Sensitive-write baseline, no policy','BFL001','The base route is within the rule\'s supported detection patterns.'),
('Same route, controls=[]','No findings','Matching policy can remove the candidate without declaring any control.'),
('Same route, marker only in a string','No findings','Text presence can suppress the candidate without executable enforcement.')],[2.65,1.3,2.55])
h('Recommended correction and acceptance gate')
p('Require meaningful policy declarations and treat repository-supplied policy as intent that needs validation. Identify actual call expressions and resolve their target where supported. An observed function name must not by itself mark the operation safe. Preserve a candidate or an explicit unverified-policy status until relevant control flow and semantics are established.')
p('Acceptance cases must retain the baseline candidate for empty controls, string/comment names, dead branches, controls after the mutation, no-op helpers and incomplete field coverage. Positive controls need an explicit reason and evidence for any suppression. An auditor must see all policy-based exclusions, including the policy version and trust source.')
source('backend/invaria/policy.py:load_invariants; engine.py:policy_controls and business-write suppression; tmp/readiness/verification.json.')

page(7,'Analysis integrity and information boundaries')
h('L03. Evidence checks are narrower than security proof')
p('Classification: code-supported limitation; P1. verify compares text and locations, while validate_reasoning checks schema and known evidence references. A valid citation can accompany an incorrect explanation. The citation regex explicitly recognizes JS/TS locations, so broader reference formats require separate validation as coverage expands. Recommend claim-level verification and prominent advisory labels. Gate: fabricated references fail, and semantically unsupported claims never become confirmed solely through citation validity.')
h('L04. Redaction covers patterns, not all secrets')
p('Classification: demonstrated helper limitation; exploitability requires context; P1. A synthetic long password assignment is redacted. A short password literal and a credential-bearing connection URL pass through the current redact helper unchanged. This does not establish that a real secret was leaked in this review. It shows that an unrelated finding excerpt containing those forms could retain sensitive text.')
p('Recommend a central redaction layer for every evidence, log, model and export boundary, including connection URLs, tokens, multiline values and short secrets where context identifies a credential. Gate: synthetic canary values never appear in reports, model requests, logs or exports across supported formats; matching remains deterministic for evidence verification.')
h('L05. Uploaded context is retained and sent to a model')
p('Classification: code-supported privacy boundary; P1 before shared use. Document content is retained separately in scan_documents, and bounded excerpts/full context portions reach the configured local model for overview generation. The overview input path does not call the source redactor. Prompt instructions to avoid repeating secrets are not mechanical redaction. Raw full document text is omitted from API report serialization, but metadata and excerpts remain visible.')
p('Recommend explicit retention controls, deletion, pre-model redaction and clear context-use disclosure. Gate: document canaries are removed before provider calls and user deletion removes related persisted text. Local model deployment reduces external transmission but does not eliminate retained sensitive context.')
h('L06. Suppressed or rejected hypotheses lack a full audit trail')
p('Classification: code-supported; P1. Policy suppression continues before a Finding is created, and scan_ledger summarizes findings rather than every evaluated hypothesis. The ledger is also built before final evidence filtering. Recommend persisting evaluated, suppressed and rejected decisions and recomputing final counts. Gate: totals reconcile with final reported findings and every exclusion has a reason.')
source('engine.py:redact/verify; reasoning.py:validate_reasoning; overview.py:overview_context; storage.py; algorithm.py:scan_ledger; pipeline.py.')

page(8,'Platform and lifecycle loopholes')
h('L07. Access isolation is a production blocker')
p('Classification: code-supported architecture boundary; P0 before shared deployment. Requests can list/read scans by ID under one trusted local-user model. An optional global bearer token is not a user account or per-scan authorization system. Host/origin checks and loopback publishing are useful controls but do not provide tenant isolation. Correction: authenticated principals, ownership checks and a same-origin authenticated proxy. Gate: user A cannot list, read, review or export user B\'s scan.')
h('L08. Jobs are not durable or safe to scale across workers')
p('Classification: code-supported; P1. ThreadPoolExecutor(max_workers=1), a process-local capacity semaphore and startup recovery govern jobs. Restart marks queued/running scans failed instead of retrying them. Another API process pointing at the same DB can incorrectly recover another process\'s active work. Slow scans and model overviews share one executor. Correction: durable queue, leases, idempotent transitions and per-stage deadlines. Gate: killed jobs recover exactly once; two workers do not invalidate or duplicate work.')
h('L09. JSON updates can lose concurrent edits')
p('Classification: code-supported risk; concurrency loss not reproduced; P1. Feedback and update_scan both read a JSON payload, merge changes and write the whole payload. Parallel feedback requests or a generated overview finishing during feedback may overwrite another writer\'s changes. Correction: optimistic versioning or transactional row-level coordination. Gate: concurrent edits to different findings and overview fields preserve all accepted changes; conflicts return a retryable response.')
h('L10. Cleanup and reproducibility have opposing gaps')
p('Classification: code-supported; P1. Finally blocks remove source/upload directories during normal processing, but process termination can bypass those blocks. Startup recovery updates statuses without an explicit orphan-directory sweep. Conversely, normal cleanup discards the complete source snapshot, so saved excerpts alone cannot replay the analysis. Correction: orphan retention/cleanup policy plus an optional access-controlled evidence archive. Gate: crash residue expires and exact replay identifies commit, tool/rule versions, model digest and configuration.')
h('L11. Document worker failure uses a shared document ID')
p('Classification: code-supported failure-path risk; not reproduced; P2. A nonzero document-worker exit returns id="processing-error". ScanDocument.id is a global primary key, so persisting this fallback for another scan can collide. Correction: unique per-scan error records and metadata without a fake document identity. Gate: two independent worker failures retain separate readable scan reports without duplicate-key failure.')
source('api.py:executor, feedback; storage.py:init_db/update_scan; pipeline.py:finally; documents.py:process_documents.')

page(9,'Ingestion, uploads, coverage and exports')
h('L12. Resource limits need end-to-end validation')
p('Classification: requires validation; P1 before untrusted shared use. Downloaded source files are streamed and bounded. Upload byte limits are applied when save_uploads consumes files, after Starlette has parsed multipart data. A scan-level document limit therefore does not by itself prove an early HTTP-body cap. Verify reverse-proxy/body limits, spool capacity, disconnect cleanup and upload timeouts under oversized or slow requests.')
p('The document worker has a subprocess timeout and Linux address-space bound. Windows has no equivalent address-space control in that module. PDF extraction can allocate before normalized text is truncated. Subprocess stdout/stderr are captured in memory. Gate: large PDFs/DOCX, malformed files, stalled uploads and oversized parser output stay within measured budgets and leave the API responsive.')
h('L13. Coverage and clean-scan meaning remain bounded')
p('Classification: code-supported limitation; P1. Eligible source files are not the same as fully analyzed code. Dynamic routes, custom frameworks, complex imports, unsupported guards and cross-service effects can be missed. Credential/configuration checks in Python do not establish FastAPI or Django route modeling. The report must state unsupported cases and rule skips rather than interpreting zero findings as safe.')
p('Semgrep may report status="completed" with a nonzero errors count; this is distinct from complete coverage. Gate: per-rule evaluated/skipped counts, parser failures, unresolved routes and baseline errors appear together in dashboard and export summaries.')
h('L14. Export and review history need stronger auditability')
p('Classification: code-supported; P2. JSON preserves more report detail than Markdown. Markdown includes limitations but does not reproduce every warning, baseline error, model-run record or review note. Feedback changes status/note without a dedicated append-only reviewer history. Correction: export a consistent audit summary and retain actor, timestamp, old/new state and note history. Gate: a downstream reviewer can reconstruct the same decision and caveats from either supported export.')
h('What this review did not establish')
p('No successful external attack, live secret disclosure, tenant breakout, resource exhaustion or concurrency loss was demonstrated. No dependency CVE audit, penetration test, fuzz campaign or comprehensive browser interaction review was performed. These are validation gaps, not invented findings. The narrow fixture tests cannot provide real-world precision/recall, calibrated confidence, or comparative superiority over another scanner.')
source('ingestion.py; api.py:parse_scan_request/export_scan/feedback; documents.py; worker.py; semgrep_runner.py; parser.py; pipeline.py.')

page(10,'Packet Tracer feasibility and examiner design')
p('Yes, Invaria can be extended to examine saved Cisco Packet Tracer networks, subject to a decoder feasibility gate. Current support is absent. The supplied docs/PKT_ANALYSIS_PLAN.md is the baseline design; this report preserves its separation between topology/configuration examination and later reachability reasoning.')
p('The upstream cisco-pka-to-xml project claims modern .pkt/.pka conversion to XML and provides MIT-licensed code. Its claims are not independently validated here. It uses a native Twofish library despite the broad pure-Python wording. Cisco\'s compatibility FAQ also cautions that newer saved files may not open in older versions. A tested version/device matrix is therefore required.')
link('Decoder candidate: upstream repository and implementation','https://github.com/jeamxn/cisco-pka-to-xml')
link('Cisco Packet Tracer compatibility FAQ','https://tutorials.ptnetacad.net/help/default/faqTroubleShoot.htm')
d.add_picture(str(WORK/'network-flow.png'),width=Inches(6.5))
d.add_paragraph('Figure 2. Proposed network-analysis path; no boxes represent implemented PKT support.','Caption')
h('Proposed experience and interface')
p('Select Network scan, upload one .pkt and optional requirements documents, then inspect Overview, Topology, Devices, Findings and Coverage/audit. POST /api/network-scans accepts topology, use_model and optional documents, returning the existing 202 scan-ID shape. Existing GitHub requests remain unchanged. Read, feedback and export endpoints can be reused with domain-aware payloads.')
p('Store source="packet_tracer", analysis_domain="network", schema_version and artifact metadata: display name, SHA-256, bytes, embedded version, decoder ID and pinned commit. Expose a generic target object; use the display name only as a legacy repository-column compatibility value. Do not disguise an artifact hash as a Git commit.')
h('Evidence and safety')
p('Extract devices, interfaces, links, subnets, VLANs and configurations. Preserve artifact-local IDs and XML locators; names can duplicate. Materialize canonical per-device configuration text for line evidence, with raw data kept only inside the worker and redacted before persistence or model use. XML entities/external resources are disabled; decompression and output sizes must be genuinely bounded, not checked only after allocation.')
source('docs/PKT_ANALYSIS_PLAN.md, especially architecture, API, evidence and resource-control sections. No authentic PKT was decoded during this review.')

page(11,'PKT rules, revision tracking and acceptance')
table(['First rules','Required evidence','Claim boundary'],[
('NET001: Telnet permitted','Complete VTY stanza with explicit transport permitting Telnet.','Configuration permits Telnet; remote reachability is not proven.'),
('NET002: Cleartext credential','Credential command and parsed storage type; value redacted.','Plaintext storage is observed; a hash is not automatically plaintext.'),
('NET003: SNMP write community','Complete community command with RW permission and any restriction.','Write-capable community is configured; exposure needs separate analysis.')],[1.6,2.5,2.4])
h('Tracking means comparing uploaded saved revisions')
p('After reliable extraction, group uploads into a named network project and let the user choose a baseline and candidate revision. Store each file hash, extraction version and scan ID. Compare added/removed devices, interfaces and links; changed addressing/VLANs and parsed configurations; and introduced, persistent or resolved findings. Display structured changes beside affected devices and redacted excerpts.')
p('Match by stable artifact identifiers only when preserved. Across regenerated IDs, propose a match using device type, interfaces and configuration traits, and require reviewer confirmation if ambiguous. Never merge devices solely by name. Finding identity should use a stable rule/device/configuration key, not changing line numbers alone. A missing device or incomplete configuration means unknown, not fixed. Compare like-for-like rule/decoder versions, or visibly mark an analysis-version change.')
h('Gates before advertising support')
bullet('Decoder: authentic consented samples from the versions actually used, checked against Packet Tracer inventory/config displays on Windows and Linux; pin and audit the selected decoder and license.')
bullet('Extraction: normal, corrupt, unsupported and duplicate-ID cases; device/link/config completeness is visible even with zero findings.')
bullet('Limits: start from the existing proposal of 10 MB input, 64 MB XML, 500 devices, 2,000 links, 1 MB config/device and 120 seconds; measure before finalizing. Reject truncated analysis rather than silently dropping content.')
bullet('Rules and comparisons: vulnerable/fixed pairs; no credential canaries in any sink; unchanged, reordered, renamed, partial and genuinely fixed revisions produce the correct result.')
p('Later scope: bounded ACL reasoning returning allowed, blocked or unknown. First release excludes live monitoring, simulation, ping execution, .pka/.pkz, automatic fixes and application-to-network paths. A cable path does not prove forwarding or isolation.')
source('docs/PKT_ANALYSIS_PLAN.md; revision-comparison behavior is a new proposal in this report.')

page(12,'Prioritized remaining work and feature additions')
p('Use acceptance gates rather than calendar promises. The order below protects analysis integrity first and avoids building a polished feature on an unreliable foundation. These are proposed changes; none is implemented by this report.')
table(['Milestone','Deliverable and dependency','Completion gate'],[
('1. Policy correctness, P0','Repair L01/L02; capture exclusions and final ledger counts.','Empty/string/dead/post-write controls cannot silently suppress; exclusions are inspectable.'),
('2. Evaluation and coverage, P1','Freeze a labeled corpus with vulnerable/fixed and unsupported cases; split held-out cases.','Publish precision, recall, false positives, supported coverage and reproducible manifests; no fixture-only accuracy claim.'),
('3. Deeper application reasoning, P1','Typed actor/resource policies, framework adapters, dominance checks, state transitions. Requires milestone 2.','Tenant/role guards and refund/order transitions have positive/negative cases, including branch and sequence errors.'),
('4. Durable authenticated platform, P1','User/tenant isolation, durable jobs, concurrency control, retention and audit.','Cross-user denial, restart recovery, concurrent-edit preservation, bounded uploads and cleanup pass.'),
('5. PKT examiner and revisions','Decoder spike, normalized model, rules, topology and comparison. Requires validated decoder; shared service requires milestone 4.','Authentic compatibility fixtures and rule/diff cases pass; unknown extraction never becomes fixed/safe.'),
('6. Developer workflow','GitHub App/private repos, CI, exact-commit incremental scans and result comparisons.','Webhook permission checks, stale-evidence invalidation and old-report compatibility pass.'),
('7. Remediation and learning','Human-approved patch proposals, isolated validation, feedback curation and model comparison.','Fix removes the target issue without regression; held-out quality improves before training or model promotion.')],[1.5,2.55,2.45])
h('Useful additions within these milestones')
p('Add a supported-stack detector and coverage dashboard; a policy editor distinguishing declared intent from verified enforcement; persistent review/audit history; finding comparison across code commits; scan cancellation and progress deadlines; and downloadable audit-complete reports. Add a question-to-evidence investigation interface only after the graph and evidence executor can answer bounded questions reproducibly.')
p('Neo4j, additional agents and larger models are architecture choices, not completion criteria. Introduce them only when measured query, orchestration or review-quality needs justify their operational cost. Saved reviewer feedback alone is not a trained learning system.')
source('docs/ROADMAP.md and INVARIANT_ENGINE.md; original vision chats; priorities derived from this review.')

page(13,'Demonstration script and viva preparation')
h('A reproducible demonstration sequence')
for t in [
    'Open http://127.0.0.1:3001/workspace and confirm API health, database mode and model availability. Explain that the Docker API uses port 8001 and the dashboard uses its own API rewrite.',
    'Scan bola-vulnerable, then bola-fixed. Expect one versus zero fixture findings. Open route and lookup evidence; explain that an owner-scoped same-query lookup is recognized in the fixed case.',
    'Repeat injection and credential fixture pairs. Explain direct request-to-sink evidence, parameterized SQL handling and redacted credential evidence.',
    'Inspect graph, coverage, unresolved assumptions and baseline status. Confirm or dismiss a finding with a note, reload and export JSON/Markdown to show persistence.',
    'Show optional Gemma review only with a successful run. Distinguish installed/reachable from schema/reference-accepted output and from human-confirmed correctness.',
    'Present the PKT design diagram as future work. Explain the decoder gate and saved-revision comparisons; do not demonstrate a nonexistent network upload feature.'
]:d.add_paragraph(t,'List Number')
table(['Evaluator question','Concise defensible answer'],[
('What is novel in your implementation?','An inspectable hypothesis-to-evidence decision ledger and application-context workflow; superiority over other tools is not established.'),
('Is the algorithm just Gemma?','No. Deterministic parsing, hypotheses and evidence gates run independently; Gemma provides optional advisory review.'),
('Does verified mean exploited?','No. It means referenced snippets match source and model references pass checks; semantic validity requires further review.'),
('Can it find double spending?','Not generally. Sensitive writes can be flagged, but race, idempotency and multi-step state behavior are not proven.'),
('Why PostgreSQL and pgvector?','Reports and local vector retrieval share a practical stack. SQLite/category guidance supports a smaller local setup.'),
('Can zero findings mean secure?','No. Read supported coverage, unresolved routes, baseline errors and policy suppression behavior.'),
('Can it track PKT files?','Not today. The proposed feature analyzes and compares saved network revisions after decoder validation.')],[2.1,4.4])
p('Suggested project statement: Invaria is an evidence-first local security-review prototype with a working scan-to-report flow, bounded static analysis and optional local-model assistance. Its next priorities are policy verification, measured evaluation and stronger application modeling.')

page(14,'Evidence, verification and references')
table(['Check','Fresh result and limit'],[
('Full Python suite','41 passed, 1 skipped, 2 deprecation warnings. Skipped opt-in PostgreSQL/embedding test lacks its environment setting.'),
('Isolated HTTP lifecycle','8 passed, 2 warnings. Temporary SQLite DB, Semgrep disabled; includes scan/review/export and document trust cases.'),
('Frontend production build','Passed compilation, TypeScript and static page generation; warning about a lockfile outside this Git repository.'),
('Ruff, backend and tests','Failed: one I001 import-formatting issue in tests/test_overview.py; unchanged.'),
('Running Docker fixture scans',f"{len(v['fixtures'])} cases checked: each vulnerable case reports 1, each fixed case 0; Semgrep completed with zero errors in recorded cases."),
('Model availability','Dashboard API reports Gemma reasoning and EmbeddingGemma installed/reachable. This is not inference validation.'),
('Fresh optional inference','LIVE_RESULT'),
('Policy reproductions','Baseline BFL001; empty controls and string-only control each return no findings.'),
('Redaction probes','Synthetic long assignment redacted; short password and credential URL remain. No real secret was used.')],[1.8,4.7])
h('Historical context reviewed')
p('Create MVP Roadmap: ingestion, untrusted docs and application-model intent. Assess EDI pipeline completion: older gap assessment. Locate algorithm role: subsequent INVARIANT/helper/business-write work. Research PKT file examination: design only. Write INVARIA research paper: historical artifact, not fresh accuracy evidence. Chat claims were reconciled with current code; older test counts and performance charts were not reused.')
h('Source map and reproducibility')
p('Primary code: api, ingestion, parser, engine, policy, algorithm, pipeline, worker, supplemental_checks, semgrep_runner, documents, reasoning, rag, overview and storage under backend/invaria. UI: frontend/app/workspace/page.tsx. Supporting documents: README.md, docs/ROADMAP.md, docs/INVARIANT_ENGINE.md and docs/PKT_ANALYSIS_PLAN.md. External decoder/Cisco sources are linked on page 10.')
p('Verification record: tmp/readiness/verification.json. Commands: pytest -q; pytest tests/test_api.py -q; ruff check backend tests; npm --prefix frontend run build. Additional smoke scans created clearly identified fixture reports in the local scan history. Scope excludes live exploitation, exhaustive vulnerability discovery, authentic PKT decoding, independent accuracy benchmarks and production load testing.')

live=v.get('live_model',{})
if live.get('status')=='completed' and live.get('model_status')=='completed':
    result='Completed fixture review; accepted model output and pgvector retrieval recorded. This is a single smoke test, not semantic accuracy measurement.'
else:
    result=f"Fresh fixture result: scan={live.get('status','not recorded')}, model={live.get('model_status',live.get('error','not recorded'))}. No successful accepted inference is claimed."
for tb in d.tables:
    for row in tb.rows:
        for cell in row.cells:
            if cell.text=='LIVE_RESULT':cell.text=result
d.core_properties.title='Invaria Project Readiness Report'
d.core_properties.subject='Implementation, loopholes, remaining work, PKT analysis and revision tracking'
d.core_properties.author='Invaria Project'
d.save(OUT/'Invaria_Project_Readiness_Report.docx')
print(OUT/'Invaria_Project_Readiness_Report.docx')
