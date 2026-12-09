"""Entry 95: gate for the first-order formation law (claims C1-C3 of the notebook entry).

Sections (each well under 2 min):
  p1  planted truth: Pendelloesung, S = 0, exact solver vs sin^2(pi alpha)
  p2  planted truth: Landau-Zener, static constant strain gradient, digits vs sweep length
  c1  reserved points (seed 9501), R = 1e-2, 1e-3, 1e-4 at fixed frac(alpha_ac); digits of the
      first-order term; Floquet cutoff refinement; controls (a) x1.05, (b) tail dropped,
      (c) n = 0 with the unfilled layer ignored
  c2  second observable: Bessel-zero intensity (C2) at n = 1, 2, 3
  c3  ramp corollary (reported only)
Usage: python e95_gate.py [p1] [p2] [c1] [c2] [c3]
"""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.integrate import quad, solve_ivp
from scipy.linalg import expm
from scipy.special import jn_zeros, jv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
sys.path.insert(0, str(HERE))
from e93_two_level import laue_two_level

from tratt.drive import Drive
from tratt.floquet import FloquetLaue, auto_K

P = 60


def exact(alpha, aac, S, n, t, extra=6):
    """|Dh(1)|^2 at eta = n q, step front at depth t: Floquet on [0, t], 2x2 matrix on [t, 1]."""
    q = 2 * np.pi * aac
    eta = n * q
    fl = FloquetLaue(alpha, aac, S, auto_K(S, abs(n)) + extra, t=t)
    x = fl.propagate(np.array([eta]), zeta=t)[0]
    a, b = x[: fl.n], x[fl.n :]
    v = np.array([a @ np.exp(1j * fl.ks * q * t), b @ np.exp(-1j * fl.ms * q * t)])
    gen = 1j * np.array([[0, np.pi * alpha], [np.pi * alpha, eta]])
    return abs((expm(gen * (1 - t)) @ v)[1]) ** 2


def theta(alpha, S, n, t, ignore_unfilled=False):
    if n == 0 and not ignore_unfilled:
        return np.pi * alpha * (jv(0, S) * t + 1 - t)
    return np.pi * alpha * jv(-n, S) * t


def phi_n(S, n, q, t, tail=True):
    s = sum(jv(p, S) * np.sin((p + n) * q * t) / (p + n) for p in range(-P, P + 1) if p != -n)
    if n != 0 and tail:
        s -= np.sin(n * q * (t - 1)) / n
    return s


def first(alpha, aac, S, n, t, coef=1.0, tail=True, ignore_unfilled=False):
    q = 2 * np.pi * aac
    th = theta(alpha, S, n, t, ignore_unfilled)
    return np.sin(th) ** 2, coef * (np.pi * alpha / q) * np.sin(2 * th) * phi_n(S, n, q, t, tail)


def c2_pred(alpha, aac, S, n, t):
    q = 2 * np.pi * aac
    ps = [p for p in range(-P, P + 1) if p != -n]
    A = sum(jv(p, S) / (p + n) for p in ps)
    s = sum(jv(p, S) * np.exp(-1j * (p + n) * q * t) / (p + n) for p in ps)
    g = np.exp(1j * n * q * (1 - t)) / n - 1 / n + A - s
    return (np.pi * alpha / q) ** 2 * abs(g) ** 2


def digits(x):
    return float(-np.log10(max(abs(x), 1e-17)))


def p1():
    print("== P1: Pendelloesung, S = 0, eta = 0 ==")
    for alpha in (0.37, 1.23, 2.91):
        for t in (0.3, 0.8):
            e = exact(alpha, 7.3, 0.0, 0, t)
            print(
                f"  alpha {alpha} t {t}: I {e:.15f}  sin^2(pi alpha) {np.sin(np.pi * alpha) ** 2:.15f}"
                f"  digits {digits(e - np.sin(np.pi * alpha) ** 2):.1f}"
            )


def p2():
    print("== P2: Landau-Zener, phi' = beta (zeta - 1/2), Gamma = V^2 / beta = 0.1 ==")
    gam = 0.1
    target = 1 - np.exp(-2 * np.pi * gam)
    for beta in (1e2, 1e3, 1e4, 1e5):
        V = np.sqrt(gam * beta)

        def rhs(z, y, V=V, beta=beta):
            return [1j * V * y[1], 1j * V * y[0] + 1j * beta * (z - 0.5) * y[1]]

        sol = solve_ivp(
            rhs,
            (0, 1),
            np.array([1, 0], complex),
            method="DOP853",
            rtol=1e-12,
            atol=1e-14,
            max_step=0.1 / np.sqrt(beta),
        )
        e = abs(sol.y[1, -1]) ** 2
        print(
            f"  beta {beta:.0e} (half sweep {beta / 2 / V:.0f} V): I {e:.10f}  LZ {target:.10f}  "
            f"digits {digits(e - target):.2f}",
            flush=True,
        )


