# Reviewer-requested follow-up (2026-12-14)

Exploratory post-outcome research, separate from the immutable v0.3.0 release and original validation records. The original reviewer comments 3, 14, 17, 20 and 21 motivate the new protocols. See `protocol.json` and `gazebase_protocol.json`.

## Verified evidence to date

Synthetic detector probe [run 49387942624](https://github.com/stefanosbalaskas/GazeAudit/actions/runs/49387942624), job 152003992162, used pEYES 0.2.2, pymovements 0.28.0 and GazeAudit 0.3.0. All 12 direct-backend versus adapter result signatures agree. Both external detectors failed on leading or trailing missing values and the specified short-finite-run fixture with `ValueError: array must not contain infs or NaNs`. Finite segmentation processed the leading/trailing cases in these controlled examples but omitted very short runs. This demonstrates a mechanism, not the historical empirical cause or a general repair. Aggregate archive SHA-256 and ZIP CRC independently verified.

## Empirical qualification

- Korthals native SEM and empirical specification space: run 49387278647.
- Pedrotti locked replay and spatial perturbations: run 49387278505.
- GazeBase original-stream and segmented exploratory diagnosis: run 49387942624, empirical job 152003992498.

At this snapshot empirical executions are not certified complete. No manuscript estimates have been replaced. Public artifacts must remain aggregate-only; no original participant data or detailed individual records are redistributed. The historical classifications are preserved. No new package release or publication claim is implied.
