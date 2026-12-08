import hashlib
import hmac
import json
import logging
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path, PurePosixPath
from threading import BoundedSemaphore, Lock
from uuid import uuid4

import httpx
from anyio import CancelScope, open_file
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, Response
from python_multipart.exceptions import MultipartParseError
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import ClientDisconnect

from .config import settings
from .documents import save_uploads, write_manifest
from .http_limits import RequestLimits, is_multipart
from .ingestion import verify_public_github_repository
from .models import Feedback, ScanRequest
from .network.pipeline import execute_network_scan
from .overview import generate_business_impact, generate_overview
from .pipeline import execute_scan
from .policy_templates import policy_templates
from .rag import index_knowledge
from .reasoning import model_health
from .redaction import scrub
from .report_markdown import fenced, plain_text
from .runtime import cleanup_orphans, runtime_guard
from .storage import (
    ReviewEvent,
    Scan,
    ScanDocument,
    Session,
    database_health,
    engine,
    init_db,
    locked_scan,
    now,
    serialize,
    update_scan,
    write_session,
)
from .studio_api import studio_router

logger = logging.getLogger(__name__)
capacity = BoundedSemaphore(6)
overview_lock = Lock()
business_impact_lock = Lock()
knowledge_lock = Lock()


@asynccontextmanager
async def lifespan(app):
    settings.validate_deployment()
    with runtime_guard(engine):
        init_db()
        with Session() as db:
            active = set(db.scalars(select(Scan.id).where(Scan.status.in_(["queued", "running"]))))
        cleanup_orphans(settings.data_dir, active)
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix="invaria-scan") as executor:
            app.state.executor = executor
            try:
                yield
            finally:
                await run_in_threadpool(executor.shutdown, wait=True)


app = FastAPI(
    title="Invaria Security API",
    version="0.1.0",
    lifespan=lifespan,
    openapi_url=None if settings.deployment == "production" else "/openapi.json",
)
app.add_middleware(RequestLimits)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts, www_redirect=False)


@app.middleware("http")
async def protect_local_api(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin not in settings.cors_origins:
        response = JSONResponse({"detail": "Origin is not allowed."}, status_code=403)
    elif settings.deployment == "production" and not settings.api_token:
        response = JSONResponse({"detail": "API authentication is unavailable."}, status_code=503)
    elif settings.api_token and request.method != "OPTIONS" and not hmac.compare_digest(
        request.headers.get("authorization", "").encode("latin-1"),
        f"Bearer {settings.api_token}".encode("utf-8"),
    ):
        response = JSONResponse(
            {"detail": "API token required."},
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )
    else:
        response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return JSONResponse(
        {"detail": [{key: error[key] for key in ("type", "loc", "msg")} for error in exc.errors()]},
        status_code=422,
    )


@app.get("/api/health")
def health():
    try:
        database = database_health()
    except SQLAlchemyError as exc:
        logger.warning("Database readiness check failed: %s", type(exc).__name__)
        return JSONResponse({"status": "unavailable", "database": "unavailable"}, status_code=503)
    return {"status": "ok", "database": database, "version": "0.1.0", "mode": (
        "production" if settings.deployment == "production" else "local-development"
    )}


@app.get("/api/models")
def models():
    return model_health()


@app.get("/api/fixtures")
def fixtures():
    return [
        {"id": f"{category}-{variant}", "name": f"{label} · {variant}"}
        for category, label in [
            ("bola", "Object authorization"),
            ("injection", "SQL injection"),
            ("secrets", "Hardcoded credential"),
            ("business", "Sensitive payment write"),
        ]
        for variant in ["vulnerable", "fixed"]
    ] + [{"id": "business-controls", "name": "Payment write with unverified control calls"}]


@app.get("/api/invariant-templates")
def invariant_templates():
    return policy_templates()


async def parse_scan_request(request: Request):
    """Keep the JSON API stable while accepting optional multipart documents."""
    content_type = request.headers.get("content-type", "")
    if is_multipart(content_type):
        # Do not use the async context manager here: it closes UploadFile
        # handles when this helper returns. The caller streams and closes each
        # handle before the request ends.
        form = await request.form(
            max_files=settings.max_documents,
            max_fields=30,
            max_part_size=settings.max_json_bytes,
        )
        request.state.upload_form = form
        try:
            body = ScanRequest.model_validate(
                {
                    "source": form.get("source", "github"),
                    "repository": form.get("repository", ""),
                    "use_model": str(form.get("use_model", "false")).lower() in {"true", "1", "on"},
                }
            )
        except ValueError as exc:
            raise HTTPException(422, "Invalid analysis request.") from exc
        # Starlette owns the concrete UploadFile implementation. Duck typing
        # stays compatible across FastAPI and Starlette releases while
        # rejecting ordinary multipart fields named "documents".
        uploads = [
            item
            for item in form.getlist("documents")
            if hasattr(item, "filename") and hasattr(item, "read") and hasattr(item, "close")
        ]
        return body, uploads
    try:
        return ScanRequest.model_validate(await request.json()), []
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, "Provide a JSON analysis request or multipart form data.") from exc


