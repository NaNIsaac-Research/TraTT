"""Entry 94: the leading correction to the independent-satellite formation law, derived, then tested.

Rule written in notebook Entry 94 before any run of this script (copied here):

  Prediction (first order in R = alpha / alpha_ac, Laue, step front at depth t <= 1, eta = n q,
  no absorption):

    I(nq, t) = sin^2(theta) + (R/2) s_n sin(2 theta) Phi_n(t) + O(R^2),
    theta = pi alpha |J_n(S)| t,  s_n = sign J_{-n}(S),
    Phi_n(t) = sum_{p != -n} J_p(S) sin((p + n) q t) / (p + n)  -  sin(n q (t - 1)) / n.

  The competing reading (the proposal: "0.9 R is the second-order Magnus term") predicts an error
  that comes from the second-order effective Hamiltonian, whose only term is the resonance shift
  delta* = -pi alpha R B_n (Entry 52); at eta = n q its effect on I is O(R^2).

  T1 coefficient: at R ~ 0.0125, c = max_t |I - sin^2| / R from the exact solution is within
     10 % of the predicted max_t |(1/2) s_n sin(2 theta) Phi_n| in every case.
  T2 order: the residual max_t |I - sin^2 - (R/2) s_n sin(2 theta) Phi_n| has log-log slope >= 1.7
     over R = 0.0125 ... 0.05 in every case, and max_t |I - sin^2| has slope within 1 +- 0.2.
  T3 Entry 26: on the Entry 26 grid (n = 1, S = 1.5, the same alpha_ac and t values) the predicted
     max error is within 20 % of the exact one for every cell with x <= 0.04, and the median of
     max error / x over all 49 cells is reported against the notebook's "0.9".
  T4 Bessel zero (Entry 25 ripple): at S = j_n1 (n = 1, 2) the exact I(nq, t) equals
       (R/2)^2 |e^{i n q (1 - t)} / n - 1/n + A_n - sum_{p != -n} J_p e^{-i (p+n) q t} / (p + n)|^2,
       A_n = sum_{p != -n} J_p / (p + n),
     to 10 % in max_t at R ~ 0.0125 and 0.025.
  Pass = T1, T2 and T3 all hold; T4 is reported separately. A miss is reported as a miss.

Cases (T1, T2): n in {1, 2}, S in {1.5, 3.0}, alpha_n = alpha |J_n| in {0.5, 2.0},
alpha_ac = integer + f with f in {0, 0.3}, R near {0.0125, 0.025, 0.05}; 241 times in (0, 1).
Exact solver: the filled depth [0, t] by the Floquet solver (exact for the uniform wave, phase
S sin(q zeta - q t)), then the unstrained depth [t, 1] by the closed-form 2x2 Laue matrix; spot
checks against tratt.core.solve_laue (RK4) are printed.
Usage: python e94_front_kick.py [t1] [t3] [t4] [check]
"""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.linalg import expm
from scipy.special import jn_zeros, jv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from tratt.cube import rocking_cube
from tratt.drive import Drive
from tratt.floquet import FloquetLaue, auto_K

PMAX = 60


def exact_centre(alpha, aac, S, n, times):
    """|Dh(1)|^2 at eta = n q for a step front at each t in times (t <= 1)."""
    q = 2 * np.pi * aac
    eta = n * q
    K = auto_K(S, abs(n)) + 6
    out = np.empty(times.size)
    gen = 1j * np.array([[0, np.pi * alpha], [np.pi * alpha, eta]])
    for i, t in enumerate(times):
        fl = FloquetLaue(alpha, aac, S, K, t=t)
        x = fl.propagate(np.array([eta]), zeta=t)[0]
        a, b = x[: fl.n], x[fl.n :]
        D0 = a @ np.exp(1j * fl.ks * q * t)
        Dh = b @ np.exp(-1j * fl.ms * q * t)
        D0, Dh = expm(gen * (1 - t)) @ np.array([D0, Dh])
        out[i] = abs(Dh) ** 2
    return out


def phi_n(S, n, q, times):
    ps = [p for p in range(-PMAX, PMAX + 1) if p != -n]
    s = sum(jv(p, S) * np.sin((p + n) * q * times) / (p + n) for p in ps)
    return s - np.sin(n * q * (times - 1)) / n


def first_order(alpha, aac, S, n, times):
    R, q = alpha / aac, 2 * np.pi * aac
    th = np.pi * alpha * abs(jv(n, S)) * times
    return np.sin(th) ** 2, 0.5 * R * np.sign(jv(-n, S)) * np.sin(2 * th) * phi_n(S, n, q, times)


def zero_ripple(alpha, aac, S, n, times):
    R, q = alpha / aac, 2 * np.pi * aac
    ps = [p for p in range(-PMAX, PMAX + 1) if p != -n]
    A = sum(jv(p, S) / (p + n) for p in ps)
    s = sum(jv(p, S) * np.exp(-1j * (p + n) * q * times) / (p + n) for p in ps)
    g = np.exp(1j * n * q * (1 - times)) / n - 1 / n + A - s
    return (R / 2) ** 2 * np.abs(g) ** 2


def slope(x, y):
    return float(np.polyfit(np.log(x), np.log(y), 1)[0])


