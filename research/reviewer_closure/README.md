# Reviewer-requested follow-up: completed computational evidence

This research archive is separate from the certified GazeAudit v0.3.0 release. The original frozen scientific records remain unchanged. The earlier intermediate status is preserved in the preceding commit. The five targeted computational investigations completed; author approval and interpretation boundaries remain.

| Request | Verified result |
|---|---|
| Native quality | 10 participants, 12 blocks, 9,902 eligible fixation runs; 72/72 checks; descriptive IID SEM |
| Empirical specification space | 13/250 candidate combinations admissible in declared one-factor-at-a-time analysis, all negative; four reference estimates reproduced |
| Spatial perturbation | 36 participants, 1,728 trials; 160 exploratory replicates with hypothetical pixel errors |
| Missingness replay | 160 frozen estimates; none of 80 index-paired differences equal within 1e-10 |
| Detector diagnostics | NH pooled and REMoDNaV segmented variants each achieve 322/322 paired coverage; NH reference deviation 27.34%, above historical 20% criterion |

## Evidence and preservation

`evidence/status.json` is the final computational status. `evidence/status_intermediate.json` retains the earlier snapshot. The [release](https://github.com/stefanosbalaskas/GazeAudit/releases/tag/v0.3.0) is unchanged. The six independently checksum-verified workflow archives are identified in `retention_inventory.json`; exact bytes are retained in the author-held evidence package. Workflow artifacts may expire; the inventory does not pretend otherwise. No unpublished manuscript, new individual-level observations, or raw recordings are uploaded here. Additional redistribution requires confirmation of source terms.

Execution commits:
- [Native SEM and specification space, Pedrotti](https://github.com/stefanosbalaskas/GazeAudit/tree/d8b2e585f9a9c589ab1c9379953511a964ee9d04/research/reviewer_closure)
- [Detector diagnostics](https://github.com/stefanosbalaskas/GazeAudit/tree/750e191069abd5a16d5a6016e781d8f6eedd50b3/research/reviewer_closure)
- [NH pooled threshold](https://github.com/stefanosbalaskas/GazeAudit/tree/925b7cd9121cdced62a573c508325671313322e5/research/reviewer_closure)

These post-outcome alternatives do not restore the historical GazeBase classification or establish event-label validity. No new release or claim of editorial acceptance.
