"""Parent-process orchestration for isolated Packet Tracer examination."""

import json
import sys
from time import perf_counter

from ..algorithm import scan_ledger
from ..config import settings
from ..documents import process_documents
from ..models import Finding
from ..process import ProcessLimitError, run_bounded
from ..reasoning import model_health
from ..storage import document_metadata, replace_scan_documents, update_scan
from .reasoning import GUIDANCE, reason_network


def execute_network_scan(scan_id, artifact_path, display_name, use_model=False, expected_sha256=None):
    started = perf_counter()
    uploads_root = settings.data_dir / "uploads" / scan_id
    events = []
    retrieval_modes = ["curated_network_guidance"]

    def stage(name, message):
        events.append({"stage": name, "message": message, "elapsed_seconds": round(perf_counter() - started, 2)})
        update_scan(scan_id, status="running", stage=name, events=events)

    try:
        stage("ingestion", "Reading the saved network artifact and optional untrusted requirements documents.")
        documents = process_documents(uploads_root)
        replace_scan_documents(scan_id, documents)
        documentation = {"trust": "untrusted-hints-only", "documents": document_metadata(documents),
          "business_context": [{"name": d["name"], "headings": d["headings"], "excerpt": d["excerpt"]}
            for d in documents if d["status"] == "ingested"]}
        update_scan(scan_id, documentation=documentation)
        stage("decoding", "Decoding the saved network in a resource-bounded worker.")
        try:
            result = run_bounded([sys.executable, "-I", "-m", "invaria.network.worker", str(artifact_path.resolve()),
              display_name],
              timeout=120, stdout_limit=32 * 1024 * 1024, worker_env={
                "INVARIA_MAX_XML_BYTES": str(64 * 1024 * 1024),
              })
        except ProcessLimitError as exc:
            raise ValueError("Packet Tracer analysis exceeded its time or resource limits.") from exc
        if result.returncode != 0:
            try:
                message = json.loads(result.stdout).get("error", "")
            except (ValueError, AttributeError):
                message = ""
            if message:
                raise ValueError(message)
            raise ValueError("Packet Tracer decoder could not complete this artifact.")
        report = json.loads(result.stdout)
        if "error" in report:
            raise ValueError(report["error"])
        if expected_sha256 and report.get("artifact", {}).get("sha256") != expected_sha256:
            raise ValueError("Uploaded artifact fingerprint changed before analysis.")
        report["findings"] = [Finding.model_validate(item) for item in report["findings"]]
        stage("verification", "Checking every finding against the redacted extracted snapshot.")
        warnings = report.pop("warnings", []) + [f"Could not extract {d['name']}: {d.get('error', 'unknown error')}" for d in documents if d["status"] == "unreadable"]
        health = model_health() if use_model else {"reasoning_ready": False, "model_digests": {}}
        if use_model and not health["reasoning_ready"]:
            warnings.append(f"Requested model {settings.reasoning_model} is unavailable. Network findings have deterministic evidence only.")
        model_status = "not-requested" if not use_model else "completed" if health["reasoning_ready"] else "unavailable"
        if use_model and not report["findings"]:
            model_status = "no-candidates"
        if use_model and health["reasoning_ready"]:
            stage("reasoning", "Reviewing redacted network evidence with curated network guidance.")
            deadline = perf_counter() + settings.model_job_timeout
            for finding in report["findings"]:
                finding.references = [{"title": item["title"], "url": item["url"]}
                    for item in GUIDANCE if item["rule_id"] == finding.rule_id]
                remaining = deadline - perf_counter()
                if remaining <= 0:
                    model_status = "partial"
                    warnings.append("Network model review reached its time budget. Static findings were retained.")
                    break
                try:
                    finding.reasoning = reason_network(finding, documentation["business_context"], remaining)
                except Exception:
                    model_status = "partial"
                    warnings.append(f"Network model review was unavailable or rejected for {finding.id}; static finding retained.")
        else:
            for finding in report["findings"]:
                finding.references = [{"title": item["title"], "url": item["url"]}
                    for item in GUIDANCE if item["rule_id"] == finding.rule_id]
        stage("report", "Saving the network inventory, topology, coverage, and findings.")
        report["analysis_manifest"] = {"schema_version": report["schema_version"],
          "decoder": report["artifact"]["decoder"], "decoder_commit": report["artifact"]["decoder_commit"],
          "model_digest": health.get("model_digests", {}).get(settings.reasoning_model),
          "full_replay": "unavailable; raw Packet Tracer artifacts are deleted after analysis"}
        report["algorithm"] = scan_ledger(report["findings"])
        serialized_findings = [finding.model_dump() for finding in report.pop("findings")]
        update_scan(scan_id, status="completed", stage="completed", **report,
          documentation=documentation, warnings=warnings,
          events=events + [{"stage": "completed", "message": "Network report saved.", "elapsed_seconds": round(perf_counter() - started, 2)}],
          model_status=model_status, retrieval_modes=retrieval_modes, duration_seconds=round(perf_counter() - started, 2),
          findings=serialized_findings,
          decisions=[{"finding_id": f["id"], "rule_id": f["rule_id"], "outcome": "reported", "reason": "network evidence verified"} for f in serialized_findings])
    except Exception as exc:
        message = str(exc) if isinstance(exc, ValueError) else "Network scan failed while decoding the saved artifact."
        update_scan(scan_id, status="failed", stage="failed", error=message, events=events)
    finally:
        if uploads_root.exists() and uploads_root.resolve().is_relative_to((settings.data_dir / "uploads").resolve()):
            import shutil
            shutil.rmtree(uploads_root)
