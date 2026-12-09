"""Entry 94, post hoc: range of the first-order coefficient over the fractional part of n alpha_ac.

c(f) = (1/2) max_x |sum_{p != -n} J_p(S) sin((p+n) x) / (p+n) - sin(n x - 2 pi f) / n|,
f = frac(n alpha_ac), x = q t. This is the predicted max_t |I - sin^2| / R when sin(2 theta)
reaches +-1 inside the transit (alpha_n >= 1/4) and the acoustic period is short against the
formation clock. Not part of the pre-registered rule.
Usage: python e94b_envelope.py
"""

import numpy as np
from scipy.special import jv

x = np.linspace(0, 2 * np.pi, 4001)
fs = np.linspace(0, 1, 201)
for n in (1, 2):
    for S in (0.5, 1.0, 1.5, 3.0):
        ps = [p for p in range(-60, 61) if p != -n]
        base = sum(jv(p, S) * np.sin((p + n) * x) / (p + n) for p in ps)
        c = np.array([0.5 * np.max(np.abs(base - np.sin(n * x - 2 * np.pi * f) / n)) for f in fs])
        bound = 0.5 * (sum(abs(jv(p, S)) / abs(p + n) for p in ps) + 1 / n)
        print(
            f"n {n} S {S}: c(f=0) {c[0]:.3f}  min {c.min():.3f}  median {np.median(c):.3f}  "
            f"max {c.max():.3f} at f {fs[c.argmax()]:.3f}  (triangle bound {bound:.3f})"
        )
