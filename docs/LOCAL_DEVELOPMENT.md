# Local development

## What you need

- Python 3.11 or newer, with `venv` and `pip`
- Node.js 24 or newer and npm
- A C compiler (`gcc`, `clang`, or `tcc`) to build the Packet Tracer decoder
- Internet access during the first dependency install and for public GitHub scans
- Ollama and Docker only for their optional features

Run commands from the repository root. The default API listens on `127.0.0.1:8000` and the site listens on `127.0.0.1:3000`. Local mode does not require a token, so keep both bound to loopback.

## First run

On Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 -Setup
```

On macOS or Linux:

```sh
sh scripts/dev.sh
```

The shell script installs dependencies when `.venv` does not exist. The PowerShell `-Setup` flag forces a clean dependency install. Open <http://127.0.0.1:3000>. Check <http://127.0.0.1:8000/api/health> for a JSON response with `"status":"ok"`. `Ctrl+C` stops the site and API.

If you need to run the services separately, use two terminals:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
.venv/bin/pip install --no-deps -e .
.venv/bin/python -m uvicorn invaria.api:app --host 127.0.0.1 --port 8000
```

```sh
cd frontend
npm ci
npm run dev
```

On Windows, replace `.venv/bin` with `.venv/Scripts` and `python3` with `python`.
The development scripts build the pinned decoder library before starting the API. If you start the API manually and want Packet Tracer scans, run `.venv/Scripts/python.exe -m invaria.network.build_decoder` on Windows or `.venv/bin/python -m invaria.network.build_decoder` on macOS/Linux first.

## First scan

1. In the workspace, select **Test fixture → Authorization · vulnerable** and run analysis. Open its BOLA candidate to inspect evidence and assumptions.
2. Select **Authorization · fixed**. It should have no BOLA candidate.
3. Try **Sensitive payment write · vulnerable** to inspect a refund amount path, then confirm or dismiss the finding with a note.
4. Reload and inspect the saved review. Export JSON or Markdown to see the same evidence in a report.

Public GitHub scans require network access and can be affected by GitHub rate limits. A private repository is not accepted. Scanned repositories are read as source data; their dependencies and scripts are not executed.

## Optional services

| Goal | Steps |
| --- | --- |
| PostgreSQL | Run `docker compose up -d db`; copy `.env.example` to `.env`; set `INVARIA_DATABASE_URL` to the commented local PostgreSQL URL in that file; restart the API. |
| Local model review | Install Ollama, pull `gemma4:e4b`, and select **Include Gemma evidence review** before a scan. This model is a substantial download and needs sufficient memory. |
| Vector guidance | With PostgreSQL and Ollama running, pull `embeddinggemma`, then `POST /api/knowledge/index`. |
| Container stack | Run `docker compose up --build -d`; site: <http://127.0.0.1:3001>, API docs: <http://127.0.0.1:8001/docs>. |

The built-in checks still run when Ollama is unavailable. The model review is optional and its prose does not turn a potential finding into proof. SQLite uses category-based guidance instead of vector search.

## Verify changes

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check backend tests
npm --prefix frontend run build
```

On Windows use `.venv/Scripts/python.exe` in place of `.venv/bin/python`. The tests use an isolated database. Set `INVARIA_TEST_POSTGRES_URL` to run the optional PostgreSQL integration check.

## Common problems

| Symptom | Check |
| --- | --- |
| Site opens but scans fail | Visit `/api/health` on port 8000. Restart the API and inspect its terminal output. |
| Port 3000 or 8000 is in use | Stop the process occupying that port before rerunning the scripts. The site proxy expects the API on port 8000 unless `INVARIA_API_URL` is set for the frontend process. |
| `npm ci` fails | Check Node.js 24+ and rerun setup with network access. Do not replace `npm ci` with an unlocked dependency install. |
| Model choice is unavailable | Check that Ollama is running and the configured model is installed. Static analysis still works. |
| GitHub scan fails | Confirm the URL is a public GitHub repository and inspect GitHub rate-limit or network errors in the scan record. |

For private hosting, follow the [deployment requirements](../README.md#private-hosted-deployment). The local scripts and Compose file are for a trusted developer machine.
