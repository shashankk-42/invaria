import json
from pathlib import Path

import httpx
import pytest
from invaria.engine import analyze, verify
from invaria.ingestion import inventory, parse_github_url, verify_public_github_repository
from invaria.reasoning import validate_reasoning

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_fixture_snapshot_preserves_newlines_and_worker_evidence(tmp_path, monkeypatch, newline):
    from invaria import ingestion
    from invaria.worker import isolated_analysis

    fixture_root = tmp_path / "fixture sources"
    fixture = fixture_root / "bola-vulnerable"
    fixture.mkdir(parents=True)
    for source in (ROOT / "fixtures/bola-vulnerable").iterdir():
        content = source.read_text(encoding="utf-8").replace("\n", newline)
        (fixture / source.name).write_bytes(content.encode("utf-8"))
    monkeypatch.setattr(ingestion, "FIXTURES", fixture_root)
    snapshot = tmp_path / "scan snapshot"
    files, _, _ = ingestion.ingest("fixture", "bola-vulnerable", snapshot)

    for name in files:
        assert (snapshot / name).read_bytes() == (fixture / name).read_bytes()
    result = isolated_analysis(snapshot)
    assert len(result["findings"]) == 1
    assert verify(result["findings"][0], files)


@pytest.mark.parametrize("family", ["bola", "injection", "secrets"])
def test_vulnerable_fixed_pairs(family):
    vulnerable = analyze(inventory(ROOT / "fixtures" / f"{family}-vulnerable")[0])
    fixed = analyze(inventory(ROOT / "fixtures" / f"{family}-fixed")[0])
    assert len(vulnerable["findings"]) == 1
    assert not fixed["findings"]


def test_cross_file_graph_and_evidence():
    files = inventory(ROOT / "fixtures/bola-vulnerable")[0]
    result = analyze(files)
    assert result["routes"][0]["path"] == "/api/orders/:id"
    assert result["routes"][0]["resolved"]
    assert {e["kind"] for e in result["graph"]["edges"]} >= {
        "CALLS",
        "QUERIES",
        "READS",
        "RECEIVES",
        "GUARDED_BY",
    }
    assert {e.file for e in result["findings"][0].evidence} == {"routes.ts", "controller.ts"}
    assert verify(result["findings"][0], files)
    result["findings"][0].evidence[0].line = 999
    assert not verify(result["findings"][0], files)


def app(body):
    return {
        "app.js": "const express = require('express'); const app = express();\napp.get('/orders/:id', (req, res) => {\n"
        + body
        + "\n});"
    }


def test_comments_and_strings_are_not_code():
    result = analyze(
        app("// eval(req.body.code);\nconst x = 'eval(req.body.code)';\nreturn res.json({ok:true});")
    )
    assert not result["findings"]


def test_user_supplied_owner_is_not_authorization():
    result = analyze(app("return Order.findOne({where: {id: req.params.id, userId: req.body.userId}});"))
    assert len(result["findings"]) == 1


def test_write_owner_and_or_branch_do_not_prove_authorization():
    for code in [
        "return Order.update({where:{id:req.params.id},data:{userId:req.user.id}});",
        "return Order.findOne({where:{OR:[{id:req.params.id},{userId:req.user.id}]}});",
        "return orders.find(o => o.id === req.params.id || o.userId === req.user.id);",
    ]:
        assert len(analyze(app(code))["findings"]) == 1


def test_same_query_owner_predicate_is_recognized():
    result = analyze(app("return orders.find(o => o.id === req.params.id && o.userId === req.user.id);"))
    assert not result["findings"]


def test_unresolved_handler_is_coverage_gap():
    result = analyze(
        {"routes.ts": "import express from 'express'; const app=express(); app.get('/x', externalHandler);"}
    )
    assert result["coverage"]["routes"] == 1
    assert result["coverage"]["resolved_routes"] == 0
    assert result["warnings"]


def test_unrelated_owner_check_does_not_hide_lookup():
    result = analyze(app("const owner = req.user.id;\nreturn Order.findByPk(req.params.id);"))
    assert len(result["findings"]) == 1


def test_parameterized_query_and_command_array():
    result = analyze(
        app(
            "db.query('select * from x where id = ?', [req.params.id]);\nspawn('tool', [req.params.id], {shell:false});"
        )
    )
    assert not result["findings"]


