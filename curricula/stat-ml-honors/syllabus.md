# Honors Statistical Inference and Mathematical Foundations for Machine Learning (`stat-ml-honors`)

## Scope and benchmarks
This course bridges undergraduate probability into the mathematical statistics expected in machine learning theory and methodology, benchmarked against MIT `18.650`, Carnegie Mellon `36-705`, and Stanford `STATS 200 / 300A`. It opens with a short diagnostic over multivariable calculus, spectral linear algebra, and probability before developing finite-sample concentration, parametric and nonparametric inference, asymptotics, Bayesian decision theory, and uniform convergence.

## Recommended source spine
1. Larry Wasserman, *All of Statistics* (2004): concise spine linking classical asymptotics, bootstrap, nonparametrics, and statistical learning.
2. George Casella and Roger L. Berger, *Statistical Inference*, 2nd ed. (2002): theorem hypotheses, regularity counterexamples, Rao-Blackwell and Lehmann-Scheffe proofs, and analytical problem sets.
3. Philippe Rigollet, *MIT 18.650 Fundamentals of Statistics* lecture notes: open-access mathematical statistics notes oriented toward modern data science and ML.

Ingest any local PDFs you own with `~/bin/learnings ingest ...` (or `learnings ingest ...` on `PATH`) to enable exact page-calibrated retrieval during tutoring.

## Unit sequence
- Unit 00 (Diagnostic and Probability Bridge): tower property and $L^2$ projection view of $\mathbb{E}[Y \mid X]$, Law of Total Variance, multivariate Jacobian transformations, MGFs and characteristic functions.
- Unit 01 (Modes of Convergence and Concentration): $\xrightarrow{\text{a.s.}}, \xrightarrow{p}, \xrightarrow{d}, L^r$ implications and converse counterexamples, Slutsky, multivariate Delta method, Chernoff, sub-Gaussian bounds, Hoeffding, Bernstein, McDiarmid.
- Unit 02 (Statistical Models, Sufficiency, and Exponential Families): identifiability, Gibbs inequality ($D_{\mathrm{KL}} \ge 0$), Fisher-Neyman Factorization, minimal sufficiency, completeness, log-partition cumulant identities.
- Unit 03 (Point Estimation and Decision Theory): frequentist risk, Bayes and minimax duality, Rao-Blackwell, Lehmann-Scheffe UMVUE uniqueness, James-Stein shrinkage in $\mathbb{R}^d$ ($d \ge 3$).
- Unit 04 (Maximum Likelihood, Fisher Information, and Asymptotic Efficiency): profile-likelihood equivariance, KL consistency and Uniform LLN requirement, Bartlett identities and boundary failures, Cramer-Rao lower bound and exponential-family attainment, $\sqrt{n}(\hat{\theta}_n - \theta_0) \xrightarrow{d} \mathcal{N}(0, I(\theta_0)^{-1})$.
- Unit 05 (Computational Likelihood, EM, and Misspecification): Newton-Raphson vs. Fisher Scoring vs. Natural Gradient, EM via ELBO coordinate ascent, Huber-White sandwich covariance $J^{-1} K J^{-1}$ under model misspecification.
- Unit 06 (Hypothesis Testing and Likelihood Ratios): Neyman-Pearson Lemma, Karlin-Rubin MLR UMP tests, Wilks $\chi^2$ theorem, Wald/Score/LRT triad, Benjamini-Hochberg FDR.
- Unit 07 (Confidence Sets and Nonparametric Bootstrap): test-set inversion, pivots, Glivenko-Cantelli and DKW finite-sample CDF bands, bootstrap validity and boundary failure modes.
- Unit 08 (Bayesian Inference and Bernstein-von Mises): conjugate, improper, and Jeffreys priors, MAP regularization equivalence, Laplace approximation, Bernstein-von Mises posterior normality.
- Unit 09 (Linear Models, GLMs, and High-Dimensional Regression): orthogonal-projection OLS, Gauss-Markov, canonical-link GLMs, Ridge spectrum, Lasso KKT sparsity.
- Unit 10 (Empirical Risk Minimization and Generalization): ghost-sample symmetrization, Rademacher complexity, Massart/Sauer-Shelah/VC bounds, Talagrand contraction.