@app.post("/api/scans", status_code=202)
async def create_scan(request: Request):
    if not capacity.acquire(blocking=False):
        raise HTTPException(429, "The local scan queue is full. Wait for an existing scan to finish.")
    scan_id = str(uuid4())
    uploads_root = settings.data_dir / "uploads" / scan_id
    submitted = False
    try:
        body, uploads = await parse_scan_request(request)
        if body.source == "github":
            try:
                await run_in_threadpool(verify_public_github_repository, body.repository)
            except (httpx.RequestError, TimeoutError) as exc:
                raise HTTPException(503, "GitHub could not be reached. Retry shortly.") from exc
        elif body.repository not in {fixture["id"] for fixture in fixtures()}:
            raise ValueError("Unknown fixture.")
        saved_documents = await save_uploads(uploads, uploads_root) if uploads else []
        if saved_documents:
            await run_in_threadpool(write_manifest, uploads_root, saved_documents)
        await run_in_threadpool(enqueue_scan, request.app.state.executor, scan_id, body, saved_documents)
        submitted = True
        return {"id": scan_id, "status": "queued", "documents": len(saved_documents)}
    except (ClientDisconnect, MultipartParseError) as exc:
        raise HTTPException(400, "The upload was interrupted or malformed.") from exc
    except ValueError as exc:
        raise HTTPException(422, scrub(str(exc))) from exc
    finally:
        with CancelScope(shield=True):
            if not submitted:
                capacity.release()
                await run_in_threadpool(shutil.rmtree, uploads_root, ignore_errors=True)
            form = getattr(request.state, "upload_form", None)
            if form is not None:
                await form.close()


