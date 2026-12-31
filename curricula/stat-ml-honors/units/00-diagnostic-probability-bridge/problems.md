# Unit 00 Diagnostic Problem Bank

### `stat.diag.p01` · Intermediate · Pool: `diagnostic`
- **Concepts:** `mathematics.probability.random_variables_moments`
- **Verified:** `analytical`
- **Prompt:** Prove the **Law of Total Variance** $\operatorname{Var}(Y) = \mathbb{E}[\operatorname{Var}(Y \mid X)] + \operatorname{Var}(\mathbb{E}[Y \mid X])$ for square-integrable $Y$, then apply it to compute $\operatorname{Var}(S_N)$ where $N \sim \operatorname{Poisson}(\lambda)$ and $S_N = \sum_{i=1}^N X_i$ for i.i.d. $X_i$ (independent of $N$) with mean $\mu$ and variance $\sigma^2$.

### `stat.diag.p02` · Intermediate · Pool: `diagnostic`
- **Concepts:** `mathematics.probability.random_variables_moments`, `mathematics.calculus.multivariable_taylor_hessian`
- **Verified:** `analytical`
- **Prompt:** Let $X \sim \operatorname{Gamma}(\alpha, 1)$ and $Y \sim \operatorname{Gamma}(\beta, 1)$ be independent ($\alpha, \beta > 0$). Define $U = X + Y$ and $V = \frac{X}{X + Y}$. Compute the Jacobian determinant $\frac{\partial(x, y)}{\partial(u, v)}$, determine the joint density $f_{U,V}(u, v)$ (including its exact support!), prove that $U$ and $V$ are independent, and use this to express the Beta normalizing integral $B(\alpha, \beta)$ in terms of $\Gamma(\alpha)$ and $\Gamma(\beta)$.

### `stat.diag.p03` · Intermediate · Pool: `diagnostic`
- **Concepts:** `mathematics.linear_algebra.eigendecomposition`, `mathematics.probability.random_variables_moments`
- **Verified:** `analytical`
- **Prompt:** Let $X \in \mathbb{R}^d$ be a random vector with finite second moments and covariance matrix $\Sigma = \mathbb{E}[(X - \mu)(X - \mu)^\top]$.
  1. Prove from first principles that $\Sigma \succeq 0$, and give a necessary and sufficient probabilistic condition on $X$ for $\Sigma$ to be singular ($\det \Sigma = 0$).
  2. If $\Sigma \succ 0$, construct a matrix $W \in \mathbb{R}^{d \times d}$ via the spectral decomposition of $\Sigma$ such that $Z = W(X - \mu)$ satisfies $\operatorname{Cov}(Z) = I_d$.
