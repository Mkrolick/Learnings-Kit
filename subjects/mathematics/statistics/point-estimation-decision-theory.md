---
concept_id: mathematics.statistics.point_estimation_decision_theory
title: Decision Theory, Bias-Variance, Rao-Blackwell, UMVUE & Minimaxity
aliases: [statistics.decision_theory]
discipline: mathematics
area: statistics
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, proof, derivation, computational, transfer]
dimensions_relevant: [conceptual, computational, derivation, proof, application, transfer]
edges:
  requires:
    - target: mathematics.statistics.likelihood_identifiability
      min_level: honors
      min_mastery: 3
  encompasses:
    - target: mathematics.statistics.likelihood_identifiability
      weight: 0.75
---

## Canonical Scope
Loss functions $L(\theta, \delta)$, frequentist risk $R(\theta, \delta) = \mathbb{E}_\theta[L(\theta, \delta(X))]$, quadratic risk **Bias-Variance Decomposition** $\operatorname{MSE}_\theta(\hat{\theta}) = \operatorname{Var}_\theta(\hat{\theta}) + (\operatorname{Bias}_\theta(\hat{\theta}))^2$, admissibility, Bayes risk and minimax estimators, **Rao-Blackwell Theorem** (non-increasing risk under convex loss by conditioning on sufficient statistics, with strict reduction under strictly convex loss when the initial estimator is not a.s. measurable w.r.t. the sufficient statistic), **Lehmann-Scheffé Theorem** (uniqueness of UMVUEs via complete sufficient statistics), and James-Stein shrinkage ($d \ge 3$ inadmissibility of Gaussian sample mean).
