# Spatial AOI sensitivity and measurement quality (development candidate)

**Unpublished API, 0.3.0 stable-version candidate.** This is an additive interface, not a new official release. Install from the verified candidate source with its `spatial` extra for SciPy-dependent functionality. Published 0.2.0 does not contain these new APIs. The original APIs and scientific protocols remain available.

## Data contract and workflow

1. Import gaze samples with a documented parser, retaining raw data and sample validity. The historical package includes canonical pandas `GazeStudy`, a BIDS eye-tracking reader and a pymovements adapter; pEYES supplies external event detectors. This candidate does not directly parse every Tobii, EyeLink, Gazepoint or SMI native file format. Vendor files must be converted explicitly, preserving the recording identity, coordinate units and timebase. For binocular data, declare the eye-selection or combination policy.
2. Assess native quality before filtering or downsampling. Use `gazeaudit.measurement_quality.assess_quality` with participant, block, trial, time, x, y and optional validity/fixation labels. Independent stationary validation targets are passed separately. A scheduled count must be provided explicitly to compute expected-sample loss; missing rows cannot be inferred merely from the number of received samples. Missing quality information is reported as unavailable. Fixation-level SEM is an IID descriptive measure only.
3. Declare the estimand and AOI geometry. The new engine uses circular AOIs centered at (0,0), requiring gaze coordinates relative to the AOI center. Express all positions, radius, bias and covariance in compatible Cartesian units. Build matched-cell weights with `paired_weights`, or explicitly supply justified fixed linear weights. Finite-only weights define a conditional-on-observed-samples estimand; they do not recover unobserved gaze.
4. Evaluate deterministic assignment and a declared error-assumption sensitivity space using `linear_circle_sensitivity`. Positive/negative probability and interval refer to the perturbation model conditional on the observed data. They are neither posterior probabilities nor confidence intervals over participants. `gaussian_condition` is a separate Gaussian latent-model comparator that requires a specified latent distribution and independent measurement error; it is not automatically identified by vendor error summaries.

## Admissibility and invalid combinations

| Declaration | Admissibility |
|---|---|
| Finite observations, unique integer scheduled ticks, exact block-model keys | Valid |
| Unequal finite samples per trial, paired cells containing one trial per condition | Valid with explicit matched-cell weighting |
| Missing block model, duplicate tick or incomplete cell | Rejected rather than silently dropping a specification |
| Trial spanning calibration blocks | Rejected; segment the trial with an explicitly justified estimand before analysis |
| Positive-definite within-trial covariance and positive-semidefinite shared covariance, absolute AR coefficient less than one | Valid |
| Negative covariance eigenvalue or nonstationary AR coefficient | Rejected |
| Independent validation data absent | Accuracy unavailable; no invented estimate |
| No expected schedule | Received loss only; expected loss unavailable |
| Non-circular AOI, nonlinear endpoint, population inference or unknown latent distribution | Not supported by this linear circular-AOI engine; do not treat as an interchangeable specification |

Use a documented, finite specification table with the radius, bias, covariance, autocorrelation, shared variance, estimand, and valid/invalid status. A failed specification remains in the table with its reason; it must not be deleted to manufacture stability. Do not equate spatial perturbation, temporal downsampling, and missingness: they manipulate different features of the data and may change different aspects of the estimand.

## Example

See `examples/spatial_sensitivity_development.py`. Its data are synthetic, not a new empirical validation study. The example runs the native quality interface, builds equal-participant paired weights, evaluates a declared isotropic model with within-trial and shared error, and prints the deterministic contrast, analytical expected contrast, perturbation interval and MC standard error. These are separate quantities.

## Historical correction and evidence boundary

The proposed Korthals correction is in `KORTHALS_REPORTING_CORRECTION_20261214.md`. The archived scientific result JSON remains byte-identical. The portable manifest fix preserves the historical POSIX lexical record ordering, and does not change any raw file, endpoint, exclusion or protocol. The new shared-error scenarios are illustrative assumptions, not empirically estimated block variance. The development implementation passed canonical build, cross-version CI, native-quality and synthetic replay checks. The versioned stable candidate requires its own CI and publication qualification. See [hosted evidence](../research/validation_20261214/README.md).
