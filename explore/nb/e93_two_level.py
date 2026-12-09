"""Entry 93: the two-beam TT problem as a two-level problem, checked against the solver.

Gauge Dh = e^{-i phi} B (phi = phi(zeta; t), the drive's frozen phase profile):

  Laue   D0' = i pi alpha B,    B' = i pi alpha D0 + i (eta + phi') B          (initial value, zeta 0 -> 1)
  Bragg  D0' = i pi alpha B,    B' = -i pi alpha D0 - i (eta - phi') B         (two-point, B(1) = 0)
         Riccati rho = B / D0 = e^{i phi} R:  rho' = -c - i (eta + i kappa - phi') rho - c rho^2,
         c = i pi alpha + kappa_h / 2  (non-absorbing: c = i pi alpha)

Checks, each at random parameters against tratt.core (fixed-step RK4):
  A  Laue: |Dh_TT - e^{-i phi(1)} B(1)| with B from an adaptive integration of the two-level system
     (step front and C1 ramp; real and complex alpha).
  B  Bragg: R(0) from the gauge Riccati equation and from the two-level transfer matrix M
     (R = -M21 / M22) against solve_bragg; M^dagger sigma_z M = sigma_z and |det M| = 1 (U(1,1)).
  C  Laue transfer matrix unitary, |det M| = 1 (U(2)).
  D  closed form of the second-order shift sum, B_n(S) = sum_{k != 0} J_{k-n}^2 / k
       = J_n(S) n! (S/2)^{-n} sum_{k=0}^{n-1} (S/2)^k J_k(S) / (k! (n - k)),   B_{-n} = -B_n,
     against the direct sum, and delta* = -pi alpha R B_n against the Entry 52 table.
Usage: python e93_two_level.py   (about 1 min on one core)
"""

import sys
from math import factorial
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp
from scipy.special import jv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from tratt.core import solve_bragg, solve_laue  # noqa: E402
from tratt.drive import Drive  # noqa: E402

RTOL, ATOL = 1e-11, 1e-13


def phase_and_slope(d: Drive, t: float):
    """phi(zeta) and d phi / d zeta for the drive's envelope (step or C1 smoothstep)."""
    S, q, rise = d.S, d.q, d.rise

    def env(s):
        if rise == 0.0:
            return (s >= 0.0) * 1.0, 0.0 * s
        x = np.clip(s / rise, 0.0, 1.0)
        inside = (s > 0.0) & (s < rise)
        return x * x * (3 - 2 * x), np.where(inside, 6 * x * (1 - x) / rise, 0.0)

    def phi(z):
        a, _ = env(t - z)
        return S * a * np.sin(q * (z - t))

    def dphi(z):
        a, da = env(t - z)
        return S * (-da * np.sin(q * (z - t)) + a * q * np.cos(q * (z - t)))

    return phi, dphi


def breaks(d: Drive, t: float):
    """Depths where phi' has a kink or jump (front and ramp ends), inside (0, 1)."""
    pts = {t, t - d.rise} if d.rise else {t}
    return sorted(p for p in pts if 0.0 < p < 1.0)


def integrate(rhs, y0, z0, z1, cuts, max_step):
    grid = [z0, *[c for c in cuts if min(z0, z1) < c < max(z0, z1)], z1]
    if z1 < z0:
        grid = [z0, *sorted((c for c in cuts if z1 < c < z0), reverse=True), z1]
    y = np.asarray(y0, dtype=complex)
    for a, b in zip(grid[:-1], grid[1:], strict=True):
        sol = solve_ivp(rhs, (a, b), y, method="DOP853", rtol=RTOL, atol=ATOL, max_step=max_step)
        y = sol.y[:, -1]
    return y


