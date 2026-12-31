# QUARANTINED INSTRUCTOR SOLUTIONS & GRADING RUBRICS — `stat-ml-honors` Unit 04

> **WARNING:** Never load this file directly during tutoring or Exam sessions.
> Access exclusively via `learnings-mcp.peek_grading_rubric`.

### `stat.mle.p01`
- **Solution:**
  1. $L_n(\theta; x_{1:n}) = \prod_{i=1}^n \left(\frac{1}{\theta}\mathbf{1}\{0 < x_i \le \theta\}\right) = \theta^{-n}\mathbf{1}\{x_{(n)} \le \theta\}$ (assuming all $x_i > 0$), where $x_{(n)} = \max_{1 \le i \le n} x_i$. On $[x_{(n)}, \infty)$, $\theta \mapsto \theta^{-n}$ is strictly decreasing, while for $\theta < x_{(n)}$, $L_n(\theta) = 0$. Hence the global maximum occurs at the discontinuity boundary $\hat{\theta}_{\mathrm{MLE}} = X_{(n)}$ where $\log L_n$ is not differentiable from the left (and its derivative on $(x_{(n)}, \infty)$ is $-n/\theta < 0 \neq 0$).
  2. Since $F_{X_{(n)}}(t) = (t/\theta)^n$ on $[0, \theta]$, $f_{X_{(n)}}(t) = \frac{n t^{n-1}}{\theta^n}$. Thus $\mathbb{E}_\theta[X_{(n)}] = \frac{n}{n+1}\theta$ (bias $-\frac{\theta}{n+1}$), $\mathbb{E}_\theta[X_{(n)}^2] = \frac{n}{n+2}\theta^2$, $\operatorname{Var}_\theta(X_{(n)}) = \frac{n\theta^2}{(n+1)^2(n+2)}$, and $\operatorname{MSE}_\theta(X_{(n)}) = \frac{2\theta^2}{(n+1)(n+2)}$. For $\tilde{\theta}_n = \frac{n+1}{n}X_{(n)}$, $\mathbb{E}_\theta[\tilde{\theta}_n] = \theta$ and $\operatorname{Var}_\theta(\tilde{\theta}_n) = \frac{\theta^2}{n(n+2)} = O(n^{-2})$.
  3. Leibniz differentiation under the integral sign fails because the integration limits depend on $\theta$: $\frac{d}{d\theta}\int_0^\theta W(x)\frac{1}{\theta}\,dx = \frac{W(\theta)}{\theta} + \int_0^\theta W(x)\frac{\partial}{\partial\theta}\left(\frac{1}{\theta}\right)dx$; the boundary term $W(\theta)/\theta$ does not vanish! Finally, for $t \ge 0$, $\mathbb{P}_\theta(n(\theta - X_{(n)}) > t) = \mathbb{P}_\theta(X_{(n)} < \theta - t/n) = (1 - \frac{t}{n\theta})^n \to e^{-t/\theta}$, so $n(\theta - X_{(n)}) \xrightarrow{d} \operatorname{Exp}(\text{rate } 1/\theta)$.
- **Rubric:** 30% correct indicator likelihood & boundary argument; 35% exact expectation/MSE/unbiased variance; 35% Leibniz boundary-term explanation + $\operatorname{Exp}(1/\theta)$ limit at rate $n$.

