---
concept_id: mathematics.statistics.fisher_information_crlb
title: Fisher Information, Bartlett Identities & Cramér-Rao Lower Bound
aliases: [mathematics.statistics.fisher_information, mathematics.statistics.cramer_rao_bound]
discipline: mathematics
area: statistics
levels_available: [honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, derivation, proof, computational, transfer]
dimensions_relevant: [conceptual, computational, derivation, proof, application, transfer]
edges:
  requires:
    - target: mathematics.statistics.likelihood_identifiability
      min_level: honors
      min_mastery: 4
    - target: mathematics.linear_algebra.eigendecomposition
      min_level: undergraduate
      min_mastery: 4
    - target: mathematics.calculus.multivariable_taylor_hessian
      min_level: honors
      min_mastery: 4
  encompasses:
    - target: mathematics.statistics.likelihood_identifiability
      weight: 0.80
    - target: mathematics.linear_algebra.eigendecomposition
      weight: 0.55
    - target: mathematics.calculus.multivariable_taylor_hessian
      weight: 0.60
---

## Canonical Scope
1. **Score Mean-Zero & Fisher Information Matrix:** Under regularity allowing differentiation under $\int p_\theta(x)\,d\mu(x) = 1$ (dominated derivative envelope & parameter-independent support), $\mathbb{E}_\theta[s(\theta; X)] = 0$, and
   $$I(\theta) = \operatorname{Cov}_\theta(s(\theta; X)) = \mathbb{E}_\theta\!\left[s(\theta; X)s(\theta; X)^\top\right] \succeq 0.$$
2. **Bartlett's Second-Derivative Identity:** Under twice differentiability under the integral sign, $I(\theta) = -\mathbb{E}_\theta[\nabla_\theta^2 \log p_\theta(X)]$. Additivity: $I_n(\theta) = \sum_{i=1}^n I^{(i)}(\theta)$ for independent observations, and $I_n(\theta) = n I_1(\theta)$ for i.i.d. observations. Reparameterization tensor rule: $I_\eta(\eta) = J^\top I_\theta(\theta) J$ where $J = \partial \theta / \partial \eta$.
3. **Cramér-Rao Lower Bound (CRLB):** Assuming $I_n(\theta) \succ 0$, for any estimator $T(X)$ with finite variance and differentiable expectation $\psi(\theta) = \mathbb{E}_\theta[T(X)]$ satisfying Leibniz interchange,
   $$\operatorname{Var}_\theta(T(X)) \ge \nabla_\theta \psi(\theta)^\top I_n(\theta)^{-1} \nabla_\theta \psi(\theta)$$
   (in Loewner PSD order for vector $T$).
4. **Exact Attainment Condition:** Equality in scalar CRLB holds iff $T(X) - \psi(\theta)$ is an affine multiple of the score $\frac{\partial}{\partial \theta}\log p_\theta^{(n)}(X)$ a.s.—characterizing 1-parameter canonical exponential families in their natural expectation parameterization! (Note: UMVUEs can strictly exceed CRLB in finite samples, e.g., estimating $e^{-\lambda}$ in $\operatorname{Poisson}(\lambda)$.)