def laue_two_level(alpha, eta, d, t):
    phi, dphi = phase_and_slope(d, t)
    c = np.pi * alpha

    def rhs(z, y):
        D0, B = y[:2]
        return [1j * c * B, 1j * c * D0 + 1j * (eta + dphi(z)) * B]

    ms = 0.2 / max(d.q * (1 + d.S), abs(eta), 1.0)
    D0, B = integrate(rhs, [1.0, 0.0], 0.0, 1.0, breaks(d, t), ms)
    return D0, np.exp(-1j * phi(1.0)) * B


def laue_matrix(alpha, eta, d, t):
    _, dphi = phase_and_slope(d, t)
    c = np.pi * alpha

    def rhs(z, y):
        m = y.reshape(2, 2)
        g = np.array([[0, 1j * c], [1j * c, 1j * (eta + dphi(z))]])
        return (g @ m).ravel()

    ms = 0.2 / max(d.q * (1 + d.S), abs(eta), 1.0)
    return integrate(rhs, np.eye(2).ravel(), 0.0, 1.0, breaks(d, t), ms).reshape(2, 2)


def bragg_riccati(alpha, eta, d, t, kappa=0.0, kappa_h=0.0):
    phi, dphi = phase_and_slope(d, t)
    c = 1j * np.pi * alpha + 0.5 * kappa_h

    def rhs(z, y):
        r = y[0]
        return [-c - 1j * (eta + 1j * kappa - dphi(z)) * r - c * r * r]

    ms = 0.2 / max(d.q * (1 + d.S), abs(eta), 1.0)
    (rho0,) = integrate(rhs, [0.0], 1.0, 0.0, breaks(d, t), ms)
    return np.exp(-1j * phi(0.0)) * rho0


def bragg_matrix(alpha, eta, d, t):
    _, dphi = phase_and_slope(d, t)
    c = np.pi * alpha

    def rhs(z, y):
        m = y.reshape(2, 2)
        g = np.array([[0, 1j * c], [-1j * c, -1j * (eta - dphi(z))]])
        return (g @ m).ravel()

    ms = 0.2 / max(d.q * (1 + d.S), abs(eta), 1.0)
    return integrate(rhs, np.eye(2).ravel(), 0.0, 1.0, breaks(d, t), ms).reshape(2, 2)


def B_sum(n, S, K=60):
    return sum(jv(k - n, S) ** 2 / k for k in range(-K, K + 1) if k != 0)


def B_closed(n, S):
    if n == 0:
        return 0.0
    if n < 0:
        return -B_closed(-n, S)
    h = S / 2
    tail = sum(h**k * jv(k, S) / (factorial(k) * (n - k)) for k in range(n))
    return jv(n, S) * factorial(n) * h ** (-n) * tail


