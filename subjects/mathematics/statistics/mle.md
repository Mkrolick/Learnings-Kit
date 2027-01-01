---
concept_id: mathematics.statistics.mle
title: Maximum Likelihood Estimation (MLE), Consistency & Asymptotic Normality
aliases: [statistics.mle, stat.mle]
discipline: mathematics
area: statistics
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, derivation, proof, computational, conceptual, transfer]
dimensions_relevant: [conceptual, computational, derivation, proof, application, transfer]
edges:
  requires:
    - target: mathematics.statistics.likelihood_identifiability
      min_level: honors
      min_mastery: 4
    - target: mathematics.probability.kl_divergence
      min_level: honors
      min_mastery: 3
    - target: mathematics.probability.modes_of_convergence
      min_level: honors
      min_mastery: 4
    - target: mathematics.calculus.multivariable_taylor_hessian
      min_level: honors
      min_mastery: 4
  encompasses:
    - target: mathematics.statistics.likelihood_identifiability
      weight: 0.85
    - target: mathematics.probability.kl_divergence
      weight: 0.65
    - target: mathematics.probability.modes_of_convergence
      weight: 0.60
    - target: mathematics.calculus.multivariable_taylor_hessian
      weight: 0.55
---

## Canonical Definitions (Honors / Graduate)

Let $\mathcal{P} = \{P_\theta : \theta \in \Theta\}$ be a parametric statistical model dominated by a $\sigma$-finite measure $\mu$ with densities $p_\theta = dP_\theta / d\mu$. Given observations $X_{1:n} = (X_1, \dots, X_n)$:

1. **Normalized Log-Likelihood:** $\bar{\ell}_n(\theta) = \frac{1}{n}\log L_n(\theta; X_{1:n}) = \frac{1}{n}\sum_{i=1}^n \log p_\theta(X_i)$ (for i.i.d. data).
2. **Maximum Likelihood Estimator:** Any measurable $\hat{\theta}_n \in \arg\max_{\theta \in \Theta} L_n(\theta; X_{1:n})$.
3. **Score Vector:** $s(\theta; x) = \nabla_\theta \log p_\theta(x)$ on $\operatorname{int}(\Theta)$.

## Core Theorems

- **Functional Equivariance:** If $\hat{\theta}_n$ is an MLE of $\theta$ and $\tau = g(\theta)$ is *any* mapping (not necessarily bijective), then $\hat{\tau}_n = g(\hat{\theta}_n)$ maximizes the induced profile likelihood $\tilde{L}_n(\tau) = \sup_{\theta : g(\theta) = \tau} L_n(\theta)$.
- **KL-Divergence Population Objective:** Under true $P_{\theta_0}$, $\mathbb{E}_{\theta_0}[\bar{\ell}_n(\theta_0) - \bar{\ell}_n(\theta)] = D_{\mathrm{KL}}(P_{\theta_0} \,\|\, P_\theta) \ge 0$, uniquely minimized at $\theta_0$ iff $\mathcal{P}$ is identifiable at $\theta_0$.
- **Consistency (Wald / Uniform LLN):** If $\Theta$ is compact, $\theta \mapsto \ell(\theta) = \mathbb{E}_{\theta_0}[\log p_\theta(X)]$ is continuous with unique maximizer $\theta_0$, and $\sup_{\theta \in \Theta} |\bar{\ell}_n(\theta) - \ell(\theta)| \xrightarrow{p} 0$, then $\hat{\theta}_n \xrightarrow{p} \theta_0$.
- **Asymptotic Normality & Efficiency:** Under standard regularity ($\theta_0 \in \operatorname{int}(\Theta)$, parameter-independent support, $C^3$ log-density with integrable third-derivative envelope, $I(\theta_0) \succ 0$),
  $$\sqrt{n}(\hat{\theta}_n - \theta_0) \xrightarrow{d} \mathcal{N}\!\left(0,\, I(\theta_0)^{-1}\right).$$
- **Misspecified Models (Huber-White Sandwich):** If true $X_i \sim Q \notin \mathcal{P}$, $\theta^* = \arg\min_{\theta \in \Theta} D_{\mathrm{KL}}(Q \,\|\, P_\theta)$ is a unique interior minimizer ($\theta^* \in \operatorname{int}(\Theta)$), and standard smoothness/moment conditions hold with nonsingular $J(\theta^*) = -\mathbb{E}_Q[\nabla^2 \log p_\theta(X)\big|_{\theta^*}]$, then $\sqrt{n}(\hat{\theta}_n - \theta^*) \xrightarrow{d} \mathcal{N}(0, J(\theta^*)^{-1} K(\theta^*) J(\theta^*)^{-1})$ where $K(\theta^*) = \operatorname{Cov}_Q(\nabla \log p_\theta(X)\big|_{\theta^*})$.

## Misconceptions & Counterexamples
- **Likelihood is not a density over $\Theta$:** $\int_\Theta L_n(\theta)\,d\theta$ need not equal $1$ or even converge.
- **Boundary-support failure of $\nabla \ell_n = 0$:** For $X_i \sim \operatorname{Unif}(0, \theta)$, $L_n(\theta) = \theta^{-n}\mathbf{1}\{X_{(n)} \le \theta\}$ is maximized at $\hat{\theta}_n = X_{(n)}$ (discontinuity boundary), converging at rate $n$ ($n(\theta - X_{(n)}) \xrightarrow{d} \operatorname{Exp}(1/\theta)$), not $\sqrt{n}$.
- **Finite-sample bias:** Equivariance does not preserve unbiasedness; nonlinear transformations can introduce bias (for example, strictly convex or concave scalar maps $g(\hat{\theta})$ by Jensen's inequality).
- **Non-existence / Unboundedness:** Two-component Gaussian mixture likelihood diverges to $+\infty$ when one component collapses onto a single sample point ($\mu_1 = X_1, \sigma_1 \to 0$).