@app.post("/api/network-scans", status_code=202)
async def create_network_scan(request: Request):
    if not capacity.acquire(blocking=False):
        raise HTTPException(429, "The local scan queue is full. Wait for an existing scan to finish.")
    scan_id = str(uuid4())
    uploads_root = settings.data_dir / "uploads" / scan_id
    submitted = False
    try:
        form = await request.form(max_files=settings.max_documents + 1, max_fields=10,
                                  max_part_size=settings.max_json_bytes)
        request.state.upload_form = form
        topology = [item for item in form.getlist("topology")
                    if hasattr(item, "filename") and hasattr(item, "read") and hasattr(item, "close")]
        if len(topology) != 1:
            raise HTTPException(422, "Upload exactly one .pkt file in the topology field.")
        raw_name = PurePosixPath((topology[0].filename or "").replace("\\", "/")).name.strip()
        if not raw_name or raw_name in {".", ".."} or any(ord(char) < 32 for char in raw_name):
            raise HTTPException(422, "Choose a valid Packet Tracer filename.")
        if Path(raw_name).suffix.lower() != ".pkt":
            raise HTTPException(422, "Packet Tracer network scans accept one .pkt saved network.")
        display_name = re.sub(r"[^A-Za-z0-9._ ()-]", "_", raw_name)[:180] or "network.pkt"
        if not display_name.lower().endswith(".pkt"):
            display_name = display_name.rsplit(".", 1)[0] + ".pkt"
        use_model = str(form.get("use_model", "false")).lower() in {"true", "1", "on"}
        documents = [item for item in form.getlist("documents")
                     if hasattr(item, "filename") and hasattr(item, "read") and hasattr(item, "close")]
        uploads_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        artifact_path = uploads_root / "topology.pkt"
        digest = hashlib.sha256()
        size = 0
        async with await open_file(artifact_path, "xb") as output:
            while chunk := await topology[0].read(64 * 1024):
                size += len(chunk)
                if size > settings.max_packet_tracer_bytes:
                    raise ValueError("Packet Tracer upload exceeds the 10 MB limit.")
                digest.update(chunk)
                await output.write(chunk)
        await topology[0].close()
        if size < 32:
            raise ValueError("Packet Tracer upload is too small to be a saved network.")
        saved_documents = await save_uploads(documents, uploads_root) if documents else []
        if saved_documents:
            await run_in_threadpool(write_manifest, uploads_root, saved_documents)
        with Session.begin() as db:
            db.add(Scan(id=scan_id, repository=display_name, source="packet_tracer", payload={
                "analysis_domain": "network", "schema_version": 1, "use_model": use_model,
                "target": {"kind": "packet_tracer", "label": display_name, "artifact_sha256": digest.hexdigest()},
                "artifact": {"name": display_name, "sha256": digest.hexdigest(), "size_bytes": size,
                             "packet_tracer_version": "pending decode", "decoder": "cisco-pka-to-xml",
                             "decoder_commit": "efe407c41227d097f9469ed941f71371e7314074"},
                "documentation": {"trust": "untrusted-hints-only", "documents": [
                    {"id": d.id, "name": d.name, "extension": d.extension, "size_bytes": d.size_bytes,
                     "sha256": d.sha256, "status": "queued", "characters_extracted": 0,
                     "headings": [], "excerpt": ""} for d in saved_documents], "business_context": []},
            }))
        def run():
            try:
                execute_network_scan(scan_id, artifact_path, display_name, use_model, digest.hexdigest())
            finally:
                capacity.release()
        try:
            request.app.state.executor.submit(run)
        except RuntimeError as exc:
            update_scan(scan_id, status="failed", stage="failed", error="Could not schedule the scan. Please retry.")
            raise HTTPException(503, "Could not schedule the scan. Please retry.") from exc
        submitted = True
        return {"id": scan_id, "status": "queued", "documents": len(saved_documents)}
    except (ClientDisconnect, MultipartParseError) as exc:
        raise HTTPException(400, "The upload was interrupted or malformed.") from exc
    except ValueError as exc:
        raise HTTPException(422, scrub(str(exc))) from exc
    finally:
        with CancelScope(shield=True):
            if not submitted:
                capacity.release()
                await run_in_threadpool(shutil.rmtree, uploads_root, ignore_errors=True)
            form = getattr(request.state, "upload_form", None)
            if form is not None:
                await form.close()


def enqueue_scan(executor, scan_id, body, saved_documents):
    pending_documents = [
        {
            "id": document.id,
            "name": document.name,
            "extension": document.extension,
            "size_bytes": document.size_bytes,
            "sha256": document.sha256,
            "status": "queued",
            "characters_extracted": 0,
            "headings": [],
            "excerpt": "",
        }
        for document in saved_documents
    ]
    with Session.begin() as db:
        db.add(Scan(
            id=scan_id, repository=body.repository, source=body.source,
            payload={"use_model": body.use_model, "documentation": {
                "trust": "untrusted-hints-only",
                "documents": scrub(pending_documents),
                "business_context": [],
            }},
        ))

    def run():
        try:
            execute_scan(scan_id, body)
        finally:
            capacity.release()

    try:
        executor.submit(run)
    except RuntimeError as exc:
        update_scan(scan_id, status="failed", stage="failed", error="Could not schedule the scan. Please retry.")
        raise HTTPException(503, "Could not schedule the scan. Please retry.") from exc


@app.get("/api/scans")
def list_scans():
    with Session() as db:
        return [
            serialize(s, db, detail=False) for s in db.scalars(select(Scan).order_by(Scan.created_at.desc()).limit(100))
        ]


