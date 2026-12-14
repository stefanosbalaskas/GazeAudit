# GazeAudit 0.3.0

This release adds spatial measurement-error sensitivity and measurement-quality assessment to GazeAudit. The package retains its Alpha development-status classifier; the stable version number does not certify universal validity.

## New capabilities

- Native measurement-quality assessment: vendor validation error, fixation precision, received loss, and expected loss when an explicit sampling schedule is available.
- Circular-AOI spatial sensitivity with explicit covariance, temporal dependence, shared calibration-block error, and matched-cell weighting.
- A separate Gaussian latent-model comparator; oracle simulation results do not establish an empirically available correction.
- Optional SciPy functionality through the `spatial` extra; unchanged original core dependencies.
- Portable source-manifest ordering, updated documentation, and a proposed dated Korthals reporting correction, retaining the original historical records.

## Qualification

The tagged source commit is `6c80b0048cf78f50bbc792ba74a8640e560e09ec`. Exact-main CI passed for Python 3.10–3.13 (1,770 tests passed and three optional skips per version), live interoperability (3/3), Ruff, distribution, documentation, plots, and Pages. Pre-tag and tag-bound release qualification passed; both distributions match the verified exact-main payload.

The hosted replay of 2,640 synthetic datasets reproduced 704 aggregate numeric values and 26,880 replicate rows. The native Korthals audit passed 60/60 reference comparisons across ten participants and twelve validation blocks. See [retained research evidence](https://github.com/stefanosbalaskas/GazeAudit/tree/v0.3.0/research/validation_20261214).

The native results use vendor validation summaries, reconstructed classified fixations, and received-sample denominators. They do not measure direct target-sample accuracy or expected-sample loss. Historical GazeBase detector failures and Pedrotti sampling fragility remain visible. New dependence scenarios are sensitivity assumptions, not estimated empirical error components.

## Assets and provenance

- `gazeaudit-0.3.0-py3-none-any.whl`: SHA-256 `3bdbf026c53b4cbf7ac1ec3c280001ef24d331c77956ec74d0bae26c51feb8b0`
- `gazeaudit-0.3.0.tar.gz`: SHA-256 `5e55fdfe1122f92ba9ceb13933dbccefc25b4cf260bf551bcf52c8dba8239c85`

[Tag-bound qualification](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49265123765).

GitHub Release, PyPI publication, and archival deposition are independently controlled actions. No PyPI publication or DOI is claimed by these release notes. The proposed correction, personal author verification, and disclosure remain separate from software qualification. No raw participant recordings or private review/manuscript material are redistributed.
