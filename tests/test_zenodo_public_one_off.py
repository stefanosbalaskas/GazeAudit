"""Read-only archival audit; isolated verification branch, not for merge."""
import hashlib
import io
import json
import os
import sys
import urllib.request
import zipfile

import pytest


def read_url(url):
    request = urllib.request.Request(url, headers={"User-Agent": "GazeAudit release audit"})
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.read()


def inventory(payload):
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        assert archive.testzip() is None
        return {
            name.split("/", 1)[1]: hashlib.sha256(archive.read(name)).hexdigest()
            for name in archive.namelist()
            if "/" in name and not name.endswith("/")
        }


@pytest.mark.skipif(
    os.environ.get("GITHUB_ACTIONS") != "true" or sys.version_info[:2] != (3, 12),
    reason="Single hosted public archival audit",
)
def test_zenodo_public_records(capsys):
    for version, record_id in (("0.3.0", 25188124), ("0.2.0", 22883115)):
        record = json.loads(read_url(f"https://zenodo.org/api/records/{record_id}"))
        meta = record["metadata"]
        assert record["doi"] == f"10.5281/zenodo.{record_id}"
        assert meta["version"].lstrip("v") == version
        assert "gazeaudit" in meta["title"].lower()
        report = {
            "id": record_id,
            "doi": record["doi"],
            "conceptdoi": record.get("conceptdoi"),
            "conceptrecid": record.get("conceptrecid"),
            "title": meta["title"],
            "version": meta["version"],
            "creators": meta.get("creators"),
            "license": meta.get("license"),
            "resource_type": meta.get("resource_type"),
            "publication_date": meta.get("publication_date"),
            "related_identifiers": meta.get("related_identifiers"),
            "files": [],
        }
        with capsys.disabled():
            print("ZENODO_METADATA " + json.dumps(report, sort_keys=True), flush=True)
        reference = inventory(read_url(
            "https://codeload.github.com/stefanosbalaskas/GazeAudit/zip/refs/tags/v"
            + version
        ))
        for item in record.get("files", []):
            key = item["key"]
            if not key.endswith(".zip"):
                continue
            payload = read_url(item["links"]["self"])
            algorithm, expected = item["checksum"].split(":", 1)
            assert hashlib.new(algorithm, payload).hexdigest() == expected
            assert len(payload) == item["size"]
            actual = inventory(payload)
            report["files"].append({
                "key": key,
                "size": len(payload),
                "checksum": item["checksum"],
                "sha256": hashlib.sha256(payload).hexdigest(),
                "member_count": len(actual),
                "github_tag_file_inventory_match": actual == reference,
                "missing": sorted(set(reference) - set(actual))[:15],
                "extra": sorted(set(actual) - set(reference))[:15],
                "different": sorted(
                    k for k in actual.keys() & reference.keys() if actual[k] != reference[k]
                )[:15],
            })
        with capsys.disabled():
            print("ZENODO_AUDIT " + json.dumps(report, sort_keys=True), flush=True)
        assert report["files"]
        assert all(x["github_tag_file_inventory_match"] for x in report["files"])
