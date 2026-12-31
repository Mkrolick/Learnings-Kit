---
concept_id: machine_learning.statistical_learning_theory.erm_uniform_convergence
title: Empirical Risk Minimization, Uniform Convergence & Rademacher/VC Bounds
aliases: [ml.statistical_learning_theory]
discipline: machine_learning
area: statistical_learning_theory
levels_available: [honors, graduate, research]
default_target_level: honors
knowledge_types: [definition, theorem, proof, derivation, transfer]
dimensions_relevant: [conceptual, derivation, proof, application, transfer]
edges:
  requires:
    - target: mathematics.probability.concentration_inequalities
      min_level: honors
      min_mastery: 4
    - target: mathematics.statistics.point_estimation_decision_theory
      min_level: honors
      min_mastery: 4
    - target: mathematics.statistics.mle
      min_level: honors
      min_mastery: 4
  encompasses:
    - target: mathematics.probability.concentration_inequalities
      weight: 0.80
    - target: mathematics.statistics.point_estimation_decision_theory
      weight: 0.60
---

## Canonical Scope
Bayes risk $R^*$, approximation-estimation decomposition, Empirical Risk Minimization (ERM), failure of ERM without capacity control (No-Free-Lunch), **Ghost-Sample Symmetrization**, **Rademacher Complexity** $\mathcal{R}_n(\mathcal{F})$, Massart's finite-class lemma, Sauer-Shelah lemma and VC dimension, Talagrand contraction for Lipschitz losses, PAC-Bayes bounds, and implicit regularization / double descent in overparameterized regimes.
