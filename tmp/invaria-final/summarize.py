from pathlib import Path
import csv
import json

root = Path(__file__).resolve().parent
local = root / "study-results.json"
r = json.loads((local if local.exists() else root / "archive/study-results.json").read_text())
modes = ("line","identity_only","full")
with (root/"focal-cases.csv").open("w",encoding="utf-8",newline="") as file:
    out=csv.writer(file)
    out.writerow(("family","scenario","expected",*modes))
    for case in r["cases"]:
        out.writerow((case["family"],case["scenario"],case["expected"],
                      *(case["modes"][mode]["decision"] for mode in modes)))
columns = ("exact","decided","correct_decisions","abstain","false_disappearances","extra_rows")
print("mode", *columns, sep=" | ")
for mode in modes:
    print(mode, *(r["comparison"][mode][c] for c in columns),sep=" | ")

