# Surrogate pilot: U-Net vs current Instant estimate
Held-out: 114 terrain windows from areas the network never trained on (356 used for training, 200 epochs).
Truth = LISFLOOD-FP GPU run (roughness 0.02-0.15 and infiltration 0-20 mm/h vary per sample, no buildings; Instant ignores both). Wet = depth > 0.05 m. Mean / median over held-out windows.

| metric | U-Net surrogate | Instant (HAND + ponding) |
|---|---|---|
| CSI (higher better) | 0.461 / 0.450 | 0.334 / 0.349 |
| POD (hit rate) | 0.711 / 0.742 | 0.691 / 0.729 |
| FAR (false alarms) | 0.463 / 0.442 | 0.563 / 0.572 |
| flooded-area ratio (1 = exact) | 1.44 / 1.34 | 3.14 / 1.85 |
| depth MAE where either is wet (m) | 0.342 / 0.074 | 1.743 / 1.257 |

CSI gain (surrogate minus Instant), mean +0.127, 95% bootstrap interval [+0.102, +0.153]; surrogate better on 85% of windows.