@app.get("/api/scans/{id}")
def get_scan(id: str):
    with Session() as db:
        scan = db.get(Scan, id)
        if not scan:
            raise HTTPException(404, "Scan not found.")
        return serialize(scan, db)


@app.post("/api/scans/{id}/overview", status_code=202)
def create_overview(id: str, request: Request):
    # This app runs one API worker. Serialize enqueue decisions so polling tabs
    # cannot schedule the same local inference repeatedly.
    with overview_lock:
        scan = get_scan(id)
        if scan["status"] != "completed":
            raise HTTPException(409, "Wait for the scan to complete.")
        overview = scan.get("product_overview", {})
        if overview.get("status") in {"queued", "generating", "ready"}:
            return overview
        if not capacity.acquire(blocking=False):
            raise HTTPException(429, "The local queue is full. Try again after a scan finishes.")
        try:
            update_scan(id, product_overview={"status": "queued"})

            def run_overview():
                try:
                    generate_overview(id)
                finally:
                    capacity.release()

            request.app.state.executor.submit(run_overview)
        except Exception:
            capacity.release()
            update_scan(id, product_overview={"status": "unavailable", "message": "Please retry the overview."})
            raise
    return {"status": "queued"}


@app.post("/api/scans/{id}/business-impact", status_code=202)
def create_business_impact(id: str, request: Request):
    with business_impact_lock:
        scan = get_scan(id)
        if scan["status"] != "completed":
            raise HTTPException(409, "Wait for the scan to complete.")
        impact_overview = scan.get("business_impact_overview", {})
        if impact_overview.get("status") in {"queued", "generating", "ready"}:
            return impact_overview
        if not capacity.acquire(blocking=False):
            raise HTTPException(429, "The local queue is full. Try again after a scan finishes.")
        try:
            update_scan(id, business_impact_overview={"status": "queued"})

            def run_business_impact():
                try:
                    generate_business_impact(id)
                finally:
                    capacity.release()

            request.app.state.executor.submit(run_business_impact)
        except Exception:
            capacity.release()
            update_scan(id, business_impact_overview={
                "status": "unavailable",
                "message": "Please retry the business impact overview.",
            })
            raise
    return {"status": "queued"}


@app.patch("/api/scans/{id}/findings/{finding_id}")
def feedback(id: str, finding_id: str, body: Feedback):
    with write_session() as db:
        scan = locked_scan(db, id)
        if not scan:
            raise HTTPException(404, "Scan not found.")
        if scan.status != "completed":
            raise HTTPException(409, "Wait for the scan to complete before reviewing findings.")
        findings = [dict(f) for f in scan.payload.get("findings", [])]
        finding = next((f for f in findings if f["id"] == finding_id), None)
        if not finding:
            raise HTTPException(404, "Finding not found.")
        revision = finding.get("review_revision", 0)
        if body.expected_review_revision is not None and body.expected_review_revision != revision:
            raise HTTPException(409, "This finding was reviewed elsewhere. Refresh and retry.")
        before = {key: finding.get(key, "") for key in ("review_status", "review_note")}
        if body.status is not None:
            finding.update(review_status=body.status, review_note=scrub(body.note))
        if body.assignment is not None:
            before["assignment"] = finding.get("assignment")
            finding["assignment"] = scrub(body.assignment.model_dump(mode="json"))
        finding["review_revision"] = revision + 1
        db.add(ReviewEvent(scan_id=id, finding_id=finding_id, payload=scrub({
            "before": before, "after": {key: finding[key] for key in before},
            "revision": revision + 1,
        })))
        scan.payload = {**scan.payload, "findings": findings}
        scan.updated_at = now()

    return finding