def t1():
    times = np.linspace(0, 1, 241)[1:-1] + 0.0013
    rows, ok1, ok2 = [], True, True
    print("== T1/T2: n S alpha_n f | R: c_exact c_pred ratio residual | slopes ==")
    for n in (1, 2):
        for S in (1.5, 3.0):
            J = abs(jv(n, S))
            for an in (0.5, 2.0):
                alpha = an / J
                for f in (0.0, 0.3):
                    Rs, res, err, line = [], [], [], []
                    for Rt in (0.0125, 0.025, 0.05):
                        aac = np.floor(alpha / Rt) + f
                        R = alpha / aac
                        inten = exact_centre(alpha, aac, S, n, times)
                        s2, d1 = first_order(alpha, aac, S, n, times)
                        ce = np.max(np.abs(inten - s2)) / R
                        cp = np.max(np.abs(d1)) / R
                        rr = np.max(np.abs(inten - s2 - d1))
                        Rs.append(R)
                        res.append(rr)
                        err.append(ce * R)
                        line.append(f"R {R:.4f}: {ce:.3f} {cp:.3f} {ce / cp:.3f} {rr:.1e}")
                        rows.append(
                            {
                                "n": n,
                                "S": S,
                                "alpha_n": an,
                                "f": f,
                                "R": R,
                                "aac": aac,
                                "c_exact": ce,
                                "c_pred": cp,
                                "residual": rr,
                            }
                        )
                    ratio0 = rows[-3]["c_exact"] / rows[-3]["c_pred"]
                    s_res, s_err = slope(Rs, res), slope(Rs, err)
                    ok1 &= 0.9 <= ratio0 <= 1.1
                    ok2 &= s_res >= 1.7 and 0.8 <= s_err <= 1.2
                    print(
                        f" {n} {S} {an} {f} | "
                        + " | ".join(line)
                        + f" | residual {s_res:.2f}, error {s_err:.2f}",
                        flush=True,
                    )
    print(f"T1 {'PASS' if ok1 else 'FAIL'}   T2 {'PASS' if ok2 else 'FAIL'}")
    (HERE / "e94_t1.json").write_text(json.dumps(rows, indent=1))
    return ok1, ok2


def t3():
    """Entry 26 grid: n = 1, S = 1.5, x = alpha/alpha_ac in geomspace(0.0125, 0.4, 7)."""
    S, n = 1.5, 1
    J = abs(jv(n, S))
    xs = np.geomspace(0.0125, 0.4, 7)
    ys = np.geomspace(0.25, 4.0, 7)
    times = np.linspace(0.0, 1.0, 121) + 0.0037
    times = times[times <= 1.0]
    cells, ok = [], True
    print("== T3: Entry 26 grid, max_t |I - sin^2|: exact / predicted (first order) ==")
    for y in ys:
        alpha = y / J
        line = []
        for x in xs:
            aac = alpha / x
            inten = exact_centre(alpha, aac, S, n, times)
            s2, d1 = first_order(alpha, aac, S, n, times)
            e, p = np.max(np.abs(inten - s2)), np.max(np.abs(d1))
            cells.append({"alpha_1": y, "x": x, "aac": aac, "exact": e, "pred": p})
            if x <= 0.04:
                ok &= 0.8 <= e / p <= 1.25
            line.append(f"{e:.3f}/{p:.3f}")
        print(f" alpha_1 {y:5.3f}: " + "  ".join(line), flush=True)
    c = np.array([cl["exact"] / cl["x"] for cl in cells])
    cp = np.array([cl["pred"] / cl["x"] for cl in cells])
    print(f" columns x = {np.array2string(xs, precision=4)}")
    print(
        f" median max-error / x: exact {np.median(c):.2f} (range {c.min():.2f}-{c.max():.2f}); "
        f"predicted {np.median(cp):.2f} (range {cp.min():.2f}-{cp.max():.2f})"
    )
    print(f"T3 {'PASS' if ok else 'FAIL'}")
    (HERE / "e94_t3.json").write_text(json.dumps(cells, indent=1))
    return ok


def t4():
    times = np.linspace(0, 1, 241)[1:-1] + 0.0013
    print("== T4: Bessel zero, max_t I exact vs (R/2)^2 |...|^2 ==")
    ok = True
    for n in (1, 2):
        j = jn_zeros(n, 1)[0]
        for alpha, aac in ((1.0, 80.3), (1.0, 40.3), (1.0, 20.3), (2.0, 40.3)):
            inten = exact_centre(alpha, aac, j, n, times)
            p = zero_ripple(alpha, aac, j, n, times)
            r = np.max(inten) / np.max(p)
            dev = np.max(np.abs(inten - p)) / np.max(p)
            if alpha / aac <= 0.026:
                ok &= abs(r - 1) <= 0.1
            print(
                f" n {n} S {j:.4f} alpha {alpha} aac {aac} R {alpha / aac:.4f}: max I {np.max(inten):.3e} "
                f"pred {np.max(p):.3e} ratio {r:.4f}  max|I - pred| / max pred {dev:.3f}",
                flush=True,
            )
    print(f"T4 {'PASS' if ok else 'FAIL'}")
    return ok


def check():
    """Exact (Floquet + unstrained matrix) against RK4 TT on a few points."""
    print("== solver check: Floquet + 2x2 vs rocking_cube (RK4) ==")
    for alpha, aac, S, n in ((0.9, 20.3, 1.5, 1), (3.6, 72.0, 3.0, 2), (1.0, 40.3, 3.8317, 1)):
        times = np.array([0.137, 0.5013, 0.8891])
        d = Drive(S=S, alpha_ac=aac)
        nz = 40 * int((abs(n) + S + 1) * aac)
        I_rk = rocking_cube(alpha, d, np.array([n * d.q]), times, n_z=nz)[:, 0]
        I_ex = exact_centre(alpha, aac, S, n, times)
        print(
            f" alpha {alpha} aac {aac} S {S} n {n}: max |diff| {np.max(np.abs(I_rk - I_ex)):.1e} "
            f"(I = {np.array2string(I_ex, precision=5)})",
            flush=True,
        )


if __name__ == "__main__":
    todo = sys.argv[1:] or ["check", "t1", "t3", "t4"]
    for name in todo:
        globals()[name]()