### `stat.mle.p02`
- **Solution:**
  1. $\hat{\lambda}_{\mathrm{MLE}} = \bar{X}_n \implies \hat{\tau}_{\mathrm{MLE}} = e^{-\bar{X}_n}$. Since $g(u) = e^{-u}$ is strictly convex and $\bar{X}_n$ is non-degenerate, strict Jensen gives $\mathbb{E}_\lambda[e^{-\bar{X}_n}] > e^{-\mathbb{E}_\lambda[\bar{X}_n]} = e^{-\lambda}$. Explicitly, $S_n = \sum_{i=1}^n X_i \sim \operatorname{Poisson}(n\lambda)$ has MGF $M_{S_n}(t) = \exp(n\lambda(e^t - 1))$, so $\mathbb{E}_\lambda[e^{-S_n/n}] = \exp(-n\lambda(1 - e^{-1/n})) > e^{-\lambda}$ since $1 - e^{-1/n} < 1/n$.
  2. $\ell_1(\lambda) = -\lambda + x\log\lambda - \log(x!)$, $\ell_1'(\lambda) = -1 + x/\lambda$, $\ell_1''(\lambda) = -x/\lambda^2 \implies I_1(\lambda) = \frac{1}{\lambda}$, $I_n(\lambda) = \frac{n}{\lambda}$. Since $\tau'(\lambda) = -e^{-\lambda}$, $\mathrm{CRLB}_n(\lambda) = \frac{(\tau'(\lambda))^2}{I_n(\lambda)} = \frac{\lambda e^{-2\lambda}}{n}$.
  3. $\tilde{\tau}_n = \mathbb{P}(X_1 = 0 \mid S_n = s) = \binom{s}{0}(1/n)^0(1 - 1/n)^s = \left(1 - \frac{1}{n}\right)^{S_n}$. Using the PGF $\mathbb{E}_\lambda[z^{S_n}] = \exp(n\lambda(z - 1))$ with $z = (1 - 1/n)^2 = 1 - \frac{2}{n} + \frac{1}{n^2}$:
     $$\mathbb{E}_\lambda[\tilde{\tau}_n^2] = \exp\!\left(n\lambda\left(-\frac{2}{n} + \frac{1}{n^2}\right)\right) = e^{-2\lambda} e^{\lambda/n} \implies \operatorname{Var}_\lambda(\tilde{\tau}_n) = e^{-2\lambda}\left(e^{\lambda/n} - 1\right) > \frac{\lambda e^{-2\lambda}}{n}$$
     because $e^u - 1 > u$ for all $u = \lambda/n > 0$. As $n \to \infty$, $n(e^{\lambda/n} - 1) \to \lambda$, so $n\operatorname{Var}_\lambda(\tilde{\tau}_n) \to \lambda e^{-2\lambda}$ and $n\operatorname{MSE}_\lambda(\hat{\tau}_{\mathrm{MLE}}) \to \lambda e^{-2\lambda}$.
- **Rubric:** 25% equivariance + strict Jensen/MGF bias; 30% Fisher info & CRLB; 45% conditional Binomial Rao-Blackwell derivation + PGF variance + $e^{\lambda/n} - 1 > \lambda/n$ strict CRLB non-attainment proof.

### `stat.mle.p03`
- **Solution:**
  1. $\ell_n(\theta) = n\log 2 + \sum \log x_i - n\log\theta - \frac{1}{\theta}\sum x_i^2$. $\ell_n'(\theta) = -\frac{n}{\theta} + \frac{\sum x_i^2}{\theta^2} = 0 \implies \hat{\theta}_{\mathrm{MLE}} = \frac{1}{n}\sum_{i=1}^n X_i^2$. At $\hat{\theta}$, $\ell_n''(\hat{\theta}) = \frac{n}{\hat{\theta}^2} - \frac{2 n \hat{\theta}}{\hat{\theta}^3} = -\frac{n}{\hat{\theta}^2} < 0$. Notice $U = X_1^2 \sim \operatorname{Exp}(\text{mean }\theta)$ (since $\mathbb{P}(X_1^2 > u) = \int_{\sqrt{u}}^\infty \frac{2x}{\theta}e^{-x^2/\theta}dx = e^{-u/\theta}$), so $\mathbb{E}_\theta[\hat{\theta}] = \theta$ (unbiased!), $\operatorname{Var}_\theta(\hat{\theta}) = \theta^2 / n$. Meanwhile $I_1(\theta) = -\mathbb{E}[1/\theta^2 - 2X_1^2/\theta^3] = 1/\theta^2$, so $\mathrm{CRLB}_n(\theta) = \theta^2 / n$: **exact finite-sample attainment** because $\hat{\theta} - \theta = \frac{\theta^2}{n}\ell_n'(\theta)$!
  2. $\theta = \sigma^2 \implies \frac{d\theta}{d\sigma} = 2\sigma$, so $I_\sigma(\sigma) = (2\sigma)^2 \cdot \frac{1}{\sigma^4} = \frac{4}{\sigma^2}$. Thus $\sqrt{n}(\hat{\sigma}_{\mathrm{MLE}} - \sigma) \xrightarrow{d} \mathcal{N}\!\left(0, \frac{\sigma^2}{4}\right)$. By Delta method on $g(\theta) = \sqrt{\theta}$, $g'(\theta) = \frac{1}{2\sqrt{\theta}}$, variance is $(g'(\theta))^2 \theta^2 = \frac{1}{4\theta}\theta^2 = \frac{\theta}{4} = \frac{\sigma^2}{4}$.

### `stat.mle.p04`
- **Solution:**
  1. $\mathbb{E}_Q[\log p_\theta(X)] = -\theta + \mu \log\theta - \mathbb{E}_Q[\log(X!)]$, maximized uniquely at $\theta^* = \mu$.
  2. $\ell_1'(\theta) = -1 + X/\theta$, $\ell_1''(\theta) = -X/\theta^2$. At $\theta^* = \mu$:
     $$J(\mu) = -\mathbb{E}_Q[-X/\mu^2] = \frac{1}{\mu}, \qquad K(\mu) = \operatorname{Var}_Q(X/\mu) = \frac{\sigma_Q^2}{\mu^2} = \frac{\mu + \alpha\mu^2}{\mu^2} = \frac{1}{\mu} + \alpha \neq J(\mu).$$
  3. Sandwich asymptotic variance: $V_{\mathrm{sand}} = J(\mu)^{-1} K(\mu) J(\mu)^{-1} = \mu^2\left(\frac{1}{\mu} + \alpha\right) = \mu + \alpha\mu^2 = \sigma_Q^2$ (which makes immediate sense since $\hat{\theta}_{\mathrm{MLE}} = \bar{X}_n$!). Naive Poisson interval uses variance $\mu$ instead of $\mu(1 + \alpha\mu)$. For $\mu = 3, \alpha = 1$, ratio of true SD to naive SD is $\sqrt{1 + 3} = 2$, so nominal $\pm 1.96$ becomes $\pm 1.96 / 2 = \pm 0.98$ true standard deviations: coverage drops from $95\%$ to $2\Phi(0.98) - 1 \approx 67.3\%$!

### `stat.mle.p05`
- **Solution:**
  1. $\ell(\mu_{1:n}, \sigma^2) = -n\log(2\pi) - n\log(\sigma^2) - \frac{1}{2\sigma^2}\sum_{i=1}^n \left[(X_{i1} - \mu_i)^2 + (X_{i2} - \mu_i)^2\right]$. Maximizing over each $\mu_i$ gives $\hat{\mu}_i = \frac{X_{i1} + X_{i2}}{2}$. Substituting back: $(X_{i1} - \hat{\mu}_i)^2 + (X_{i2} - \hat{\mu}_i)^2 = \frac{1}{2}(X_{i1} - X_{i2})^2$, so $\hat{\sigma}^2_{\mathrm{MLE}} = \frac{1}{2n}\sum_{i=1}^n \frac{1}{2}(X_{i1} - X_{i2})^2 = \frac{1}{4n}\sum_{i=1}^n (X_{i1} - X_{i2})^2$.
  2. Since $X_{i1} - X_{i2} \sim \mathcal{N}(0, 2\sigma^2)$, $\mathbb{E}[(X_{i1} - X_{i2})^2] = 2\sigma^2$, so by WLLN $\hat{\sigma}^2_{\mathrm{MLE}} \xrightarrow{p} \frac{1}{4}(2\sigma^2) = \frac{1}{2}\sigma^2$. Fixed-dimension consistency fails because parameter dimension $d = n + 1$ grows linearly with $n$ (each nuisance $\hat{\mu}_i$ consumes 1 degree of freedom out of 2 observations!). Multiplying by $2$ (i.e., $\tilde{\sigma}^2 = \frac{1}{2n}\sum_{i=1}^n (X_{i1} - X_{i2})^2$, the REML / within-pair sample variance) is unbiased and consistent.

### `stat.mle.e01`
- **Solution & Exam Grading Rubric (100 pts):**
  1. **(50 pts)** For $\min_i X_i \ge x_0$, $\ell_n(\alpha) = n\log\alpha + n\alpha\log x_0 - (\alpha + 1)\sum_{i=1}^n \log X_i = n\log\alpha - \alpha T_n - \sum \log X_i$ (up to additive $x_0$ constant: $n\alpha\log x_0 - \alpha\sum\log X_i = -\alpha\sum\log(X_i/x_0) = -\alpha T_n$). Setting $\ell_n'(\alpha) = \frac{n}{\alpha} - T_n = 0$ (with $\ell_n''(\alpha) = -n/\alpha^2 < 0$) yields $\hat{\alpha}_{\mathrm{MLE}} = \frac{n}{T_n}$.
     For $Y_i = \log(X_i / x_0) \ge 0$: $\mathbb{P}_\alpha(Y_i > y) = \mathbb{P}_\alpha(X_i > x_0 e^y) = \left(\frac{x_0}{x_0 e^y}\right)^\alpha = e^{-\alpha y}$, so $Y_i \stackrel{\text{i.i.d.}}{\sim} \operatorname{Exp}(\text{rate }\alpha)$, and $T_n = \sum_{i=1}^n Y_i \sim \operatorname{Gamma}(n, \text{rate }\alpha)$ with density $\frac{\alpha^n}{\Gamma(n)} t^{n-1} e^{-\alpha t}$.
     Therefore, for $k \in \{1, 2\}$ with $n > k$:
     $$\mathbb{E}_\alpha[T_n^{-k}] = \frac{\alpha^n}{\Gamma(n)} \int_0^\infty t^{n - k - 1} e^{-\alpha t}\,dt = \alpha^k \frac{\Gamma(n - k)}{\Gamma(n)}.$$
     Hence for $n > 1$, $\mathbb{E}_\alpha[\hat{\alpha}_{\mathrm{MLE}}] = n \cdot \frac{\alpha}{n - 1} = \frac{n}{n - 1}\alpha$, and for $n > 2$:
     $$\mathbb{E}_\alpha[\hat{\alpha}_{\mathrm{MLE}}^2] = \frac{n^2 \alpha^2}{(n - 1)(n - 2)} \implies \operatorname{Var}_\alpha(\hat{\alpha}_{\mathrm{MLE}}) = \frac{n^2 \alpha^2}{(n - 1)^2 (n - 2)}.$$
  2. **(50 pts)** $\ell_1''(\alpha) = -1/\alpha^2 \implies I_1(\alpha) = \frac{1}{\alpha^2}$, $I_n(\alpha) = \frac{n}{\alpha^2}$, so $\mathrm{CRLB}_n(\alpha) = \frac{\alpha^2}{n}$.
     For the unbiased estimator $\tilde{\alpha}_n = \frac{n - 1}{n}\hat{\alpha}_{\mathrm{MLE}} = \frac{n - 1}{T_n}$ ($n > 2$):
     $$\operatorname{Var}_\alpha(\tilde{\alpha}_n) = \left(\frac{n - 1}{n}\right)^2 \frac{n^2 \alpha^2}{(n - 1)^2(n - 2)} = \frac{\alpha^2}{n - 2} > \frac{\alpha^2}{n} = \mathrm{CRLB}_n(\alpha).$$
     Strict non-attainment also follows immediately from Cauchy-Schwarz equality: the score is $\ell_n'(\alpha) = \frac{n}{\alpha} - T_n$ (linear in $T_n$), whereas $\tilde{\alpha}_n = \frac{n - 1}{T_n}$ is strictly nonlinear (reciprocal) in $T_n$, so $\tilde{\alpha}_n - \alpha$ cannot be an affine multiple of $\ell_n'(\alpha)$! (Instead, $T_n / n = 1/\alpha$'s natural parameter mean attains CRLB for $\psi(\alpha) = 1/\alpha$.)