@app.delete("/api/scans/{id}/documents")
def delete_documents(id: str):
    with overview_lock, business_impact_lock, write_session() as db:
        scan = locked_scan(db, id)
        if not scan:
            raise HTTPException(404, "Scan not found.")
        if scan.status not in {"completed", "failed"} or any(
            scan.payload.get(key, {}).get("status") in {"queued", "generating"}
            for key in ("product_overview", "business_impact_overview")
        ):
            raise HTTPException(409, "Wait for this scan's work to finish before deleting context.")
        db.execute(delete(ScanDocument).where(ScanDocument.scan_id == id))
        payload = dict(scan.payload)
        for key in ("product_overview", "business_impact_overview"):
            payload.pop(key, None)
        documentation = payload.get("documentation") or {}
        documents = documentation.get("documents", [])
        if documents or documentation.get("business_context"):
            if "findings" in payload:
                payload["findings"] = [
                    {**finding, "reasoning": None} if finding.get("reasoning") else finding
                    for finding in payload["findings"]
                ]
            if "llm_runs" in payload:
                payload["llm_runs"] = [
                    {**run, "context_status": "deleted"} if run.get("status") == "accepted" else run
                    for run in payload["llm_runs"]
                ]
            prefixes = tuple(f"Could not extract {doc['name']}: " for doc in documents)
            if prefixes and "warnings" in payload:
                payload["warnings"] = [warning for warning in payload["warnings"] if not warning.startswith(prefixes)]
        payload["documentation"] = {"trust": "untrusted-hints-only", "documents": [], "business_context": [], "deleted": True}
        scan.payload = payload
        scan.updated_at = now()
    return {"status": "deleted"}


