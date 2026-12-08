from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
import csv
import io

here = Path(__file__).resolve().parent
base = Path("output/invaria-publication/final")
study = json.loads((here/"study-results.json").read_text())
parser = json.loads((here.parent/"invaria-publication/benchmark.json").read_text())
measurements = {k:study[k] for k in ("comparison","by_family","evidence","comparison_batch_ms")}
measurements["parser_scaling_ms"] = parser["scaling"]
measurements["case_design"] = "44 controlled pairs from 11 scenarios crossed with 4 bundled fixture families. No independent annotations."
src = here/"artifact/archive/focal-cases.csv"
assert len(list(csv.DictReader(io.StringIO(src.read_text(encoding="utf-8")))))==44
with ZipFile(base/"Anonymous_Metrics_Supplement.zip","w",ZIP_DEFLATED) as z:
    z.write(src,"focal-cases.csv")
    z.writestr("measurements.json",json.dumps(measurements,indent=2))
    z.writestr("README.txt","The CSV records one prespecified outcome and three comparator decisions per controlled pair. The JSON records aggregate counts, extra rows by mode, excerpt-verification checks and raw component timing samples. This supplement enables audit of the reported numbers. It excludes identifiable repository details and the executable engine. The 44 cases are project-authored controls, not independently annotated repository histories.\n")
for name in ("Invaria_Reproduction_Package.zip","Anonymous_Metrics_Supplement.zip"):
    with ZipFile(base/name) as z:
        assert z.testzip() is None
        print(name,*z.namelist(),sep="\n")

