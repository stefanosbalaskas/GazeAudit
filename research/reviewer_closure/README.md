# Reviewer-requested follow-up (2026-12-14)

Exploratory post-outcome research, separate from the immutable v0.3.0 release and original validation records. The original reviewer comments 3, 14, 17, 20 and 21 motivate the new protocols. See `protocol.json` and `gazebase_protocol.json`.

## Verified evidence to date

Synthetic detector probe [run 49387942624](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49387942624), job 152003992162, used pEYES 0.2.2, pymovements 0.28.0 and GazeAudit 0.3.0. All 12 direct-backend versus adapter result signatures agree. Both external detectors failed on leading or trailing missing values and the specified short-finite-run fixture with `ValueError: array must not contain infs or NaNs`. Finite segmentation processed the leading/trailing cases in these controlled examples but omitted very short runs. This demonstrates a mechanism, not the historical empirical cause or a general repair. Aggregate archive SHA-256 and ZIP CRC independently verified.

## Verified Korthals native standard errors

Source lock passed, all 72 checks passed across 10 participants and 12 calibration blocks, 9,902 eligible reconstructed fixation runs. Participant-balanced nominal IID radial centroid SE = 0.006240151574899068 DVA (SD 0.0015120177696401067); horizontal and vertical SEs also archived. Independent coordinate-wise arithmetic matched the release's radial SEM to at most 1.734723475976807e-18 at block level. These are descriptive IID quantities, not serial-dependence-adjusted SEMs. Expected-sample loss remains unavailable. Aggregate files are in `evidence/korthals_native_sem/`.

## Empirical qualification

- Korthals native SEM and empirical specification space: run 49387278647.
- Pedrotti locked replay and spatial perturbations: run 49387278505.
- GazeBase original-stream and segmented exploratory diagnosis: run 49387942624, empirical job 152003992498.

At this snapshot empirical executions are not certified complete. No manuscript estimates have been replaced. Public artifacts must remain aggregate-only; no original participant data or detailed individual records are redistributed. The historical classifications are preserved. No new package release or publication claim is implied.