@app.get("/api/scans/{id}/export")
def export_scan(id: str, format: str = "json"):
    scan = get_scan(id)
    if scan["status"] != "completed":
        raise HTTPException(409, "Report is available when the scan completes.")
    if format == "json":
        return Response(
            json.dumps(scan, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="invaria-{id}.json"'},
        )
    if format != "markdown":
        raise HTTPException(422, "Export format must be json or markdown.")
    lines = [
        "# Invaria security report",
        "",
        (f"Target: {plain_text(scan.get('target', {}).get('label', scan['repository']))}" if scan.get("analysis_domain") == "network"
         else f"Repository: {plain_text(scan['repository'])}"),
        *([f"Packet Tracer version: {plain_text(scan.get('artifact', {}).get('packet_tracer_version', 'unknown'))}",
           f"Artifact SHA-256: {plain_text(scan.get('artifact', {}).get('sha256', ''))}"] if scan.get("analysis_domain") == "network" else [f"Commit: {plain_text(scan.get('commit', ''))}"]),
        "",
        ("This report examines a saved simulation model, not live state. Physical connections do not prove forwarding or reachability." if scan.get("analysis_domain") == "network"
         else "Static candidates require manual review; this report is not proof of exploitability."),
        "",
    ]
    algorithm = scan.get("algorithm", {})
    if algorithm:
        lines += [
            "## Analysis algorithm",
            "",
            f"{algorithm.get('code_name', 'Unknown')} {algorithm.get('version', '')}".strip(),
            "",
            algorithm.get("policy", ""),
            "",
        ]
    overview = scan.get("product_overview", {})
    if overview.get("status") == "ready":
        lines += ["## Product overview", "", plain_text(overview["summary"]), ""]
        lines += [f"- {plain_text(activity)}" for activity in overview.get("activities", [])]
        lines += ["", plain_text(overview["document_context"]), "", "AI-generated context; not a security assessment.", ""]
    documentation = scan.get("documentation", {})
    if scan.get("analysis_domain") == "network":
        network = scan.get("network", {})
        coverage = scan.get("coverage", {})
        lines += ["## Network inventory", "",
            f"- Devices: {coverage.get('parsed_devices', 0)} parsed; {coverage.get('unsupported_devices', 0)} unsupported",
            f"- Configurations: {coverage.get('configs_available', 0)} present; {coverage.get('configs_complete', 0)} complete",
            f"- Physical links: {coverage.get('resolved_links', 0)} resolved; {coverage.get('unresolved_links', 0)} unresolved",
            "", "| Device | Type | Interfaces | Configuration |", "| --- | --- | ---: | --- |"]
        lines += [f"| {plain_text(device.get('name', ''))} | {plain_text(device.get('type', 'unknown'))} | {len(device.get('interfaces', []))} | {'present' if device.get('config_available') else 'unavailable'} |"
            for device in network.get("devices", [])]
        lines += ["", "Physical cable links do not prove forwarding or reachability.", ""]
    if documentation.get("documents"):
        lines += ["## Untrusted business documentation", ""]
        lines += [
            "These documents are context hints only. They are not source evidence or ground truth for security findings.",
            "",
        ]
        lines += [
            f"- {plain_text(document['name'])} ({document['status']}; {document['characters_extracted']} extracted characters)"
            for document in documentation["documents"]
        ]
        lines.append("")
    business_impact = scan.get("business_impact_overview", {})
    impacts_by_finding = {
        impact["finding_id"]: impact
        for impact in business_impact.get("impacts", [])
    }
    if business_impact.get("status") == "ready":
        lines += ["## Business impact overview", "", plain_text(business_impact["summary"]), ""]
    for finding in scan.get("findings", []):
        lines += [
            f"## {plain_text(finding['title'])}",
            "",
            f"Severity: {finding['severity']} | Confidence: {finding['confidence']} | Review: {finding['review_status']}",
            "",
            plain_text(finding["summary"]),
            "",
            "Impact: " + plain_text(finding["impact"]),
            "",
        ]
        decision = finding.get("algorithm")
        if decision:
            gate = decision.get("evidence_gate", {})
            lines += [
                "Algorithm decision: " + decision.get("decision", "unknown"),
                "",
                "Evidence gate: "
                + ("passed" if gate.get("passed") else "not passed")
                + "; observed "
                + ", ".join(gate.get("observed_kinds", [])),
                "",
            ]
        if impact := impacts_by_finding.get(finding["id"]):
            lines += [
                "Potential business impact: " + plain_text(impact["business_impact"]),
                "",
                "Affected areas: " + ", ".join(map(plain_text, impact["affected_areas"])),
                "",
                "Business context caveat: " + plain_text(impact["caveat"]),
                "",
            ]
        lines += [
            "Remediation: " + plain_text(finding["remediation"]),
            "",
        ]
        for ev in finding["evidence"]:
            lines += [f"{plain_text(ev['file'])}:{ev['line']}", "", fenced(ev["snippet"], "text"), ""]
        for reference in finding.get("references", []):
            lines += [f"Guidance: [{plain_text(reference['title'])}]({reference['url']})", ""]
    lines += ["## Review notes and audit", ""]
    for finding in scan.get("findings", []):
        lines += [f"- {finding['id']}: {finding.get('review_status', 'open')}; revision {finding.get('review_revision', 0)}", plain_text(finding.get("review_note", "")), ""]
        if assignment := finding.get("assignment"):
            assignee = plain_text(assignment.get("assignee") or "Unassigned")
            due_date = assignment.get("due_date") or "No due date"
            follow_up = assignment["follow_up"].replace("_", " ")
            lines += [f"  Assignee: {assignee} | Due: {due_date} | Follow-up: {follow_up}", ""]
    # Both exports use the same serialized source; include all caveats and provenance.
    audit = {key: scan.get(key) for key in ("warnings", "coverage", "network", "artifact", "target", "rule_coverage", "decisions", "algorithm", "semgrep", "model_status", "llm_runs", "retrieval_modes", "review_history", "analysis_manifest")}
    lines += ["## Audit record", "", fenced(json.dumps(audit, indent=2, default=str), "json"), ""]
    lines += ["## Coverage limitations", "", *["- " + x for x in scan.get("limitations", [])]]
    return Response(
        "\n".join(lines),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="invaria-{id}.md"'},
    )


@app.post("/api/knowledge/index")
def knowledge_index():
    if not knowledge_lock.acquire(blocking=False):
        raise HTTPException(429, "Knowledge indexing is already running. Retry when it finishes.")
    try:
        return index_knowledge()
    except Exception as exc:
        raise HTTPException(
            503, "Vector indexing requires PostgreSQL with pgvector and the EmbeddingGemma model in Ollama."
        ) from exc
    finally:
        knowledge_lock.release()

app.include_router(studio_router(capacity, get_scan))
