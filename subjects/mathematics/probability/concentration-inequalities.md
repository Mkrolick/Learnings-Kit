---
concept_id: mathematics.probability.concentration_inequalities
title: Markov, Chebyshev, Chernoff, Sub-Gaussian & Hoeffding/Bernstein Bounds
aliases: [probability.concentration]
discipline: mathematics
area: probability
levels_available: [honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, proof, derivation, transfer]
dimensions_relevant: [conceptual, derivation, proof, application, transfer]
edges:
  requires:
    - target: mathematics.probability.random_variables_moments
      min_level: honors
      min_mastery: 4
  encompasses:
    - target: mathematics.probability.random_variables_moments
      weight: 0.70
---

## Canonical Scope
Markov and Chebyshev inequalities, the **Chernoff MGF method** $\mathbb{P}(X \ge t) \le \inf_{\lambda > 0} e^{-\lambda t}\mathbb{E}[e^{\lambda X}]$, sub-Gaussian and sub-exponential random variables, Hoeffding's Lemma and Hoeffding's Inequality, Bernstein's Inequality (interpolating Gaussian small-deviation and exponential large-deviation tails), and McDiarmid's bounded-differences inequality.
