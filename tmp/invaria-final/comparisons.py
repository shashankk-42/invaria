import copy
import hashlib
import importlib.metadata
import json
import platform
import random
import statistics
import subprocess
from collections import Counter
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from invaria import studio
from invaria.algorithm import VERSION
from invaria.engine import analyze, redact, verify
from invaria.evaluation import evaluate
from invaria.ingestion import FIXTURES, inventory

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "study-manifest.json"
PACKAGES = {p: importlib.metadata.version(p) for p in (
    "tree-sitter", "tree-sitter-javascript", "tree-sitter-typescript", "pydantic", "invaria"
)}
RULES = hashlib.sha256(Path("backend/invaria/rules/baseline.yml").read_bytes()).hexdigest()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def snapshot(family, variant):
    return inventory(FIXTURES / f"{family}-{variant}")[0]

def saved(family, variant, identifier, files):
    report = analyze(files)
    return {**report, "id": identifier, "source": "fixture", "status": "completed",
            "repository": f"{family}-{variant}", "commit": digest(json.dumps(files, sort_keys=True).encode()),
            "findings": [f.model_dump() for f in report["findings"] if verify(f, files)],
            "semgrep": {"status": "not-run", "errors": 0}, "analysis_manifest": {
                "algorithm_version": VERSION, "rules_sha256": RULES, "packages": PACKAGES,
                "studio_schema_version": 1, "source_hashes": {k: digest(v.encode()) for k,v in files.items()}}}

def make_pair(family, scenario):
    initial = snapshot(family, "vulnerable")
    covered = snapshot(family, "fixed")
    before_variant = "vulnerable"
    after_variant = "vulnerable"
    after_files = initial
    if scenario == "covered_introduction":
        before_variant = "fixed"
    if scenario in {"covered_disappearance", "missing_relevant_inventory", "incompatible_rule_digest",
                    "duplicate_identity", "missing_rule_coverage"}:
        after_variant, after_files = "fixed", covered
    if scenario == "source_line_shift":
        after_files = {k: "\n\n"+v for k,v in initial.items()}
    if scenario == "path_renamed":
        after_files = {f"moved/{k}": v for k,v in initial.items()}
    left = saved(family, before_variant, "before", covered if before_variant == "fixed" else initial)
    right = saved(family, after_variant, "after", after_files)
    focal = left["findings"][0] if left["findings"] else right["findings"][0]
    if scenario == "retained_with_severity_change":
        current = right["findings"][0]["severity"]
        right["findings"][0]["severity"] = "medium" if current != "medium" else "high"
    if scenario == "irrelevant_warning":
        right["warnings"].append("Synthetic warning about an unrelated input file.")
    if scenario == "missing_relevant_inventory":
        right["analysis_manifest"]["source_hashes"].pop(focal["comparison"]["file"], None)
        right["routes"] = [r for r in right["routes"] if f"{r['method']} {r['path']}" != focal["route"]]
    if scenario == "missing_rule_coverage":
        right["rule_coverage"] = [r for r in right["rule_coverage"] if r["rule_id"] != focal["rule_id"]]
    if scenario == "incompatible_rule_digest":
        right["analysis_manifest"]["rules_sha256"] = "0" * 64
    if scenario == "duplicate_identity":
        left["findings"].append({**copy.deepcopy(focal), "id": focal["id"]+"-duplicate"})
    return left, right, focal

def location_key(f):
    file = f["comparison"]["file"]
    anchored = next((e for e in f["evidence"] if e["file"] == file and e["kind"] in
                     {"lookup", "mutation", "sink", "secret", "source"}), f["evidence"][0])
    return f["rule_id"], anchored["file"], anchored["line"]

def line_matching(left, right):
    prior, current = {}, {}
    for groups, scan in [(prior,left),(current,right)]:
        for f in scan["findings"]:
            groups.setdefault(location_key(f), []).append(f)
    rows = []
    for key in sorted(prior.keys() | current.keys()):
        a, b = prior.get(key, []), current.get(key, [])
        if len(a)>1 or len(b)>1:
            rows.append({"classification":"unknown","baseline_candidates":a,"candidate_candidates":b})
        elif a and b:
            value = "persistent" if studio.signature(a[0]) == studio.signature(b[0]) else "changed"
            rows.append({"classification":value, "baseline":a[0], "candidate":b[0]})
        elif a:
            rows.append({"classification":"no_longer_reported", "baseline":a[0]})
        else:
            rows.append({"classification":"introduced", "candidate":b[0]})
    return rows

def focal_outcome(rows, f, side):
    for row in rows:
        group = row.get(side+"_candidates", [])
        if row.get(side):
            group = [row[side]]
        if any(x["id"] == f["id"] for x in group):
            return row["classification"], row.get("reason")
    raise AssertionError("Missing focal finding from comparison output")