def test_destructured_request_alias():
    result = analyze(app("const { id } = req.params; return orders.find(o => o.id === id);"))
    assert len(result["findings"]) == 1


def test_secret_is_redacted():
    finding = analyze(inventory(ROOT / "fixtures/secrets-vulnerable")[0])["findings"][0]
    assert "fixture-only" not in finding.model_dump_json()
    assert "[REDACTED]" in finding.evidence[0].snippet


def test_python_credential_fallback_is_reported_with_redacted_evidence():
    report = analyze(
        {
            "settings.py": (
                'import os\n'
                'JWT_SECRET = os.getenv("JWT_SECRET", "local-development-secret-value")\n'
            )
        }
    )
    finding = report["findings"][0]
    assert finding.rule_id == "CFG001"
    assert finding.category == "configuration"
    assert report["coverage"]["python_files"] == 1
    assert "[REDACTED]" in finding.evidence[0].snippet


def test_anonymous_firebase_write_requires_external_rule_review():
    report = analyze(
        {
            "dashboard.html": (
                "async function save(db, value) { "
                "await signInAnonymously(auth); "
                "await addDoc(collection(db, 'comments'), {value}); }"
            )
        }
    )
    finding = report["findings"][0]
    assert finding.rule_id == "FBA001"
    assert finding.category == "authorization"
    assert len(finding.evidence) == 2
    assert report["coverage"]["client_config_files"] == 1


def test_fabricated_model_reference_rejected():
    finding = analyze(inventory(ROOT / "fixtures/bola-vulnerable")[0])["findings"][0]
    raw = {
        "verdict": "consistent",
        "explanation": "A candidate",
        "assumptions": [],
        "remediation": "Scope it",
        "evidence_ids": ["invented"],
    }
    with pytest.raises(ValueError, match="unknown evidence"):
        validate_reasoning(json.dumps(raw), finding)
    raw["evidence_ids"] = [finding.evidence[0].id]
    assert validate_reasoning(json.dumps(raw), finding).verdict == "consistent"
    raw["explanation"] = "The vulnerability is at invented.ts:999"
    with pytest.raises(ValueError, match="unsupported source location"):
        validate_reasoning(json.dumps(raw), finding)


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost/x",
        "https://github.com.evil/a/b",
        "https://user:pass@github.com/a/b",
        "file:///etc/passwd",
        "https://github.com/a/b/tree/main",
        "https://github.com/a/..",
    ],
)
def test_reject_unsafe_repo_urls(url):
    with pytest.raises(ValueError):
        parse_github_url(url)


def test_github_url():
    assert parse_github_url(
        "https://github.com/shashankk-42/taskforge-decentralized-compute-marketplace.git"
    ) == ("shashankk-42", "taskforge-decentralized-compute-marketplace")


def test_missing_github_repository_has_actionable_message(monkeypatch):
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(404)))
    monkeypatch.setattr("invaria.ingestion.github_client", lambda timeout: client)
    with pytest.raises(ValueError, match="cannot find the public repository owner/missing"):
        verify_public_github_repository("https://github.com/owner/missing")


def test_github_snapshot_checks_downloaded_file_against_commit(monkeypatch, tmp_path):
    import hashlib

    from invaria.ingestion import ingest

    content = b"// reviewed source\n"
    blob = hashlib.sha1(f"blob {len(content)}\0".encode() + content, usedforsecurity=False).hexdigest()
    commit = "a" * 40

    def github(request):
        if request.url.host == "raw.githubusercontent.com":
            return httpx.Response(200, content=content.replace(b"reviewed", b"modified"))
        if "/commits/" in request.url.path:
            return httpx.Response(200, json={"sha": commit})
        if "/git/trees/" in request.url.path:
            return httpx.Response(200, json={"tree": [
                {"path": "index.js", "type": "blob", "mode": "100644", "size": len(content), "sha": blob},
            ]})
        return httpx.Response(200, json={"default_branch": "main", "private": False})

    monkeypatch.setattr("invaria.ingestion.github_client", lambda timeout: (
        httpx.AsyncClient(transport=httpx.MockTransport(github))
    ))
    with pytest.raises(ValueError, match="did not match"):
        ingest("github", "https://github.com/owner/project", tmp_path / "snapshot")
    assert not (tmp_path / "snapshot/index.js").exists()
