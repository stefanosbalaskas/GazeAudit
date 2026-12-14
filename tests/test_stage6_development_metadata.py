from importlib.metadata import requires, version

from packaging.requirements import Requirement

import gazeaudit


def test_development_version_matches_installed_metadata():
    assert gazeaudit.__version__ == version("gazeaudit") == "0.3.0.dev1"


def test_spatial_dependency_is_explicit_and_core_unchanged():
    reqs = [Requirement(r) for r in requires("gazeaudit")]
    assert {str(r) for r in reqs if r.marker is None} == {
        "numpy>=1.24",
        "packaging>=23",
        "pandas>=2.0",
    }
    scipy = [r for r in reqs if r.name == "scipy"]
    for name in ["spatial", "test", "dev"]:
        assert any(
            str(r.specifier) == ">=1.10"
            and r.marker is not None
            and r.marker.evaluate({"extra": name})
            for r in scipy
        )
