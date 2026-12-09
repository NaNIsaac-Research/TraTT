"""Entry 95, gate 2 (rule in the notebook, fixed before this run): trace-norm digits on fresh points.

Reserved points: seed 9601 (C1) and 9602 (C2), never used before.
C1: d = -log10(max_t |E| / max_t |first|), E = I - sin^2(Theta_n) - first, at R = 1e-2, 1e-3, 1e-4;
    pass if d rises >= 0.8/decade, slope of max_t |E| over R = 1e-2..3e-4 in [1.8, 2.2], and
    max_t |E| / (pi alpha R)^2 <= 0.2 at every R; floating-point floor < 0.1 max_t |E| at R = 1e-4.
Controls (a) coefficient x1.05, (b) tail dropped (n != 0), (c) n = 0 unfilled layer ignored: each must
fail the same gate at every point where it applies.
C2: Bessel zeros, d2 = -log10(max_t |I - C2| / max_t C2) at R = 1e-2, 3e-3, 1e-3, rise >= 0.8/decade.
Usage: python e95c_gate2.py [c1] [c2]
"""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.special import jn_zeros, jv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from e95_gate import c2_pred, exact, first

TS = np.linspace(0.02, 0.98, 49)
RS = np.array([1e-2, 3e-3, 1e-3, 3e-4, 1e-4])


def judge(Em, Fm, alpha):
    """Gate on max_t |E| (Em) and max_t |first| (Fm) over RS."""
    d = -np.log10(Em / Fm)
    rise = (d[4] - d[0]) / 2
    slope = np.polyfit(np.log(RS[:4]), np.log(Em[:4]), 1)[0]
    bound = np.max(Em / (np.pi * alpha * RS) ** 2)
    return rise >= 0.8 and 1.8 <= slope <= 2.2 and bound <= 0.2, d, rise, slope, bound


def c1():
    rng = np.random.default_rng(9601)
    all_ok, ctl_fail = True, {"a": True, "b": True, "c": True}
    rows = []
    print(
        "== gate 2, C1: d at R 1e-2, 3e-3, 1e-3, 3e-4, 1e-4 | rise/dec | slope | max E/(pi a R)^2 | floor =="
    )
    for n in (0, 1, 2, 3, -1, -2):
        for _ in range(3):
            S = rng.uniform(0.3, 6.0)
            f = rng.uniform(0.0, 1.0)
            alpha = (
                rng.uniform(0.2, 2.5) if n == 0 else min(rng.uniform(0.2, 2.5) / abs(jv(n, S)), 8.0)
            )
            Em, Fm = [], []
            Ec = {"a": [], "b": [], "c": []}
            for R in RS:
                aac = np.round(alpha / R) + f
                e, fo, ec = [], [], {"a": [], "b": [], "c": []}
                for t in TS:
                    Ie = exact(alpha, aac, S, n, t)
                    s2, d1 = first(alpha, aac, S, n, t)
                    e.append(Ie - s2 - d1)
                    fo.append(d1)
                    ec["a"].append(Ie - s2 - 1.05 * d1)
                    if n != 0:
                        ec["b"].append(Ie - s2 - first(alpha, aac, S, n, t, tail=False)[1])
                    else:
                        s2c, dc = first(alpha, aac, S, n, t, ignore_unfilled=True)
                        ec["c"].append(Ie - s2c - dc)
                Em.append(np.max(np.abs(e)))
                Fm.append(np.max(np.abs(fo)))
                for k, v in ec.items():
                    if v:
                        Ec[k].append(np.max(np.abs(v)))
            Em, Fm = np.array(Em), np.array(Fm)
            ok, d, rise, slope, bound = judge(Em, Fm, alpha)
            aac = np.round(alpha / 1e-4) + f
            floor = max(
                abs(exact(alpha, aac, S, n, t) - exact(alpha, aac, S, n, t + 1e-12))
                for t in TS[::8]
            )
            ok = ok and floor < 0.1 * Em[4]
            all_ok &= ok
            ctl = []
            for k, v in Ec.items():
                if v:
                    c_ok = judge(np.array(v), Fm, alpha)[0]
                    ctl_fail[k] &= not c_ok
                    ctl.append(f"{k} {'passes(!)' if c_ok else 'fails'}")
            rows.append(
                {
                    "n": n,
                    "S": S,
                    "alpha": alpha,
                    "f": f,
                    "d": d.tolist(),
                    "slope": slope,
                    "bound": bound,
                    "floor": floor,
                    "ok": bool(ok),
                }
            )
            print(
                f"  n {n:+d} S {S:.3f} alpha {alpha:.3f} f {f:.3f}: d {np.array2string(d, precision=2)} | "
                f"{rise:.2f} | {slope:.2f} | {bound:.3f} | {floor:.0e} | {'ok' if ok else 'MISS'} | "
                + ", ".join(ctl),
                flush=True,
            )
    print(f"C1 gate 2 {'PASS' if all_ok else 'FAIL'};  controls fail at every point: {ctl_fail}")
    (HERE / "e95c_gate2_c1.json").write_text(json.dumps(rows, indent=1))


def c2():
    rng = np.random.default_rng(9602)
    ok = True
    print("== gate 2, C2: d2 at R 1e-2, 3e-3, 1e-3 ==")
    for n in (1, 2, 3):
        j = jn_zeros(n, 1)[0]
        for alpha in (1.3, 2.6):
            f = rng.uniform(0, 1)
            d = []
            for R in (1e-2, 3e-3, 1e-3):
                aac = np.round(alpha / R) + f
                Ie = np.array([exact(alpha, aac, j, n, t) for t in TS])
                Ip = np.array([c2_pred(alpha, aac, j, n, t) for t in TS])
                d.append(-np.log10(np.max(np.abs(Ie - Ip)) / np.max(Ip)))
            rise = d[2] - d[0]
            good = rise >= 0.8
            ok &= good
            print(
                f"  n {n} alpha {alpha} f {f:.3f}: d2 {np.array2string(np.array(d), precision=2)} "
                f"rise {rise:.2f}/dec {'ok' if good else 'MISS'}",
                flush=True,
            )
    print(f"C2 gate 2 {'PASS' if ok else 'FAIL'}")


if __name__ == "__main__":
    for name in sys.argv[1:] or ["c1", "c2"]:
        globals()[name]()
