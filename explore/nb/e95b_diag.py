"""Entry 95, post hoc diagnosis of the failed gate (not a certification).

For each C1 reserved point (seed 9501, same draws): max over a t grid of the residual
E = I - sin^2 - first and of |first|, at R = 1e-2 ... 1e-4; slope of max|E| against R, and
max|E| / (pi alpha R)^2. Precision probe: at R = 1e-4 the exact solver is repeated with t shifted by
1e-12 (a change far below any physical scale) to expose the floating-point floor.
Usage: python e95b_diag.py
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e95_gate import exact, first
from scipy.special import jv

rng = np.random.default_rng(9501)
ts = np.linspace(0.02, 0.98, 49)
print(
    " n   S     alpha | max|E| at R 1e-2, 3e-3, 1e-3, 3e-4, 1e-4 | slope (1e-2..3e-4) | max|E|/(pi alpha R)^2 | floor 1e-4"
)
for n in (0, 1, 2, 3, -1, -2):
    for _ in range(3):
        S = rng.uniform(0.3, 6.0)
        t0 = rng.uniform(0.05, 0.98)
        f = rng.uniform(0.0, 1.0)
        alpha = rng.uniform(0.2, 2.5) if n == 0 else min(rng.uniform(0.2, 2.5) / abs(jv(n, S)), 8.0)
        Rs = np.array([1e-2, 3e-3, 1e-3, 3e-4, 1e-4])
        Em, scaled = [], []
        for R in Rs:
            aac = np.round(alpha / R) + f
            E = []
            for t in ts:
                s2, d1 = first(alpha, aac, S, n, t)
                E.append(exact(alpha, aac, S, n, t) - s2 - d1)
            Em.append(np.max(np.abs(E)))
            scaled.append(Em[-1] / (np.pi * alpha * R) ** 2)
        aac = np.round(alpha / 1e-4) + f
        floor = abs(exact(alpha, aac, S, n, t0) - exact(alpha, aac, S, n, t0 + 1e-12))
        sl = np.polyfit(np.log(Rs[:4]), np.log(Em[:4]), 1)[0]
        print(
            f" {n:+d} {S:5.3f} {alpha:5.3f} | {np.array2string(np.array(Em), precision=1)} | {sl:.2f} | "
            f"{np.array2string(np.array(scaled), precision=2)} | {floor:.0e}",
            flush=True,
        )
