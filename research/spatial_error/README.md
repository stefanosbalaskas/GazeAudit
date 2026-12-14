# Spatial-error synthetic reproducibility evidence

This development branch contains the two frozen scripts and protocols used for the 1,920 primary and 720 exploratory synthetic datasets. Their original SHA-256 values are enforced in the replay harness. All data generated here are synthetic; no empirical gaze recordings or personal data are included.

The four reference CSVs preserve the numerical values of the earlier executed aggregate tables (read from the archived result tables and normalized to CSV; not claims of original file-byte identity). The runner substitutes the qualified installed GazeAudit spatial_error module for the standalone historical implementation without altering the two frozen scripts. It checks every numeric result in the 112 aggregate rows at absolute tolerance 1e-10. The oracle uses the latent distribution's known parameters and is not an empirically available correction method. Coverage is for the realized finite-sample latent contrast, not population confidence-interval coverage. The primary benchmark is developmental, not preregistered; the stress tests are exploratory.

The frozen numerical stack is Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0 and pandas 2.2.3, with single-threaded BLAS. The initial local benchmark was executed on Linux. A replay result is evidence only when the workflow runs and the gate passes.

This is public development evidence, not a released package, an endorsed manuscript, or authorization to redistribute the original empirical source recordings.
