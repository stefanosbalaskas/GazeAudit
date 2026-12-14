# GazeAudit 0.3.0 — release-preparation notes

**Unpublished stable-version candidate.** The latest verified public release remains 0.2.0. These notes describe planned release contents, not a completed publication. The Python classifier remains Alpha; a stable version number does not certify universal validity.

## New capabilities

- Native measurement-quality assessment, distinguishing vendor validation accuracy, fixation precision, received loss and expected loss.
- Circular-AOI spatial sensitivity with explicit covariance, temporal dependence, shared calibration-block error and matched-cell weighting.
- A separate Gaussian latent-model comparator; its oracle simulation performance is not evidence of an empirically available correction.
- Optional SciPy functionality through the `spatial` extra; unchanged original core dependencies.
- Portable source-manifest ordering, updated documentation, and a proposed dated Korthals reporting correction. The historical JSON and source locks are preserved.

## Prior development evidence

The merged 0.3.0.dev1 candidate passed the four-version regression matrix (1,770 tests per version; three optional skips), separate live interoperability (3/3), Ruff, metadata, canonical distributions, docs and plot checks. Its 2,640 synthetic datasets were reproduced remotely; 704 aggregate values and 26,880 replicate rows matched the archived results within numerical precision. The native Korthals quality audit passed 60/60 reference comparisons across ten participants and twelve blocks. These results and scripts are retained in [research evidence](../research/validation_20261214/README.md).

The native results use vendor validation summaries, reconstructed classified fixations and received-sample denominators. They do not measure direct target-sample accuracy or expected-sample loss. The historical detector failures and sampling fragility remain visible. The new error dependence scenarios are sensitivity assumptions, not estimated empirical error components.

## Publication requirements

1. Pass all PR and exact-main CI on the stable-version candidate.
2. Run the existing manual pre-tag release-candidate workflow with expected_version 0.3.0.
3. Review the exact artifact digests and source; create v0.3.0 only on the approved certified main commit, then pass the tag-bound qualification.
4. Create version-bound publication and external-publication manifests using the actual verified payload, not guessed digests.
5. Run the existing manual GitHub Release and PyPI Trusted Publishing workflows with exact version/tag. Retain their gates and verify public artifacts against the qualified payload.
6. Deposit the authorized software sdist in Zenodo as a new version of the existing software record, subject to source terms and owner verification. Do not assign a DOI before successful deposition.
7. Update the public documentation and citation links only after actual publication verification.

Author review, correction approval and disclosure remain distinct from computational validation. Do not redistribute raw participant recordings or private review/manuscript material.
