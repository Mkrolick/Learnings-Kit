# Unit 04 Problem Bank — MLE, Fisher Information & Cramér-Rao

> Solutions and partial-credit grading rubrics are quarantined in `assessments/vault/stat-ml-honors/unit-04-solutions.md`
> and verified symbolically/numerically by `assessments/vault/stat-ml-honors/unit-04-verify.py`.

### `stat.mle.p01` · Foundational · Pool: `diagnostic`
- **Concepts:** `mathematics.statistics.mle`, `mathematics.statistics.fisher_information_crlb`
- **Verified:** `sympy:unit-04-verify.py::verify_p01_uniform_boundary`
- **Prompt:** Let $X_1, \dots, X_n \stackrel{\text{i.i.d.}}{\sim} \operatorname{Unif}(0, \theta)$ with unknown $\theta > 0$ (cf. Wasserman Ch. 9 exercises; Casella & Berger §7.2 boundary MLE discussion).
  1. Write the exact likelihood $L_n(\theta; x_{1:n})$ using an indicator function, explain why setting $\frac{d}{d\theta}\log L_n(\theta) = 0$ fails, and determine $\hat{\theta}_{\mathrm{MLE}}$.
  2. Compute $\mathbb{E}_\theta[\hat{\theta}_{\mathrm{MLE}}]$, its bias, and $\operatorname{MSE}_\theta(\hat{\theta}_{\mathrm{MLE}})$. Construct the bias-corrected estimator $\tilde{\theta}_n = \frac{n+1}{n}\hat{\theta}_{\mathrm{MLE}}$ and compute $\operatorname{Var}_\theta(\tilde{\theta}_n)$.
  3. Notice that if you naively compute $\mathbb{E}_\theta\left[\left(\frac{\partial}{\partial \theta}\log p_\theta(X_1)\right)^2\right]$ inside $(0, \theta)$, you get $1/\theta^2$, which would falsely predict a Cramér-Rao bound of $\theta^2 / n$, whereas $\operatorname{Var}_\theta(\tilde{\theta}_n)$ scales like $O(1/n^2)$! Pinpoint the exact step in the Cramér-Rao proof (Casella & Berger §7.3.2) that breaks, and find the non-degenerate limiting distribution of $n(\theta - \hat{\theta}_{\mathrm{MLE}})$ as $n \to \infty$.

### `stat.mle.p02` · Intermediate · Pool: `practice`
- **Concepts:** `mathematics.statistics.mle`, `mathematics.statistics.fisher_information_crlb`
- **Verified:** `sympy:unit-04-verify.py::verify_p02_poisson_zero_prob`
- **Prompt:** Let $X_1, \dots, X_n \stackrel{\text{i.i.d.}}{\sim} \operatorname{Poisson}(\lambda)$ with true rate $\lambda > 0$, using the extended parameter space $\bar{\Lambda} = [0, \infty)$ so the MLE $\hat{\lambda}_{\mathrm{MLE}} = \bar{X}_n$ is well-defined at $0$ when $\sum_{i=1}^n X_i = 0$. Suppose we want to estimate the zero-event probability $\tau(\lambda) = \mathbb{P}_\lambda(X_1 = 0) = e^{-\lambda}$ (cf. Casella & Berger §7.3.2–7.3.3).
  1. Find $\hat{\tau}_{\mathrm{MLE}}$ via equivariance and prove via strict Jensen's inequality (and confirm explicitly via the MGF of $\sum_{i=1}^n X_i$) that $\mathbb{E}_\lambda[\hat{\tau}_{\mathrm{MLE}}] > e^{-\lambda}$ for every finite $n \ge 1$.
  2. Derive the single-observation Fisher information $I_1(\lambda)$ and compute the Cramér-Rao lower bound $\mathrm{CRLB}_n(\lambda)$ for any unbiased estimator of $\tau(\lambda) = e^{-\lambda}$.
  3. Rao-Blackwellize the unbiased crude estimator $W(X_1) = \mathbf{1}\{X_1 = 0\}$ on the complete sufficient statistic $S_n = \sum_{i=1}^n X_i$ to obtain the unique UMVUE $\tilde{\tau}_n = \left(1 - \frac{1}{n}\right)^{S_n}$. Compute $\operatorname{Var}_\lambda(\tilde{\tau}_n)$ in closed form, prove strictly that $\operatorname{Var}_\lambda(\tilde{\tau}_n) > \mathrm{CRLB}_n(\lambda)$ for all finite $n \ge 1$, and prove that $n\operatorname{Var}_\lambda(\tilde{\tau}_n)$ and $n\operatorname{MSE}_\lambda(\hat{\tau}_{\mathrm{MLE}})$ both converge to $\lambda e^{-2\lambda}$ as $n \to \infty$.

### `stat.mle.p03` · Intermediate · Pool: `practice`
- **Concepts:** `mathematics.statistics.mle`, `mathematics.statistics.fisher_information_crlb`
- **Verified:** `sympy:unit-04-verify.py::verify_p03_weibull_reparam`
- **Prompt:** Consider the Rayleigh / 1-parameter Weibull lifetime density $p_\theta(x) = \frac{2x}{\theta} e^{-x^2/\theta}$ for $x > 0$, with parameter $\theta > 0$.
  1. Given $X_1, \dots, X_n \stackrel{\text{i.i.d.}}{\sim} p_\theta$, derive $\hat{\theta}_{\mathrm{MLE}}$, verify the second-order concavity condition, and determine whether $\hat{\theta}_{\mathrm{MLE}}$ attains the finite-sample Cramér-Rao lower bound for $\theta$.
  2. Now reparameterize in terms of the scale parameter $\sigma = \sqrt{\theta} > 0$. Using the Fisher information reparameterization rule $I_\sigma(\sigma) = \left(\frac{d\theta}{d\sigma}\right)^2 I_\theta(\theta)$, find $I_\sigma(\sigma)$ and the asymptotic distribution of $\sqrt{n}(\hat{\sigma}_{\mathrm{MLE}} - \sigma)$. Verify this agrees with applying the Delta method directly to $\hat{\sigma}_{\mathrm{MLE}} = \sqrt{\hat{\theta}_{\mathrm{MLE}}}$.

