# Development evidence — 14 December 2026

This directory records the completed hosted validation of the **unreleased** GazeAudit 0.3.0.dev1 candidate. The original software package and frozen records are not overwritten. Author review, proposed correction approval and release approval remain outstanding.

- Qualified implementation: [1af198f](https://github.com/stefanosbalaskas/GazeAudit/commit/1af198fdf3d20ca3ea150b98925f9ac09571212d). [Official cross-version CI](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49186116582): Python 3.10–3.13, each 1,770 tests passed, 3 skipped, 0 failed. [Live interoperability](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49186116593) independently passed 3 tests. [Canonical distribution build](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49186116491) passed, including Twine verification.
- [Synthetic replay](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49186851727) at commit 1bece9053bcc828a616a63d8fecf633aa21f8574: 2,640 synthetic datasets, 112 aggregate rows, 704 values matched (maximum absolute difference 1.11e-16). Independent comparison of the returned artifact against the archived replicate tables found exact numerical agreement across 26,880 rows. Scripts, protocols and reference tables are in research/spatial_error/.
- [Native Korthals validation](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49186284033) at commit e08d76dc6148994d86b08a239cbca60660e90699: source lock verified, 10 participants, 12 blocks, 60/60 reference comparisons passed and no participant or quality processing errors. Scripts and reference summary inputs are in cloud_validation/. The outputs describe published validation-block trial ranges, not exclusively the 914 AOI trials. Accuracy is vendor-reported validation error; fixation classifications were reconstructed, not ground truth. Loss uses received samples; expected-sample loss is unavailable.
- Artifact output files below are byte-preserving copies. The original run workflows remain available at the immutable execution commits; they are not registered as extra active workflows on this branch. Downloading source data requires the source repository and its terms. No original participant-level gaze records are redistributed here.

## Artifact provenance

| Artifact | ID | SHA-256 |
| --- | --- | --- |
| Synthetic replay ZIP | 16706636979 | 048f10bd8f4b19d4ba0763fe412c1774291072d30f83ccb994bc41b2b21dd898 |
| Native quality aggregate ZIP | 16706691824 | e4af1897099b6787b7759c892bbc29e55e31b6f47465c9eddf6178b28b632ab8 |
| Native summary.json | — | 8c8da5d6a0219693e31b214d2099c7161b42e739731e6ea84d80755642e697b7 |
| Native quality_descriptives.csv | — | 058d2453939252f6912014a89b5155a6e213773d8c6d603121897d133f283282 |
| Synthetic replay_verification.json | — | 973110ccc8e272ef612f8c16e3db433bd79a1a4fff5ee89164e0619d135cf0cc |

These records establish computational reproducibility within the declared protocols, not universal scientific validity, personal author verification or an official release.
