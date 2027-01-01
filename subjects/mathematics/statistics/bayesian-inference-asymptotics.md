---
concept_id: mathematics.statistics.bayesian_inference_asymptotics
title: Bayesian Inference, Conjugate/Improper Priors, MAP & Bernstein-von Mises
aliases: [statistics.bayesian]
discipline: mathematics
area: statistics
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, derivation, proof, computational, transfer]
dimensions_relevant: [conceptual, computational, derivation, proof, application]
edges:
  requires:
    - target: mathematics.statistics.mle
      min_level: honors
      min_mastery: 4
    - target: mathematics.statistics.point_estimation_decision_theory
      min_level: honors
      min_mastery: 3
  encompasses:
    - target: mathematics.statistics.mle
      weight: 0.65
    - target: mathematics.statistics.point_estimation_decision_theory
      weight: 0.60
---

## Canonical Scope
Prior, posterior, marginal likelihood (evidence), posterior predictive distributions, conjugate exponential-family priors, Jeffreys reparameterization-invariant prior $\pi_J(\theta) \propto \sqrt{\det I(\theta)}$, Bayes estimators under squared/absolute/$0$-$1$ loss, MAP estimation as penalized MLE ($L_2$ Ridge $\leftrightarrow$ Gaussian prior, $L_1$ Lasso $\leftrightarrow$ Laplace prior), credible vs. frequentist confidence intervals, and the **Bernstein-von Mises Theorem** (under interior $\theta_0 \in \operatorname{int}(\Theta)$, smooth identifiable model with $I(\theta_0) \succ 0$, and continuous prior with $\pi(\theta_0) > 0$, posterior concentration $\Pi(\cdot \mid X_{1:n}) \approx \mathcal{N}(\hat{\theta}_{\mathrm{MLE}}, (n I(\theta_0))^{-1})$ in total variation).
