#!/usr/bin/env python3
"""Symbolic and numerical checks for key analytical results in stat-ml-honors Unit 04."""
from __future__ import annotations

import math
import sympy as sp


def verify_p01_uniform_boundary() -> None:
    t, theta = sp.symbols("t theta", positive=True)
    n = sp.Symbol("n", integer=True, positive=True)
    pdf_max = n * (t ** (n - 1)) / (theta**n)
    assert sp.simplify(sp.integrate(pdf_max, (t, 0, theta)) - 1) == 0
    mean_max = sp.simplify(sp.integrate(t * pdf_max, (t, 0, theta)))
    assert sp.simplify(mean_max - n * theta / (n + 1)) == 0
    second_max = sp.simplify(sp.integrate((t**2) * pdf_max, (t, 0, theta)))
    var_max = sp.simplify(second_max - mean_max**2)
    assert sp.simplify(var_max - (n * theta**2) / ((n + 1) ** 2 * (n + 2))) == 0
    mse_max = sp.simplify(var_max + (mean_max - theta) ** 2)
    assert sp.simplify(mse_max - (2 * theta**2) / ((n + 1) * (n + 2))) == 0
    var_unbiased = sp.simplify(((n + 1) / n) ** 2 * var_max)
    assert sp.simplify(var_unbiased - theta**2 / (n * (n + 2))) == 0


def verify_p02_poisson_zero_prob() -> None:
    lam = sp.Symbol("lam", positive=True)
    n = sp.Symbol("n", integer=True, positive=True)
    # PGF of S_n ~ Poisson(n * lam) is exp(n * lam * (z - 1))
    z1 = 1 - sp.Rational(1, 1) / n
    e_umvue = sp.simplify(sp.exp(n * lam * (z1 - 1)))
    assert sp.simplify(e_umvue - sp.exp(-lam)) == 0

    z2 = (1 - 1 / n) ** 2
    e_umvue_sq = sp.simplify(sp.exp(n * lam * (z2 - 1)))
    var_umvue = sp.simplify(e_umvue_sq - e_umvue**2)
    assert sp.simplify(var_umvue - sp.exp(-2 * lam) * (sp.exp(lam / n) - 1)) == 0

    # Asymptotic limit n * Var(tilde_tau_n) -> lam * exp(-2*lam)
    n_real = sp.Symbol("n_real", positive=True)
    lim_var = sp.limit(n_real * sp.exp(-2 * lam) * (sp.exp(lam / n_real) - 1), n_real, sp.oo)
    assert sp.simplify(lim_var - lam * sp.exp(-2 * lam)) == 0


def verify_p03_weibull_reparam() -> None:
    x, theta, sigma = sp.symbols("x theta sigma", positive=True)
    p = (2 * x / theta) * sp.exp(-(x**2) / theta)
    assert sp.simplify(sp.integrate(p, (x, 0, sp.oo)) - 1) == 0
    ex2 = sp.simplify(sp.integrate((x**2) * p, (x, 0, sp.oo)))
    assert sp.simplify(ex2 - theta) == 0
    ll = sp.log(2 * x) - sp.log(theta) - (x**2) / theta
    i_theta = sp.simplify(-sp.integrate(sp.diff(ll, theta, 2) * p, (x, 0, sp.oo)))
    assert sp.simplify(i_theta - 1 / theta**2) == 0
    i_sigma = sp.simplify(((2 * sigma) ** 2) * i_theta.subs(theta, sigma**2))
    assert sp.simplify(i_sigma - 4 / sigma**2) == 0


