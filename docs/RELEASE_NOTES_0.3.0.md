# GazeAudit 0.3.0

GazeAudit 0.3.0 adds explicit spatial measurement-error sensitivity and native measurement-quality assessment to the existing inferential robustness package. The package remains classified as Alpha. This release does not certify universal validity or personal scientific review.

## New capabilities

- Native measurement-quality assessment, distinguishing vendor validation accuracy, fixation precision, received-sample loss and expected-sample loss.
- Circular-AOI spatial sensitivity with explicit covariance, temporal dependence, shared calibration-block error and matched-cell weighting.
- A separate Gaussian latent-model comparator; oracle performance is not evidence of an empirically available correction.
- Optional SciPy functionality through the `spatial` extra; unchanged original core dependencies.
- Portable source-manifest ordering, updated documentation, and a proposed dated Korthals reporting correction. Original historical records and source locks remain intact.

## Verified technical and scientific evidence

The exact tagged source commit is `6c80b0048cf78f50bbc792ba74a8640e560e09ec`. The [exact-main regression workflow](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49191752375) passed 1,770 tests on each of Python 3.10–3.13 (three optional skips; zero failures); separate live interoperability passed all three tests. Ruff, canonical distributions, Twine, documentation, plots and Pages deployment passed. [Pre-tag qualification](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49262817832) and [tag-bound qualification](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49265123765) produced identical wheel and source distribution bytes.

The [hosted scientific evidence](https://github.com/stefanosbalaskas/GazeAudit/tree/446e44e94203f6795699e38b7286764ddca91250/research/validation_20261214) includes 2,640 synthetic datasets, 704 aggregate numerical comparisons, 26,880 reproduced replicate rows and 60/60 native Korthals quality reference checks (10 participants; 12 blocks). The native results use vendor validation summaries, reconstructed classified fixations and received-sample denominators. They do not measure direct target-sample accuracy or expected-sample loss. Error-dependence scenarios are sensitivity assumptions, not empirically estimated components.

The original protocol-bound outcomes are retained: GazeBase incomplete, Korthals robust_negative, Pedrotti materially_fragile. The proposed Korthals correction is not a claim that the historical artifact was recovered or the author has personally approved the correction. No raw participant-level gaze records are redistributed.

## Distribution integrity

- `gazeaudit-0.3.0-py3-none-any.whl`: 226730 bytes; SHA-256 `3bdbf026c53b4cbf7ac1ec3c280001ef24d331c77956ec74d0bae26c51feb8b0`.
- `gazeaudit-0.3.0.tar.gz`: 972467 bytes; SHA-256 `5e55fdfe1122f92ba9ceb13933dbccefc25b4cf260bf551bcf52c8dba8239c85`.

The publication workflow rebuilds and checks both files against the tag-qualified manifest, then verifies the draft release assets before making the release public. PyPI and Zenodo remain separate publication operations. No DOI is asserted.