def c1():
    rng = np.random.default_rng(9501)
    rows = []
    gate = {"C1": True, "a": True, "b": True, "c": True}
    print(
        "== C1: reserved points; digits d = -log10 |(I - sin^2)/first - 1| at R = 1e-2, 1e-3, 1e-4 =="
    )
    for n in (0, 1, 2, 3, -1, -2):
        for _ in range(3):
            S = rng.uniform(0.3, 6.0)
            t = rng.uniform(0.05, 0.98)
            f = rng.uniform(0.0, 1.0)
            if n == 0:
                alpha = rng.uniform(0.2, 2.5)
            else:
                alpha = min(rng.uniform(0.2, 2.5) / abs(jv(n, S)), 8.0)
            ds, dctl, firsts = [], {"a": [], "b": [], "c": []}, []
            for R in (1e-2, 1e-3, 1e-4):
                aac = np.round(alpha / R) + f
                Ie = exact(alpha, aac, S, n, t)
                s2, d1 = first(alpha, aac, S, n, t)
                firsts.append(abs(d1))
                ds.append(digits((Ie - s2) / d1 - 1))
                _, da = first(alpha, aac, S, n, t, coef=1.05)
                dctl["a"].append(digits((Ie - s2) / da - 1))
                if n != 0:
                    _, db = first(alpha, aac, S, n, t, tail=False)
                    dctl["b"].append(digits((Ie - s2) / db - 1))
                else:
                    s2c, dc = first(alpha, aac, S, n, t, ignore_unfilled=True)
                    dctl["c"].append(digits((Ie - s2c) / dc - 1))
                if R == 1e-4:
                    ref = abs(exact(alpha, aac, S, n, t, extra=12) - Ie)
            counted = firsts[1] > 1e-6
            rise = (ds[2] - ds[0]) / 2
            ok = (rise >= 0.7 and ds[1] >= 2.5) if counted else True
            gate["C1"] &= ok
            for k, v in dctl.items():
                if v:
                    gate[k] &= not ((v[2] - v[0]) / 2 >= 0.7 and v[1] >= 2.5) or not counted
            rows.append(
                {
                    "n": n,
                    "S": S,
                    "alpha": alpha,
                    "t": t,
                    "f": f,
                    "d": ds,
                    "ctl": dctl,
                    "first": firsts,
                    "refine": ref,
                    "counted": bool(counted),
                    "ok": bool(ok),
                }
            )
            ctl = "  ".join(
                f"{k} {np.array2string(np.array(v), precision=1)}" for k, v in dctl.items() if v
            )
            print(
                f"  n {n:+d} S {S:.3f} alpha {alpha:.3f} t {t:.3f} f {f:.3f}: d {np.array2string(np.array(ds), precision=2)}"
                f" rise {rise:.2f}/dec | first {firsts[1]:.1e} | K+6 {ref:.0e} | {'ok' if ok else 'MISS'}"
                f"{'' if counted else ' (not counted)'} | controls {ctl}",
                flush=True,
            )
    print(
        f"C1 {'PASS' if gate['C1'] else 'FAIL'};  control (a) x1.05 fails the gate: {gate['a']};  "
        f"(b) tail dropped fails: {gate['b']};  (c) n=0 unfilled ignored fails: {gate['c']}"
    )
    (HERE / "e95_c1.json").write_text(json.dumps(rows, indent=1))


def c2():
    rng = np.random.default_rng(9502)
    ok = True
    print("== C2: Bessel zero, d = -log10 |I / C2 - 1| at R = 1e-2, 3e-3, 1e-3 ==")
    for n in (1, 2, 3):
        j = jn_zeros(n, 1)[0]
        for alpha in (0.7, 1.9):
            t = rng.uniform(0.05, 0.98)
            f = rng.uniform(0, 1)
            ds = []
            for R in (1e-2, 3e-3, 1e-3):
                aac = np.round(alpha / R) + f
                ds.append(digits(exact(alpha, aac, j, n, t) / c2_pred(alpha, aac, j, n, t) - 1))
            rise = ds[2] - ds[0]
            good = ds[0] >= 1.5 and rise >= 0.7
            ok &= good
            print(
                f"  n {n} alpha {alpha} t {t:.3f} f {f:.3f}: d {np.array2string(np.array(ds), precision=2)} "
                f"rise {rise:.2f}/dec {'ok' if good else 'MISS'}",
                flush=True,
            )
    print(f"C2 {'PASS' if ok else 'FAIL'}")


def c3():
    rng = np.random.default_rng(9503)
    print("== C3 (reported): C1 smooth ramp, rise 0.3; exact by adaptive integration ==")
    for n, S in ((1, 1.7), (0, 2.2)):
        t = rng.uniform(0.35, 0.95)
        alpha = 0.9
        for R in (1e-2, 3e-3):
            aac = np.round(alpha / R) + 0.37
            d = Drive(S=S, alpha_ac=aac, rise=0.3)
            _, Dh = laue_two_level(alpha, n * d.q, d, t)
            Ie = abs(Dh) ** 2

            def jcoup(z, S=S, n=n, d=d, t=t):
                return jv(-n, S * float(d.envelope(np.array(t - z))))

            area = np.pi * alpha * quad(jcoup, 0, 1, points=[t - 0.3, t], limit=200)[0]
            q = d.q
            d1 = (np.pi * alpha / q) * np.sin(2 * area) * phi_n(S, n, q, t)
            print(
                f"  n {n} S {S} t {t:.3f} R {alpha / aac:.4f}: I {Ie:.8f}  sin^2(area) {np.sin(area) ** 2:.8f}"
                f"  (I - sin^2)/first {(Ie - np.sin(area) ** 2) / d1:.4f}",
                flush=True,
            )


if __name__ == "__main__":
    for name in sys.argv[1:] or ["p1", "p2", "c1", "c2", "c3"]:
        globals()[name]()