def verify_p04_misspecified_sandwich() -> None:
    mu, alpha, theta = sp.symbols("mu alpha theta", positive=True)
    # Population expected Poisson log-likelihood up to E[log(X!)] constant
    ell_q = -theta + mu * sp.log(theta)
    theta_star = sp.solve(sp.diff(ell_q, theta), theta)[0]
    assert sp.simplify(theta_star - mu) == 0
    j_star = sp.Rational(1, 1) / mu
    k_star = (mu + alpha * mu**2) / (mu**2)
    v_sand = sp.simplify((1 / j_star) * k_star * (1 / j_star))
    assert sp.simplify(v_sand - (mu + alpha * mu**2)) == 0

    # Coverage check at mu=3, alpha=1: true SD / naive SD = sqrt((3 + 9)/3) = 2
    z_eff = 1.96 / 2.0
    cov = math.erf(z_eff / math.sqrt(2.0))
    assert 0.672 < cov < 0.674


def verify_p05_neyman_scott() -> None:
    x1, x2, mu, s2 = sp.symbols("x1 x2 mu s2", real=True, positive=True)
    n = sp.Symbol("n", integer=True, positive=True)
    ss = (x1 - mu) ** 2 + (x2 - mu) ** 2
    mu_hat = sp.solve(sp.diff(ss, mu), mu)[0]
    assert sp.simplify(mu_hat - (x1 + x2) / 2) == 0
    resid = sp.simplify(ss.subs(mu, mu_hat))
    assert sp.simplify(resid - ((x1 - x2) ** 2) / 2) == 0
    # Each D_i = X_{i1} - X_{i2} ~ N(0, 2*s2) has E[D_i^2] = 2*s2, so E[resid] = s2.
    # Joint log-likelihood over 2n observations: -n*log(s2) - (1/(2*s2)) * sum_{i=1}^n resid_i
    sum_resid = sp.Symbol("sum_resid", positive=True)
    ll_s2 = -n * sp.log(s2) - sum_resid / (2 * s2)
    s2_mle = sp.solve(sp.diff(ll_s2, s2), s2)[0]
    assert sp.simplify(s2_mle - sum_resid / (2 * n)) == 0
    e_s2_mle = sp.simplify(s2_mle.subs(sum_resid, n * s2))
    assert sp.simplify(e_s2_mle - s2 / 2) == 0


def verify_e01_pareto_exam() -> None:
    x, x0, alpha, t = sp.symbols("x x0 alpha t", positive=True)
    p = alpha * (x0**alpha) / (x ** (alpha + 1))
    assert sp.simplify(sp.integrate(p, (x, x0, sp.oo)) - 1) == 0
    # T_n ~ Gamma(n, rate=alpha) for concrete n=5
    n_val = 5
    gamma_pdf = (alpha**n_val / sp.factorial(n_val - 1)) * (t ** (n_val - 1)) * sp.exp(-alpha * t)
    e_mle = sp.simplify(sp.integrate((n_val / t) * gamma_pdf, (t, 0, sp.oo)))
    assert sp.simplify(e_mle - sp.Rational(n_val, n_val - 1) * alpha) == 0
    e_mle2 = sp.simplify(sp.integrate(((n_val / t) ** 2) * gamma_pdf, (t, 0, sp.oo)))
    var_mle = sp.simplify(e_mle2 - e_mle**2)
    assert sp.simplify(var_mle - (n_val**2 * alpha**2) / ((n_val - 1) ** 2 * (n_val - 2))) == 0
    var_unbiased = sp.simplify((sp.Rational(n_val - 1, n_val) ** 2) * var_mle)
    assert sp.simplify(var_unbiased - alpha**2 / (n_val - 2)) == 0


def run_all() -> None:
    if not __debug__:
        raise RuntimeError("unit-04-verify.py must not run with Python optimization (-O / PYTHONOPTIMIZE)")
    verify_p01_uniform_boundary()
    verify_p02_poisson_zero_prob()
    verify_p03_weibull_reparam()
    verify_p04_misspecified_sandwich()
    verify_p05_neyman_scott()
    verify_e01_pareto_exam()
    print("UNIT 04 SYMBOLIC & NUMERICAL CHECKS PASSED (OK)")


if __name__ == "__main__":
    run_all()
