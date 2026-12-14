"""Small synthetic example for the unpublished spatial development API."""
import numpy as np
import pandas as pd
from gazeaudit.measurement_quality import assess_quality
from gazeaudit.aoi_sensitivity_v2 import BlockError, paired_weights, linear_circle_sensitivity

samples = pd.DataFrame({
    'participant': ['p1'] * 6, 'block': ['b1'] * 6,
    'trial': ['control'] * 3 + ['comparison'] * 3,
    'condition': [0] * 3 + [1] * 3, 'cell': ['matched'] * 6,
    'tick': [0, 1, 2] * 2, 'x': [0.2, 0.4, 0.6, 0.9, 1.1, 1.3],
    'y': [0.0] * 6, 'is_fixation': [True] * 6,
})
samples['time'] = samples.tick * 20
quality = assess_quality(samples, unit='dva', max_gap=30)
print(quality.blocks[['participant', 'block', 'loss_received_pct', 'precision_status']].to_string(index=False))
samples['weight'] = paired_weights(samples, cell_columns=['cell'])
models = {('p1', 'b1'): BlockError((0.0, 0.0), np.eye(2) * 0.09, np.eye(2) * 0.01, 0.4)}
audit = linear_circle_sensitivity(samples, models, radius=1.0, unit='dva', draws=2000, seed=41)
print('Deterministic contrast:', audit.hard_effect)
print('Analytical expected contrast:', audit.analytic_effect)
print('Perturbation interval:', audit.interval)
print('Monte Carlo SE of mean:', audit.mcse_mean)
print(audit.interval_scope)
