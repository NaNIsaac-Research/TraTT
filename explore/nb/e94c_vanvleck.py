"""Entry 94, second prediction: Bessel-zero revival and shifted zero from the two-level (gauge) frame.

Van Vleck effective Hamiltonian of a periodic H(t) = sum_m H_m e^{i m w t}, i psi' = H psi
(Eckardt & Anisimovas, New J. Phys. 17, 093039 (2015)):

  H1 = H_0
  H2 = sum_{m != 0} [H_m, H_{-m}] / (2 m w)
  H3 = sum_{m != 0} [[H_{-m}, H_0], H_m] / (2 m^2 w^2)
     + sum_{m != 0} sum_{m' != 0, m} [[H_{-m'}, H_{m'-m}], H_m] / (3 m m' w^2)

V0 validates the implementation on a random 2x2 drive against the exact monodromy.
V1, V2 apply it to the TT gauge frame at eta = n q + delta (t = 0): psi' = i H psi with
H(zeta) = [[0, V F], [V F*, delta]], F = sum_m J_{m-n}(S) e^{i m q zeta}, so the standard-form
components are -H_m. The exact reference is the Floquet half-gap of Entry 52 (e52_heff.exact).
Rule (notebook Entry 94, written before the run): V0 slopes k +- 0.3; V1 half-gap within 1 %;
V2 zero shift within 2 %, at R <= 0.1.
Usage: python e94c_vanvleck.py
"""

import sys
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq, minimize_scalar
from scipy.special import jn_zeros, jv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from e52_heff import exact  # exact Floquet half-gap and its eta offset

PMAX = 30


def comm(a, b):
    return a @ b - b @ a


def van_vleck(H, w):
    """H: dict m -> (2, 2) array (standard form). Returns H1, H2, H3."""
    zero = np.zeros((2, 2), complex)

    def get(m):
        return H.get(m, zero)

    ms = [m for m in H if m != 0]
    H1 = get(0)
    H2 = sum((comm(get(m), get(-m)) / (2 * m * w) for m in ms), zero)
    H3 = sum((comm(comm(get(-m), H1), get(m)) / (2 * m * m * w * w) for m in ms), zero)
    for m in ms:
        for mp in ms:
            if mp == m or (mp - m) not in H:
                continue
            H3 = H3 + comm(comm(get(-mp), get(mp - m)), get(m)) / (3 * m * mp * w * w)
    return H1, H2, H3


def quasienergies_exact(H, w):
    T = 2 * np.pi / w

    def rhs(t, y):
        m = y.reshape(2, 2)
        h = sum(Hm * np.exp(1j * k * w * t) for k, Hm in H.items())
        return (-1j * h @ m).ravel()

    U = (
        solve_ivp(
            rhs, (0, T), np.eye(2, dtype=complex).ravel(), method="DOP853", rtol=1e-13, atol=1e-15
        )
        .y[:, -1]
        .reshape(2, 2)
    )
    return np.real(1j * np.log(np.linalg.eigvals(U)) / T)


def fold_err(pred, exact_e, w):
    return max(min(abs((p - e + w / 2) % w - w / 2) for e in exact_e) for p in pred)


def v0():
    rng = np.random.default_rng(940)

    def herm(a):
        return 0.5 * (a + a.conj().T)

    A = {0: herm(rng.normal(size=(2, 2)) + 1j * rng.normal(size=(2, 2)))}
    for m in (1, 2):
        A[m] = 0.6 * (rng.normal(size=(2, 2)) + 1j * rng.normal(size=(2, 2)))
        A[-m] = A[m].conj().T
    ws = np.array([10.0, 20.0, 40.0, 80.0])
    errs = {1: [], 2: [], 3: []}
    for w in ws:
        ex = quasienergies_exact(A, w)
        H1, H2, H3 = van_vleck(A, w)
        for k, Hk in ((1, H1), (2, H1 + H2), (3, H1 + H2 + H3)):
            errs[k].append(fold_err(np.linalg.eigvalsh(Hk), ex, w))
    ok = True
    print("== V0: random 2x2 drive, quasienergy error vs w (10, 20, 40, 80) ==")
    for k in (1, 2, 3):
        e = np.array(errs[k])
        s = np.polyfit(np.log(ws), np.log(e), 1)[0]
        ok &= abs(-s - k) <= 0.3
        print(f"  order {k}: errors {np.array2string(e, precision=2)}  slope {s:.2f}")
    print(f"V0 {'PASS' if ok else 'FAIL'}")
    return ok


def tt_components(alpha, aac, S, n, delta=0.0):
    """Standard-form Fourier components of the TT gauge frame (t = 0), i.e. -H_m."""
    V = np.pi * alpha
    H = {}
    for p in range(-PMAX, PMAX + 1):
        m = p + n
        f_m = jv(m - n, S)
        f_minus = jv(-m - n, S)
        H[m] = -V * np.array([[0, f_m], [np.conj(f_minus), 0]], complex)
    H[0] = H.get(0, np.zeros((2, 2), complex)) - np.diag([0, delta])
    return H


def offdiag(alpha, aac, S, n):
    H1, H2, H3 = van_vleck(tt_components(alpha, aac, S, n), 2 * np.pi * aac)
    return (H1 + H2 + H3)[0, 1]


def v1v2():
    aac = 10.0
    ok1 = ok2 = True
    print("== V1/V2: Bessel zeros, van Vleck (two-level frame) vs exact Floquet ==")
    for n in (0, 1, 2):
        j = jn_zeros(n, 1)[0]
        for R in (0.02, 0.05, 0.1):
            alpha = R * aac
            g_vv = abs(offdiag(alpha, aac, j, n))
            g_ex, _ = exact(alpha, aac, j, n)
            w = 0.05 * max(R, 0.02) ** 2 * 40

            def od(S, alpha=alpha, n=n):
                return np.real(offdiag(alpha, aac, S, n))

            s_vv = brentq(od, j - w, j + w, xtol=1e-13)
            sp = max(3 * abs(s_vv - j), 1e-5)
            s_ex = minimize_scalar(
                lambda S, alpha=alpha, n=n: exact(alpha, aac, S, n)[0],
                bounds=(j - sp, j + sp),
                method="bounded",
                options={"xatol": 1e-11},
            ).x
            r1 = g_vv / g_ex
            r2 = (s_vv - j) / (s_ex - j)
            ok1 &= abs(r1 - 1) <= 0.01
            ok2 &= abs(r2 - 1) <= 0.02
            print(
                f"  n {n} R {R:.2f}: half-gap vV {g_vv:.5e} exact {g_ex:.5e} (ratio {r1:.4f}) | "
                f"S* - j vV {s_vv - j:+.5e} exact {s_ex - j:+.5e} (ratio {r2:.4f})",
                flush=True,
            )
    print(f"V1 {'PASS' if ok1 else 'FAIL'}   V2 {'PASS' if ok2 else 'FAIL'}")


if __name__ == "__main__":
    v0()
    v1v2()
