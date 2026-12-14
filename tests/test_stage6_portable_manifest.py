"""Guard the Linux-frozen source order independently of native Path ordering."""

from pathlib import Path

from gazeaudit.korthals_source import build_korthals_source_manifest
from gazeaudit.korthals_v2 import build_korthals_source_manifest_v2


def test_manifest_order_is_case_sensitive_posix_on_casefolded_path_platform(tmp_path, monkeypatch):
    root = tmp_path / "data"
    raw = root / "raw" / "train" / "p1"
    clean = root / "clean" / "train" / "p1"
    raw.mkdir(parents=True)
    clean.mkdir(parents=True)
    for folder, name in [(raw, "p1.asc"), (raw, "p1.EDF"), (clean, "p1_gaze.csv")]:
        (folder / name).write_bytes(name.encode())
    baseline = build_korthals_source_manifest(root)
    baseline_v2 = build_korthals_source_manifest_v2(root)
    # Emulate case-insensitive Path comparison even on a POSIX host.
    monkeypatch.setattr(
        Path, "__lt__", lambda self, other: str(self).casefold() < str(other).casefold()
    )
    assert build_korthals_source_manifest(root) == baseline
    assert build_korthals_source_manifest_v2(root) == baseline_v2
    assert [r["path"] for r in baseline["files"]] == [
        "raw/train/p1/p1.EDF",
        "raw/train/p1/p1.asc",
        "clean/train/p1/p1_gaze.csv",
    ]
    (raw / "p1.asc").write_bytes(b"changed source")
    assert (
        build_korthals_source_manifest(root)["source_manifest_fingerprint"]
        != baseline["source_manifest_fingerprint"]
    )
