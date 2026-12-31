---
concept_id: mathematics.statistics.likelihood_identifiability
title: Parametric Models, Identifiability, Likelihood Function & Sufficiency
aliases: [mathematics.statistics.likelihood_function, mathematics.statistics.likelihood_principle, mathematics.statistics.identifiability, mathematics.statistics.sufficiency]
discipline: mathematics
area: statistics
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, proof, derivation, computational, conceptual]
dimensions_relevant: [conceptual, computational, derivation, proof, transfer]
edges:
  requires:
    - target: mathematics.probability.random_variables_moments
      min_level: undergraduate
      min_mastery: 4
  encompasses:
    - target: mathematics.probability.random_variables_moments
      weight: 0.65
---

## Canonical Scope
Dominated statistical models $\mathcal{P} = \{P_\theta : \theta \in \Theta\}$, **Identifiability** ($\theta_1 \neq \theta_2 \implies P_{\theta_1} \neq P_{\theta_2}$) and non-identifiable failure modes (overparameterized linear layers, mixture label switching), the **Likelihood Function** $L_n(\theta; x_{1:n}) \propto p_\theta^{(n)}(x_{1:n})$ as an equivalence class up to positive data-dependent proportionality constants, **Sufficient** and **Minimal Sufficient** statistics, Fisher-Neyman Factorization Theorem, completeness, and **Exponential Families** $p_\theta(x) = h(x)\exp(\eta(\theta)^\top T(x) - A(\eta(\theta)))$ (cumulant-generating identities $\nabla_\eta A(\eta) = \mathbb{E}_\eta[T(X)]$, $\nabla_\eta^2 A(\eta) = \operatorname{Cov}_\eta(T(X)) \succeq 0$).
