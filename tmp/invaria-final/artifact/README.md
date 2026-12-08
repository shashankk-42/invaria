# Revision comparison study reproduction package

This package accompanies the named author manuscript. It includes the frozen controlled case manifest, exact case outcomes, the original timing samples, and scripts. It contains project identification and is intended for the authors. The separate conference PDF omits that identification.

## Reproduction

1. Check out Invaria at commit 7ddce1c2900946e75e3ca12347e4a537d5250ec1 from https://github.com/shashankk-42/invaria.
2. Use Python 3.11.9 and create an isolated environment. From the checkout root install the included lock file with `python -m pip install -r /path/to/artifact/requirements.lock`, then install the checked-out package with `python -m pip install --no-deps -e .`.
3. From the repository root, run `python /path/to/artifact/comparisons.py` and `python /path/to/artifact/parser-timing.py`. Each writes its generated result beside the script. Run them on a copy of this archive to keep the archived measurements available for comparison. The `archive` directory contains the measurements used in the manuscript.
4. Run `python /path/to/artifact/summarize.py` to print the primary table and write the case-level CSV. It reads the newly generated results when present and the archived results otherwise. The fixed scenario decisions should agree across repeated runs. Compare local timing with the archived values only after accounting for platform and system load.

No repository under review is executed. The scripts read the checkout's bundled fixture inventory and construct saved report records. The line-mode anchor selects affected-operation evidence in the finding's comparison file when available, with the first evidence item as fallback. The two semantic configurations share the grouped matching and decision signature. The identity-only configuration disables analyzer compatibility and relevant coverage checks in the harness.

## Annotation and counting

The project-authored scenario labels are specified by the controlled transformation. They are not independent annotations of historical repository pairs. Every case has one focal alert. For introduction, the focal alert is taken from the subsequent report. For all other cases the focal alert is taken from the baseline. An exact unknown counts as agreement when the specified label is unknown. Additional output rows are tabulated separately. The full comparator's four avoidable abstentions are the persistent cases with a warning unrelated to the anchor.

The parser timing study used a Windows 11 host (build 26300) with an Intel Core i7-13650HX and Python 3.11.9. Each direct-versus-worker condition has 21 timed runs after three warm-ups. The comparison study includes 31 shuffled batches after three warm-ups. Empirical p95 selects the ceiling of 0.95 times the sample count. Code retrieval, advisory inference, database persistence, browser interaction and external scanner comparison are outside both timings.

## Files

- `study-manifest.json` defines scenario labels and fixture families.
- `comparisons.py` measures focal decisions and excerpt-verification controls.
- `parser-timing.py` reproduces the parser measurements.
- `summarize.py` generates the focal comparison table and case-level digest.
- `archive/` contains the frozen JSON and CSV outputs quoted in the paper.
- `requirements.lock` contains the Windows dependency lock from the source revision.

