"""One-off public publication audit; verification branch only, never merge."""
import hashlib
import json
import os
import subprocess
import urllib.request
import venv

import pytest

PLAN = {
    "wheel": {
        "filename": "gazeaudit-0.3.0-py3-none-any.whl",
        "sha256": "3bdbf026c53b4cbf7ac1ec3c280001ef24d331c77956ec74d0bae26c51feb8b0",
        "size_bytes": 226730
    },
    "sdist": {
        "filename": "gazeaudit-0.3.0.tar.gz",
        "sha256": "5e55fdfe1122f92ba9ceb13933dbccefc25b4cf260bf551bcf52c8dba8239c85",
        "size_bytes": 972467
    }
}

@pytest.mark.skipif(
    os.environ.get("GITHUB_ACTIONS") != "true", reason="Hosted public audit only"
)
def test_public_pypi_release(tmp_path):
    url = "https://pypi.org/pypi/gazeaudit/0.3.0/json"
    with urllib.request.urlopen(url, timeout=60) as response:
        metadata = json.load(response)
    assert metadata["info"]["version"] == "0.3.0"
    assert metadata["info"]["name"].lower() == "gazeaudit"
    expected = {p["filename"]: p for p in PLAN.values()}
    assert set(x["filename"] for x in metadata["urls"]) == set(expected)
    for entry in metadata["urls"]:
        p = expected[entry["filename"]]
        assert entry["size"] == p["size_bytes"]
        assert entry["digests"]["sha256"] == p["sha256"]
        assert not entry["yanked"]
        assert entry["url"].startswith("https://files.pythonhosted.org/")
        with urllib.request.urlopen(entry["url"], timeout=60) as response:
            payload = response.read()
        assert len(payload) == p["size_bytes"]
        assert hashlib.sha256(payload).hexdigest() == p["sha256"]
    environment = tmp_path / "clean"
    venv.EnvBuilder(with_pip=True).create(environment)
    python = environment / "bin" / "python"
    env = {
        k: v for k, v in os.environ.items()
        if not k.startswith("PIP_") and k not in ("PYTHONPATH", "PYTHONHOME")
    }
    env["PIP_CONFIG_FILE"] = os.devnull
    subprocess.run(
        [str(python), "-I", "-m", "pip", "--isolated", "install", "--no-cache-dir",
         "--index-url", "https://pypi.org/simple", "gazeaudit==0.3.0"],
        cwd=tmp_path, env=env, check=True, timeout=180,
    )
    subprocess.run(
        [str(python), "-I", "-c",
         "import gazeaudit; from importlib.metadata import version; "
         "assert version('gazeaudit') == '0.3.0'; print('PUBLIC_PYPI_0_3_0_IMPORT_PASS')"],
        cwd=tmp_path, env=env, check=True, timeout=60,
    )
    subprocess.run(
        [str(python), "-I", "-m", "pip", "check"],
        cwd=tmp_path, env=env, check=True, timeout=60,
    )
