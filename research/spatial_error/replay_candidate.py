"""Replay the frozen synthetic scripts with the installed GazeAudit candidate."""
import hashlib
import json
import runpy
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from gazeaudit import spatial_error

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    "benchmark.py": "da32134c3325b5621db97a82078693439a0fdfded0f6e7cf9fa975f82eecf40d",
    "stress_test.py": "4d7f2d2159082411db2328e9e4aa07b71475d7c017379dd3c9851c7533d245d3",
    "protocol.json": "ed6f798aa5a635008a73a3054f293b1696bd1f76de718dd550229a5575cc4120",
    "extension_protocol.json": "cd27f6c950ddc0c9aff6b0fcc4e9562b9fd6c3c3fcc768355316c4e6d12a4c97",
    "requirements.txt": "d1e817948151834b56e6851d7639177460a7980937a81363bef2731fc96dc50f",
}
for path, digest in EXPECTED.items():
    assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path
# Preserve original scripts, but explicitly replay against the qualified module.
sys.modules["spatial_error"] = spatial_error
for path in ("benchmark.py", "stress_test.py"):
    runpy.run_path(str(ROOT / path), run_name="__main__")
checks = []
for name, count in (
    ("point_results.csv", 56),
    ("interval_results.csv", 32),
    ("stress_point_results.csv", 18),
    ("stress_interval_results.csv", 6),
):
    keys = ["scenario", "method", "n"]
    expected = pd.read_csv(ROOT / ("reference_" + name)).set_index(keys).sort_index()
    actual = pd.read_csv(ROOT / name).set_index(keys).sort_index()
    assert len(expected) == len(actual) == count
    assert expected.index.is_unique and actual.index.is_unique
    assert actual.index.equals(expected.index)
    assert list(actual.columns) == list(expected.columns)
    delta = np.abs(actual.to_numpy(float) - expected.to_numpy(float))
    # Source display round-trips may change final decimal digits. The scientific
    # summaries must match at much tighter than manuscript reporting precision.
    passed = bool(np.isfinite(delta).all() and (delta <= 1e-10).all())
    checks.append({"table": name, "rows": count, "values": int(delta.size),
                   "max_absolute_difference": float(delta.max()), "passed": passed})
report = {"status": "PASS" if all(c["passed"] for c in checks) else "FAIL",
          "synthetic_datasets": 2640, "table_checks": checks}
(ROOT / "replay_verification.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
if report["status"] != "PASS":
    raise SystemExit(1)