def main():
    rng = np.random.default_rng(93)
    nz = 40000

    print("== A  Laue: TT (RK4, n_z = 40000) vs gauge two-level system (DOP853, rtol 1e-11) ==")
    worst = 0.0
    for i in range(10):
        alpha = rng.uniform(0.2, 3.0)
        if i == 9:
            alpha = alpha * (1 + 0.05j)  # Borrmann part: complex coupling
        d = Drive(S=rng.uniform(0.0, 4.0), alpha_ac=rng.uniform(1.0, 8.0), rise=[0.0, 0.3][i % 2])
        t = rng.uniform(0.05, 1.4)
        eta = rng.uniform(-3, 3) * d.q
        _, Dh_tt = solve_laue(alpha, np.array([eta]), phi=d.phi(t), n_z=nz)
        _, Dh_tl = laue_two_level(alpha, eta, d, t)
        err = abs(Dh_tt[0] - Dh_tl)
        worst = max(worst, err)
        print(
            f"  alpha {complex(alpha):.3f} S {d.S:.3f} aac {d.alpha_ac:.3f} rise {d.rise} t {t:.3f} "
            f"eta/q {eta / d.q:+.3f}: |Dh| {abs(Dh_tt[0]):.6f}  |diff| {err:.1e}"
        )
    print(f"  max |diff| = {worst:.1e}")

    print("\n== B  Bragg: solve_bragg vs gauge Riccati and vs transfer matrix; U(1,1) ==")
    worst_r = worst_m = worst_g = 0.0
    for i in range(10):
        alpha = rng.uniform(0.2, 2.0)
        d = Drive(S=rng.uniform(0.0, 3.0), alpha_ac=rng.uniform(1.0, 6.0), rise=[0.0, 0.3][i % 2])
        t = rng.uniform(0.05, 1.4)
        eta = rng.uniform(-2, 2) * d.q
        kap, kh = (rng.uniform(0, 2), rng.uniform(0, 1)) if i >= 6 else (0.0, 0.0)
        R_tt = solve_bragg(alpha, np.array([eta]), phi=d.phi(t), n_z=nz, kappa=kap, kappa_h=kh)[0]
        R_ric = bragg_riccati(alpha, eta, d, t, kap, kh)
        e_r = abs(R_tt - R_ric)
        worst_r = max(worst_r, e_r)
        line = (
            f"  alpha {alpha:.3f} S {d.S:.3f} aac {d.alpha_ac:.3f} rise {d.rise} t {t:.3f} "
            f"eta/q {eta / d.q:+.3f} kappa {kap:.2f} kappa_h {kh:.2f}: |R| {abs(R_tt):.6f} "
            f"Riccati {e_r:.1e}"
        )
        if kap == 0 and kh == 0:
            M = bragg_matrix(alpha, eta, d, t)
            phi, _ = phase_and_slope(d, t)
            R_m = np.exp(-1j * phi(0.0)) * (-M[1, 0] / M[1, 1])
            sz = np.diag([1.0, -1.0])
            e_m = abs(R_tt - R_m)
            e_g = max(np.abs(M.conj().T @ sz @ M - sz).max(), abs(abs(np.linalg.det(M)) - 1))
            worst_m, worst_g = max(worst_m, e_m), max(worst_g, e_g)
            line += f"  matrix {e_m:.1e}  |M^+ sz M - sz|, ||det|-1| {e_g:.1e}"
        print(line)
    print(f"  max: Riccati {worst_r:.1e}, matrix {worst_m:.1e}, U(1,1) {worst_g:.1e}")

    print("\n== C  Laue transfer matrix: unitary, |det| = 1 (U(2)) ==")
    worst = 0.0
    for _ in range(5):
        d = Drive(S=rng.uniform(0, 4), alpha_ac=rng.uniform(1, 8))
        M = laue_matrix(rng.uniform(0.2, 3), rng.uniform(-2, 2) * d.q, d, rng.uniform(0.1, 1.3))
        e = max(np.abs(M.conj().T @ M - np.eye(2)).max(), abs(abs(np.linalg.det(M)) - 1))
        worst = max(worst, e)
    print(f"  max deviation over 5 random cases {worst:.1e}")

    print("\n== D  B_n(S): direct sum vs closed form ==")
    worst = 0.0
    for n in (1, 2, 3, 4, -1, -2):
        for S in rng.uniform(0.2, 8.0, 4):
            a, b = B_sum(n, S), B_closed(n, S)
            worst = max(worst, abs(a - b))
    print(f"  max |sum - closed| over n = +-1..4, 4 random S each: {worst:.1e}")
    print("  B_1 = 2 J_0 J_1 / S;  B_2 = 4 J_2 (J_0 / S^2 + J_1 / S)")
    for n, S, dex in ((1, 1.5, -0.11953), (1, 3.0, 0.01856), (2, 2.5, -0.10716), (2, 4.5, 0.01841)):
        alpha, aac = 1.0, 10.0
        ds = -np.pi * alpha * (alpha / aac) * B_closed(n, S)
        print(f"  n {n} S {S}: delta* = -pi alpha R B_n = {ds:+.5f}   (Entry 52 exact {dex:+.5f})")
    print(f"  B_1(j_11) = {B_closed(1, 3.8317059702):.1e},  B_1(j_01) = {B_closed(1, 2.4048255577):.1e}")


if __name__ == "__main__":
    main()
