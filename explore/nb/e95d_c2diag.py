"""Entry 95, post hoc (not a certification): absolute residual of C2 at the Bessel zero vs R.

Same fresh points as gate 2 C2 (seed 9602). Prints max_t |I - C2| and max_t C2 at R = 1e-2 ... 3e-4,
the slope of the residual, and residual / R^3.
Usage: python e95d_c2diag.py
"""

import sys
from pathlib import Path

import numpy as np
from scipy.special import jn_zeros

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e95_gate import c2_pred, exact

TS = np.linspace(0.02, 0.98, 49)
RS = np.array([1e-2, 5e-3, 3e-3, 2e-3, 1e-3, 5e-4, 3e-4])
rng = np.random.default_rng(9602)
for n in (1, 2, 3):
    j = jn_zeros(n, 1)[0]
    for alpha in (1.3, 2.6):
        f = rng.uniform(0, 1)
        res, mx = [], []
        for R in RS:
            aac = np.round(alpha / R) + f
            Ie = np.array([exact(alpha, aac, j, n, t) for t in TS])
            Ip = np.array([c2_pred(alpha, aac, j, n, t) for t in TS])
            res.append(np.max(np.abs(Ie - Ip)))
            mx.append(np.max(Ip))
        res, mx = np.array(res), np.array(mx)
        sl = np.polyfit(np.log(RS), np.log(res), 1)[0]
        print(
            f"n {n} alpha {alpha}: res {np.array2string(res, precision=1)} slope {sl:.2f} | "
            f"res/R^3 {np.array2string(res / RS**3, precision=2)} | C2/R^2 {np.array2string(mx / RS**2, precision=2)}",
            flush=True,
        )
