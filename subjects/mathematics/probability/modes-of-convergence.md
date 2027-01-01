---
concept_id: mathematics.probability.modes_of_convergence
title: Stochastic Convergence, LLN, CLT, Slutsky & Delta Method
aliases: [probability.convergence, mathematics.probability.laws_of_large_numbers]
discipline: mathematics
area: probability
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, proof, derivation, transfer]
dimensions_relevant: [conceptual, computational, derivation, proof, transfer]
edges:
  requires:
    - target: mathematics.probability.random_variables_moments
      min_level: undergraduate
      min_mastery: 4
    - target: mathematics.calculus.single_variable_analysis
      min_level: honors
      min_mastery: 3
  encompasses:
    - target: mathematics.probability.random_variables_moments
      weight: 0.65
---

## Canonical Scope
Hierarchy of stochastic convergence ($\xrightarrow{\text{a.s.}} \implies \xrightarrow{p} \implies \xrightarrow{d}$, $L^r \implies \xrightarrow{p}$) and strict counterexamples for every failed converse (e.g., typewriter sequence $\xrightarrow{p}$ but $\not\xrightarrow{\text{a.s.}}$; escaping mass $\xrightarrow{p}$ but $\not\xrightarrow{L^1}$), Continuous Mapping Theorem, **Slutsky's Theorem**, Weak and Strong Laws of Large Numbers, Lindeberg-Lévy Central Limit Theorem (via characteristic functions / MGFs), and univariate/multivariate **Delta Method** (when $\sqrt{n}(T_n - \theta) \xrightarrow{d} \mathcal{N}(0, \Sigma)$ and $g$ is differentiable at $\theta$, $\sqrt{n}(g(T_n) - g(\theta)) \xrightarrow{d} \mathcal{N}(0, \nabla g(\theta)^\top \Sigma \nabla g(\theta))$).