### `stat.mle.p04` · Advanced · Pool: `practice`
- **Concepts:** `mathematics.statistics.mle`, `mathematics.probability.kl_divergence`, `mathematics.statistics.fisher_information_crlb`
- **Verified:** `sympy:unit-04-verify.py::verify_p04_misspecified_sandwich`
- **Prompt (Misspecified MLE & Huber-White Sandwich Covariance):** Suppose you fit a $\operatorname{Poisson}(\theta)$ model over the extended parameter space $\theta \ge 0$ (so $\hat{\theta}_{\mathrm{MLE}} = \bar{X}_n$ is defined on all-zero samples) to i.i.d. count observations $X_1, \dots, X_n \sim Q$, where the true distribution $Q$ actually has mean $\mu > 0$ and strictly overdispersed variance $\sigma_Q^2 = \mu + \alpha \mu^2$ ($\alpha > 0$, e.g., Negative Binomial).
  1. Compute the KL-projection pseudo-true parameter $\theta^* = \arg\max_{\theta > 0} \mathbb{E}_Q[\log p_\theta(X)]$.
  2. Evaluate $J(\theta^*) = -\mathbb{E}_Q[\ell_1''(\theta^*)]$ and $K(\theta^*) = \operatorname{Var}_Q(\ell_1'(\theta^*))$. Show explicitly that $J(\theta^*) \neq K(\theta^*)$ whenever $\alpha > 0$.
  3. Derive the true asymptotic distribution of $\sqrt{n}(\hat{\theta}_{\mathrm{MLE}} - \theta^*)$ via the sandwich variance $J(\theta^*)^{-1} K(\theta^*) J(\theta^*)^{-1}$, and compute the exact asymptotic coverage probability of a nominal $95\%$ confidence interval $\hat{\theta}_{\mathrm{MLE}} \pm 1.96 \sqrt{\hat{\theta}_{\mathrm{MLE}} / n}$ constructed under the false Poisson Fisher-information assumption when $\mu = 3, \alpha = 1$.

### `stat.mle.p05` · Challenge · Pool: `practice`
- **Concepts:** `mathematics.statistics.mle`
- **Verified:** `sympy:unit-04-verify.py::verify_p05_neyman_scott`
- **Prompt (High-Dimensional Failure of MLE — Neyman-Scott Paradox):** Suppose we observe $n$ independent pairs $(X_{i1}, X_{i2})$ for $i = 1, \dots, n$, where $X_{i1}, X_{i2} \stackrel{\text{i.i.d.}}{\sim} \mathcal{N}(\mu_i, \sigma^2)$ with a **distinct** unknown mean $\mu_i \in \mathbb{R}$ for each pair and a **shared** variance $\sigma^2 > 0$ (total parameters $d = n + 1$ growing with sample size $2n$, cf. Wasserman Ch. 12 nuisance-parameter discussion).
  1. Derive the joint MLE $(\hat{\mu}_1, \dots, \hat{\mu}_n, \hat{\sigma}^2_{\mathrm{MLE}})$ across all $n + 1$ parameters.
  2. Prove that as $n \to \infty$, $\hat{\sigma}^2_{\mathrm{MLE}} \xrightarrow{p} \frac{1}{2}\sigma^2 \neq \sigma^2$ — i.e., **the MLE is inconsistent**! Explain why this does not contradict the fixed-dimension consistency theorem, and construct a simple consistent estimator of $\sigma^2$.

### `stat.mle.e01` · Exam · Pool: `unseen_assessment`
- **Concepts:** `mathematics.statistics.mle`, `mathematics.statistics.fisher_information_crlb`
- **Verified:** `sympy:unit-04-verify.py::verify_e01_pareto_exam`
- **Prompt:** *(Formal Unassisted Assessment — zero hints.)* Let $X_1, \dots, X_n \stackrel{\text{i.i.d.}}{\sim} \operatorname{Pareto}(x_0, \alpha)$ with **known** threshold $x_0 > 0$ and **unknown** tail exponent $\alpha > 0$, having density $p_\alpha(x) = \frac{\alpha x_0^\alpha}{x^{\alpha + 1}} \mathbf{1}\{x \ge x_0\}$.
  1. Derive $\hat{\alpha}_{\mathrm{MLE}}$ in terms of $T_n = \sum_{i=1}^n \log(X_i / x_0)$, identify the exact finite-sample distribution of $T_n$, and use it to compute the exact finite-sample expectation $\mathbb{E}_\alpha[\hat{\alpha}_{\mathrm{MLE}}]$ (for $n > 1$) and variance $\operatorname{Var}_\alpha(\hat{\alpha}_{\mathrm{MLE}})$ (for $n > 2$).
  2. Compute the Fisher information $I_1(\alpha)$, state the Cramér-Rao lower bound for unbiased estimators of $\alpha$, and determine whether the bias-corrected estimator $\tilde{\alpha}_n = \frac{n-1}{n}\hat{\alpha}_{\mathrm{MLE}}$ attains the finite-sample Cramér-Rao bound or strictly exceeds it. Justify your answer both by explicit variance comparison and via the Cauchy-Schwarz equality criterion on $\tilde{\alpha}_n$.
