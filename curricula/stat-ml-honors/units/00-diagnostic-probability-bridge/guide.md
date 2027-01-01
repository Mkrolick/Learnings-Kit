# Unit 00: Diagnostic Placement and Rigorous Probability Upgrade

Run this diagnostic session (`mode="diagnostic"`) before starting Unit 01 to test your command of multivariable calculus, spectral linear algebra, and undergraduate probability, skipping any subskill where you already demonstrate unassisted `4/5` proficiency.

## Core checkpoints
1. Law of Total Expectation and Total Variance: prove $\operatorname{Var}(Y) = \mathbb{E}[\operatorname{Var}(Y \mid X)] + \operatorname{Var}(\mathbb{E}[Y \mid X])$ from first principles by adding and subtracting $\mathbb{E}[Y \mid X]$ inside $Y - \mathbb{E}[Y]$ and using orthogonality of conditional residuals.
2. Multivariate Jacobian transformations: given independent $X \sim \operatorname{Gamma}(\alpha, 1)$ and $Y \sim \operatorname{Gamma}(\beta, 1)$, derive the joint density of $(U, V) = (X + Y, X / (X + Y))$, identify both marginals, and prove independence.
3. Positive semidefinite covariance matrices: prove that $\Sigma = \mathbb{E}[(X - \mu)(X - \mu)^\top] \succeq 0$ for any square-integrable random vector $X \in \mathbb{R}^d$ and characterize when $\det \Sigma = 0$.