def evidence_controls():
    raw = json.loads(Path("backend/invaria/evaluation.json").read_text())
    counts = Counter()
    for case in raw["cases"]:
        files = inventory(FIXTURES / case["fixture"])[0] if "fixture" in case else case["files"]
        for f in analyze(files)["findings"]:
            counts["evidence_bundles"] += 1
            counts["untouched_accepted"] += verify(f, files)
            shifted = f.model_copy(deep=True)
            for e in shifted.evidence:
                e.line += 2
                e.end_line += 2
            moved = {k:"\n\n"+v for k,v in files.items()}
            counts["consistent_line_shift_accepted"] += verify(shifted, moved)
            counts["stale_line_after_shift_rejected"] += not verify(f, moved)
            for key, value in [("file","__missing__.js"),("end_line",999999),("snippet","unrelated text")]:
                corrupt = f.model_copy(deep=True)
                setattr(corrupt.evidence[0],key,value)
                counts[key+"_rejected"] += not verify(corrupt,files)
            # Substitute a self-consistent non-original line and hold the candidate conclusion fixed.
            alternate = f.model_copy(deep=True)
            e = alternate.evidence[0]
            alternate_files = {**files, "__control__.js": "// provenance control\n"}
            e.file = "__control__.js"
            e.line = e.end_line = 1
            e.snippet = redact("// provenance control")
            counts["alternate_self_consistent_accepted"] += verify(alternate, alternate_files)
    return counts

def summarize(rows, mode):
    result = Counter(total=len(rows))
    for row in rows:
        choice = row["modes"][mode]["decision"]
        expected = row["expected"]
        result["exact"] += choice == expected
        result["abstain"] += choice == "unknown"
        result["decided"] += choice != "unknown"
        result["correct_decisions"] += choice != "unknown" and choice == expected
        result["false_disappearances"] += choice == "no_longer_reported" and expected != choice
        result["avoidable_abstentions"] += choice == "unknown" and expected != "unknown"
        result["extra_rows"] += row["modes"][mode]["extra_rows"]
    return result

def main():
    spec = json.loads(MANIFEST.read_text(encoding="utf-8-sig"))
    rows, pairs = [], []
    modes = ("line", "identity_only", "full")
    for family in spec["families"]:
        for scenario, expected in spec["cases"]:
            left, right, focal = make_pair(family,scenario)
            pairs.append((left,right))
            side = "candidate" if scenario == "covered_introduction" else "baseline"
            first = line_matching(left,right)
            with patch.object(studio,"covered",return_value=True), patch.object(studio,"compatible",return_value=True):
                second = studio.compare_scans(left,right)["rows"]
            third = studio.compare_scans(left,right)["rows"]
            comparisons = {}
            for mode, output in zip(modes,(first,second,third)):
                decision, reason = focal_outcome(output,focal,side)
                comparisons[mode] = {"decision":decision,"reason":reason,
                                     "extra_rows":len(output)-1,
                                     "all_outcomes":dict(Counter(r["classification"] for r in output))}
            rows.append({"family":family,"scenario":scenario,"expected":expected,"modes":comparisons,
                         "source_inventory_before":left["commit"],"source_inventory_after":right["commit"]})
    for _ in range(3):
        for left,right in pairs:
            studio.compare_scans(left,right)
    times = []
    rng = random.Random(20261207)
    for _ in range(31):
        shuffled = pairs.copy()
        rng.shuffle(shuffled)
        start = perf_counter_ns()
        for left,right in shuffled:
            studio.compare_scans(left,right)
        times.append((perf_counter_ns()-start)/1_000_000)
    result = {
        "manifest_sha256":digest(MANIFEST.read_bytes()),
        "commit":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        "python":platform.python_version(),"os":platform.platform(),"packages":PACKAGES,
        "rules_sha256":RULES,
        "comparison": {mode:dict(summarize(rows,mode)) for mode in modes},
        "by_family": {f:{m:dict(summarize([r for r in rows if r["family"]==f],m)) for m in modes}
                      for f in spec["families"]},
        "cases":rows,"evidence":dict(evidence_controls()),"fixture_evaluation":evaluate(),
        "comparison_batch_ms":{"p50":statistics.median(times),"p95":sorted(times)[29],"samples":times}}
    (HERE/"study-results.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(result["comparison"]);print(result["evidence"]);print(result["comparison_batch_ms"]["p50"])
    for scenario,_ in spec["cases"]:
        result_rows = [r for r in rows if r["scenario"]==scenario]
        print(scenario,[r["modes"]["full"]["decision"] for r in result_rows])

if __name__ == "__main__":
    main()

