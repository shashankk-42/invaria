import hashlib
import json
import platform
import random
import statistics
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from invaria.engine import analyze, verify
from invaria.evaluation import evaluate
from invaria.ingestion import FIXTURES, inventory
from invaria.worker import isolated_analysis

base = Path(__file__).parent
matrix = evaluate()
manifest = json.loads(Path("backend/invaria/evaluation.json").read_text())
integrity = Counter()
for case in manifest["cases"]:
    files = inventory(FIXTURES / case["fixture"])[0] if "fixture" in case else case["files"]
    for finding in analyze(files)["findings"]:
        integrity["original_pass"] += verify(finding, files)
        integrity["original_total"] += 1
        for prop, value in [
            ("file", "__missing__.js"),
            ("end_line", 999_999),
            ("snippet", "unrelated source text"),
        ]:
            altered = finding.model_copy(deep=True)
            setattr(altered.evidence[0], prop, value)
            integrity[prop + "_rejected"] += not verify(altered, files)

def synthetic_workload(n):
    return {
        f"route_{i:03d}.js": (
            "const express = require('express');\n"
            "const router = express.Router();\n"
            f"router.get('/status/{i}', (req, res) => res.json({{ok: true}}));\n"
            "module.exports = router;\n"
        )
        for i in range(n)
    }

sizes = [10, 25, 50, 100, 200]
rng = random.Random(20261207)
with TemporaryDirectory(prefix="invaria-benchmark-") as scratch:
    sources = {n: synthetic_workload(n) for n in sizes}
    roots = {n: Path(scratch) / str(n) for n in sizes}
    runs = {n: {"direct": [], "worker": []} for n in sizes}
    for n, root in roots.items():
        root.mkdir()
        for name, content in sources[n].items():
            (root / name).write_bytes(content.encode())
    def run(n, mode, record):
        t0 = perf_counter_ns()
        report = analyze(sources[n]) if mode == "direct" else isolated_analysis(roots[n])
        elapsed = (perf_counter_ns() - t0) / 1_000_000
        assert report["coverage"]["resolved_routes"] == n and not report["findings"]
        if record:
            runs[n][mode].append(elapsed)
    for n in sizes:
        for mode in ("direct", "worker"):
            for _ in range(3):
                run(n, mode, False)
    schedule = [(n, mode) for n in sizes for mode in ("direct", "worker") for _ in range(21)]
    rng.shuffle(schedule)
    for n, mode in schedule:
        run(n, mode, True)

def summary(vals):
    return dict(median=statistics.median(vals), p95=sorted(vals)[19], samples_ms=vals)

data = dict(commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            python=platform.python_version(), os=platform.platform(),
            manifest_sha256=matrix["manifest_sha256"], integrity=integrity,
            scaling={n: {mode: summary(vals) for mode, vals in modes.items()} for n,modes in runs.items()})
(base/"benchmark.json").write_text(json.dumps(data, indent=2))
for n,row in data["scaling"].items():
    print(n, [(mode, round(v["median"],2), round(v["p95"],2)) for mode,v in row.items()])
print(integrity)

