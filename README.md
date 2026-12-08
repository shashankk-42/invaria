# Invaria

Invaria reviews public JavaScript and TypeScript repositories for potential authorization, business-flow, injection, and credential risks. It also examines saved Cisco Packet Tracer `.pkt` networks for inventory, topology, and explicit configuration issues. It maps evidence, presents review views, and saves human decisions. Optional local Gemma review adds advisory context.

The security decision policy is **INVARIANT** (Invariant-based Networked Verification and Attack-path Reasoning). Its implementation and the next evaluation gates are described in [docs/INVARIANT_ENGINE.md](docs/INVARIANT_ENGINE.md).

**TaskForge is a scan target, not Invaria's codebase.** Its checkout is in the ignored `app/` directory. Invaria never installs or executes a scanned repository.

| Start here | Purpose |
| --- | --- |
| [Local development](docs/LOCAL_DEVELOPMENT.md) | Prerequisites, first run, troubleshooting, and checks |
| [Web experience](docs/WEB_EXPERIENCE.md) | Pages, image assets, motion, and accessibility |
| [TaskForge demo](docs/TASKFORGE_DEMO.md) | A real repository scan and a source-based review decision |
| [Private hosted deployment](#private-hosted-deployment) | Single-operator deployment requirements and limits |
| [INVARIANT engine](docs/INVARIANT_ENGINE.md) | How candidates and evidence gates work |
| [Investigation Studio](docs/INVESTIGATION_STUDIO.md) | Saved comparisons, evidence paths, and API |

## Start locally

Requirements: Python 3.11+, Node.js 24+, npm. Run from this repository root. The first run installs locked Python and npm dependencies.

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 -Setup
```

macOS / Linux:

```sh
sh scripts/dev.sh
```

Open **http://127.0.0.1:3000**. The API readiness endpoint is **http://127.0.0.1:8000/api/health**, and API documentation is at **http://127.0.0.1:8000/docs**. Stop both services with Ctrl+C. Later Windows runs can omit `-Setup`. See [local development](docs/LOCAL_DEVELOPMENT.md) if a port is occupied or setup fails.

The default database is SQLite in `.data/invaria.db`; fixture and static scans work without Docker or a model download. Copy `.env.example` to `.env` to configure PostgreSQL or Ollama. `.env` is ignored by Git. Leave the local API bound to loopback: local mode has no authentication by default.

## PostgreSQL and local models

```powershell
docker compose up -d db
ollama pull gemma4:e4b
ollama pull embeddinggemma
```

Set this in `.env` to use the Compose database from the local API:

```dotenv
INVARIA_DATABASE_URL=postgresql+psycopg://invaria:invaria-local-dev@127.0.0.1:15432/invaria
```

Restart the API, then index the five small, curated security guidance documents:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/knowledge/index
```

The index stores 768-dimensional EmbeddingGemma vectors in PostgreSQL and retrieves guidance by cosine distance. SQLite uses an explicitly labeled category-based guidance fallback. The model selector becomes available when Ollama reports the configured Gemma model as installed. Inference requires enough RAM/VRAM for that model; E4B is a substantial download.

The provider URL and models are configurable with `INVARIA_OLLAMA_URL`, `INVARIA_REASONING_MODEL`, and `INVARIA_EMBEDDING_MODEL`. No remote paid inference service is configured. Missing or invalid model output never silently becomes a model-verified finding.

## Complete Docker stack

```powershell
docker compose up --build -d
```

- Dashboard: **http://127.0.0.1:3001**
- API and docs: **http://127.0.0.1:8001/docs**
- PostgreSQL: local port **15432**, persistent named volume

The development API image includes Semgrep CE in a separate Python environment. Ollama runs on the host and is reached through `host.docker.internal`. After models are downloaded, index guidance through port 8001. Docker binds published ports to loopback, runs the scanner as an unprivileged user, drops capabilities and limits its resources. `docker compose down` stops containers while preserving database volumes.

Local and Docker APIs can run concurrently on their different ports. **Use one API worker per database.** The bounded in-process queue marks interrupted jobs as failed on restart. Submit those jobs again from the workspace.

## Try the complete flow

1. Select **Test fixture → Authorization · vulnerable** and run analysis. Expect one BOLA candidate. Open it to inspect the route and controller evidence, assumptions, remediation, and review actions.
2. Select **Authorization · fixed**. Expect zero BOLA candidates and a graph edge showing the owner constraint.
3. Repeat with SQL injection and credential fixtures. Each vulnerable case has one candidate; each fixed case has zero.
4. Enable **Include Gemma evidence review** and rerun a vulnerable fixture. The advisory review appears alongside the original static evidence.
5. Scan `https://github.com/shashankk-42/taskforge-decentralized-compute-marketplace`. Inspect its endpoint graph and coverage before reviewing candidates.
6. Confirm or dismiss a finding with a note. Reload and export JSON or Markdown; the review remains saved.
7. Select **Packet Tracer**, upload one saved `.pkt` file (up to 10 MB), and optionally attach network requirements. Review **Overview / Topology / Devices / Findings / Coverage & audit**. The decoder is pinned, but compatibility has not yet been checked against authentic Packet Tracer files; provide versioned samples before relying on a supported-version claim.

### Packet Tracer decoder setup

The Windows/macOS/Linux development scripts build the pinned Twofish decoder library when they start (requires `gcc`, `clang`, or `tcc`). Docker builds it into the API image. To build it manually, run `.venv/Scripts/python.exe -m invaria.network.build_decoder` on Windows or `.venv/bin/python -m invaria.network.build_decoder` on macOS/Linux. The `.pkt` file is deleted after analysis; the report retains the artifact hash, decoder provenance, and redacted configuration excerpts. `.pka` activities, `.pkz` packages, simulation, and reachability/policy reasoning are outside this release.

## Optional business documentation

Use **Add docs** beside the repository URL to attach up to ten Markdown, text, PDF, DOCX, or legacy DOC files (8 MB each, 25 MB total). Invaria extracts a bounded, readable summary so the model can understand stated product behavior, workflows, API intent, and data ownership assumptions.

Every uploaded document is marked **untrusted context**. It is stored separately from the repository snapshot, is never parsed as code, sent to Semgrep, added to the application graph, or accepted as finding evidence. It can only help frame questions for a human reviewer or optional Gemma review. The Coverage & audit tab lists document extraction status, headings, and excerpts; raw document text is omitted from reports and API responses. Scanning the same repository again always creates a new scan ID and an isolated source/document snapshot, so each run can have its own attached context.

## CLI and verification

```powershell
.venv/Scripts/python.exe -m invaria.cli evaluate
.venv/Scripts/python.exe -m invaria.cli scan bola-vulnerable --fixture --model --output artifacts/fixture.json
.venv/Scripts/python.exe -m invaria.cli scan https://github.com/shashankk-42/taskforge-decentralized-compute-marketplace --output artifacts/taskforge.json
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m ruff check backend tests
npm --prefix frontend run build
```

On macOS/Linux replace `.venv/Scripts/python.exe` with `.venv/bin/python`. An opt-in PostgreSQL/live embedding integration test runs when `INVARIA_TEST_POSTGRES_URL` is set. Tests use an isolated database and include the HTTP scan/review/export lifecycle, vulnerable/fixed pairs, false-positive controls, URL restrictions, and fabricated model reference rejection.

## Architecture

```text
Public GitHub URL or bundled fixture
  + optional business documentation (untrusted hints only)
  → Immutable commit + bounded source-only ingestion
  → Tree-sitter JS/TS extraction in a subprocess
  → Typed route/function/query/model security graph
  → BOLA, sensitive business-flow, injection and credential hypotheses + Semgrep baseline
  → Source evidence and trusted OWASP/CWE guidance
  → Optional Gemma structured review
  → Evidence/reference verification
  → SQLAlchemy persistence (PostgreSQL or local SQLite)
  → Next.js dashboard, review feedback, JSON/Markdown report

Saved Packet Tracer .pkt + optional untrusted requirements
  → bounded upload + SHA-256 → isolated pinned decoder → bounded XML validation
  → normalized device/interface/VLAN/subnet/link model + redacted configuration evidence
  → NET001–NET003 rules + optional evidence-bound Gemma review → report/review/export
```

| Component | Implementation |
| --- | --- |
| API and worker | Python / FastAPI, one bounded local worker |
| Frontend | Next.js 16 / React 19 / TypeScript / accessible Shadcn primitives |
| Parsing | Tree-sitter 0.25.2, JavaScript and TypeScript grammars |
| Baseline SAST | Built-in AST checks; Semgrep CE in Linux Docker |
| Graph | Typed JSON nodes/edges persisted with each scan |
| Persistence | PostgreSQL 17 with pgvector; SQLite fallback |
| Reasoning | Ollama Gemma 4 E4B, replaceable provider function |
| Retrieval | EmbeddingGemma and pgvector cosine distance, curated fallback |

Tree-sitter is pinned to 0.25.2 because 0.26.0 crashed on the supplied TaskForge source on this Windows host. Native analysis runs in a subprocess with a two-minute timeout; Linux additionally applies a 1 GB address-space bound. Source ingestion is limited to 2,000 eligible files, 500 KB per file, and 20 MB total; symlinks, binary artifacts, dependency trees and build output are excluded. GitHub rate limits and unavailable/private repositories produce visible errors.

The database stores the immutable report, graph, evidence, pipeline events, model run audit and human feedback together in one scan JSON record. This intentionally keeps the Week 1 implementation small; it is not the normalized multi-tenant schema proposed for later phases.

Uploaded document metadata and bounded extracted text are retained in a separate `scan_documents` record so they cannot become source evidence by accident. The UI and report only expose metadata, extraction status, headings, and excerpts.

## Supported checks and practical limits

- **Authorization:** request-derived lookups through common Sequelize, Prisma, Mongoose and array lookup patterns. Recognizes direct owner/tenant predicates against authenticated request identity in the same query. Authentication-like middleware names are observations, not proof that authentication is correct.
- **Business flows:** request-controlled writes to high-impact financial, commerce, and state fields. Optional `.invaria/invariants.json` declares sensitive flows and expected server-side control markers. A marker confirms named code is present; it does not prove a transaction, idempotency, or state rule is semantically correct.
- **Injection:** direct request input and basic local aliases reaching query text, eval or shell execution. Separate SQL value parameters are treated differently from executable statement text.
- **Secrets:** credential-like string assignments with redacted evidence. A candidate may be a test credential and requires review.
- **Parsing:** static Express routes, basic named handlers and relative imports, bounded local call following, route prefixes for simple mounts, Prisma/SQL schema names.
- **Packet Tracer:** saved-network inventory, explicit physical links, interface addresses/VLANs when present, and explicit Telnet, cleartext-credential, and SNMP write-community observations. It does not establish that a device is live or reachable, and a physical link is not an attack path. Decoder compatibility remains unverified until authentic versioned samples are checked against Packet Tracer itself.

The engine is **not a complete interprocedural taint or state-machine analyzer**. Dynamic routers, complex module exports, parameter passing across functions, post-query authorization guards, full control-flow dominance, database row policies, custom sanitizers, external identity providers, semantic validation of business controls, and multi-step state transitions may be missed. Unsupported handlers and parsing failures are reported in coverage. A zero-finding result is not a security certificate.

`static-evidence-verified` means file locations and snippets match the source snapshot. Model JSON and evidence IDs (plus explicit file:line citations) are checked. **Model prose is advisory and still needs human review.** Rule confidence is a fixed heuristic, not a calibrated probability. Findings are potential weaknesses, not dynamically demonstrated exploits. No generated patch, exploit execution, automatic PR, OAuth, organization accounts, GitHub App or multi-tenant deployment is included in this Week 1 scope.

## Private hosted deployment

Use one instance per trusted operator. `INVARIA_DEPLOYMENT=production` requires PostgreSQL, a bearer token, an exact hostname allowlist, and the built-in scanner. It disables Swagger and OpenAPI. `/api/health` uses the same bearer token and returns 503 when the database probe fails.

1. Build the API image with `docker build --build-arg INVARIA_INSTALL_SEMGREP=false -t invaria-api .`. Set `INVARIA_SEMGREP_ENABLED=false` at runtime. The optional local Semgrep CLI currently pins or constrains dependencies with published advisories, including wcmatch. Keep that extra out of the hosted image until compatible fixes are available.
2. Set `INVARIA_DATABASE_URL` to a PostgreSQL URL using the `postgresql+psycopg` driver and a dedicated database role. Configure trusted database TLS as required by your host. Give the database persistent encrypted storage, schedule backups, and verify a restore before going live. Use a session connection for the ownership lock. Provision the `vector` extension with a database administrator if using vector retrieval.
3. Generate the token with `python -c 'import secrets; print(secrets.token_urlsafe(32))'` and supply it through the deployment's secret store as `INVARIA_API_TOKEN`. Set `INVARIA_ALLOWED_HOSTS` to the JSON list of actual upstream API hostnames, such as `["api"]`. Set `INVARIA_CORS_ORIGINS` to the dashboard's external HTTPS origin as a JSON list, such as `["https://invaria.example.com"]`.
4. Keep the API, dashboard, database, and Ollama on private interfaces. Place a TLS ingress with operator authentication in front of the dashboard. The ingress should validate operator access, replace the incoming `Authorization` header with the service bearer token for `/api/` routes, and preserve the browser's `Origin`. The dashboard forwards those headers to `INVARIA_API_URL`. Keep the bearer out of browser configuration, logs, and URLs. Set request time, connection, and upload limits at the ingress and configure authenticated readiness checks.
5. Run one API worker, using a private writable data directory and temporary storage with disk, process, memory, and CPU limits. Restrict outbound access to the GitHub API and raw-content hosts, PostgreSQL, and the chosen model provider. Keep the database role, ingress, and scanner isolated from other workloads. Monitor disk usage, provider failures, and interrupted jobs.

The local Compose file uses development credentials and loopback ports. Shared or public hosting requires per-user authentication and scan authorization, a durable job runner with safe retries, and a dedicated filesystem and network sandbox for native parsers. Current subprocess protections bound time, output and memory and limit inherited credentials. The parsers still run under the service identity.

## Next milestones

See [the roadmap](docs/ROADMAP.md) for future delivery gates and [MVP fixes](docs/MVP_FIXES.md) for verification and operating limits.

## MVP correctness and reliability

See [MVP fixes](docs/MVP_FIXES.md) for policy behavior, privacy deletion, review revisions/history, Windows/Linux worker limits, streamed request caps, maintenance backups and verification commands. INVARIANT 1.1 treats repository business policy as declared intent and does not suppress sensitive-write candidates solely because control functions are named or called.

## Investigation Studio

Open the Investigation Studio tab in a completed scan to ask supported security questions, play saved evidence paths, and compare related scans. Deterministic answers work without Gemma. See [the demo and API guide](docs/INVESTIGATION_STUDIO.md).

Open **Finding history** in Studio to see how findings changed between saved commits. Open a finding to save an assignee, due date, and follow-up status alongside its review. In the GitHub scan composer, expand **Business-rule templates** to download starter manifests for ownership, payment approvals, and sensitive state transitions.
